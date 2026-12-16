//go:build darwin

package main

import (
	"context"
	"errors"
	"strings"
	"time"
)

// Retain the focused AX window for the entire operation. Never retarget a
// different window that happens to have the same title.
type readerWindow struct {
	axDirectAPI
	app, win    uintptr
	pid         int32
	name, title string
}

func bindReader(ctx context.Context) (*readerWindow, error) {
	p, e := directAPI()
	if e != nil {
		return nil, e
	}
	if p.trusted() == 0 {
		return nil, axError(-25211)
	}
	app, pid, e := p.visibleApp(ctx)
	if e != nil {
		return nil, e
	}
	win, e := p.focusedWindow(ctx, app)
	if e != nil {
		p.release(app)
		return nil, e
	}
	w := &readerWindow{p, app, win, pid, p.appName(app, pid), p.text(win, "AXTitle")}
	if w.name == "" || protectedScreenApp(w.name) || protectedScreenApp(w.title) || protectedScreenApp(nativeAppBundleID(pid)) || !w.current(ctx) {
		w.close()
		return nil, errors.New("Активное окно недоступно или защищено")
	}
	return w, nil
}
func (w *readerWindow) close() { w.release(w.win); w.release(w.app) }
func (w *readerWindow) current(ctx context.Context) bool {
	if ctx.Err() != nil || w.pid != nativeFrontmostPID() {
		return false
	}
	current, e := w.focusedWindow(ctx, w.app)
	if e != nil {
		return false
	}
	defer w.release(current)
	return w.equal(current, w.win) != 0 && w.text(current, "AXTitle") == w.title && ctx.Err() == nil && w.pid == nativeFrontmostPID()
}
func (w *readerWindow) flag(el uintptr, key string) bool {
	v, _ := w.attr(el, key)
	if v == 0 {
		return false
	}
	defer w.release(v)
	return w.typeID(v) == w.boolID() && w.boolValue(v)
}

// Read only static text. No editable values, clipboard, document URLs,
// hidden panes or background applications. Budget exhaustion is explicit.
func nativeWindowText(ctx context.Context) object {
	w, e := bindReader(ctx)
	if e != nil {
		return failure(e)
	}
	defer w.close()
	_ = w.timeout(w.app, 0.35)
	r := localReading{}
	budget := 1100
	var visit func(uintptr, int) bool
	visit = func(el uintptr, depth int) bool {
		if ctx.Err() != nil || budget <= 0 || depth > 40 {
			r.partial = true
			return false
		}
		budget--
		role := w.text(el, "AXRole")
		if role == "" || skipTextSubtree(role, w.text(el, "AXSubrole")) || w.flag(el, "AXHidden") || w.flag(el, "AXProtectedContent") {
			return true
		}
		if role == "AXStaticText" {
			v, _ := w.attr(el, "AXValue")
			if v != 0 {
				defer w.release(v)
				if w.typeID(v) == w.stringID() {
					buf := make([]byte, 32768)
					if !w.cfGetString(v, &buf[0], int64(len(buf)), 0x08000100) {
						r.partial = true
						return true
					}
					return r.appendText(strings.SplitN(string(buf), "\x00", 2)[0])
				}
			}
			return true
		}
		list, _ := w.attr(el, "AXVisibleChildren")
		if list == 0 {
			list, _ = w.attr(el, "AXChildren")
		}
		if list == 0 {
			return true
		}
		defer w.release(list)
		if w.typeID(list) != w.arrayID() {
			return true
		}
		n := w.count(list)
		for i := int64(0); i < n; i++ {
			if child := w.at(list, i); child != 0 && !visit(child, depth+1) {
				return false
			}
		}
		return true
	}
	visit(w.win, 0)
	if !w.current(ctx) {
		return failure(errSceneWindowChanged)
	}
	if len(r.lines) == 0 {
		return failure(errors.New("Приложение не предоставило статический текст. Можно подготовить снимок экрана"))
	}
	return ok(object{"status": "local_text", "app": w.name, "text": strings.Join(r.lines, "\n"), "partial": r.partial})
}

type readingTarget struct {
	ref          uintptr
	menu, active bool
}

func (w *readerWindow) responseMenu(el uintptr) bool {
	parent, _ := w.attr(el, "AXParent")
	if parent == 0 {
		return false
	}
	defer w.release(parent)
	list, _ := w.attr(parent, "AXChildren")
	if list == 0 {
		return false
	}
	defer w.release(list)
	if w.typeID(list) != w.arrayID() || w.count(list) > 20 {
		return false
	}
	for i, n := int64(0), w.count(list); i < n; i++ {
		child := w.at(list, i)
		if child != 0 && w.text(child, "AXRole") == "AXButton" && responseSibling(w.label(child)) {
			return true
		}
	}
	return false
}

// The native ChatGPT command is the only route with a last-response policy.
// Generic button requests must still be unique and locally confirmed.
func (w *readerWindow) responseTarget(ctx context.Context, root uintptr, inMenu bool) (readingTarget, error) {
	var found readingTarget
	hits := 0
	e := w.walk(ctx, root, func(el uintptr, role string) bool {
		if inMenu && role != "AXMenuItem" && role != "AXButton" {
			return true
		}
		if role != "AXButton" && role != "AXMenuItem" && role != "AXMenuButton" {
			return true
		}
		label := w.label(el)
		active := stopAloudLabel(label)
		menu := !inMenu && responseMenuLabel(label) && w.responseMenu(el)
		if !isReadAloudLabel(label) && !active && !menu {
			return true
		}
		if w.flag(el, "AXHidden") || protectedControl(label) {
			return true
		}
		if active {
			found.active = true
			return true
		}
		if found.active {
			return true
		}
		// A direct read button takes precedence over an overflow button in its own row.
		if menu && found.ref != 0 && !found.menu {
			a, _ := w.attr(el, "AXParent")
			b, _ := w.attr(found.ref, "AXParent")
			if a != 0 {
				defer w.release(a)
			}
			if b != 0 {
				defer w.release(b)
			}
			if a == 0 || b == 0 || w.equal(a, b) != 0 {
				return true
			}
		}
		if found.ref != 0 {
			w.release(found.ref)
		}
		hits++
		found = readingTarget{ref: w.retain(el), menu: menu}
		return true
	})
	if e != nil || inMenu && hits > 1 {
		if found.ref != 0 {
			w.release(found.ref)
		}
		if e == nil {
			e = errors.New("В меню несколько кнопок озвучивания")
		}
		return readingTarget{}, e
	}
	return found, nil
}
func (w *readerWindow) readAction(ctx context.Context, root uintptr, inMenu bool) object {
	t, e := w.responseTarget(ctx, root, inMenu)
	if e != nil {
		return failure(e)
	}
	if t.ref != 0 {
		defer w.release(t.ref)
	}
	if t.active {
		return playbackResult("already_playing")
	}
	if t.ref == 0 {
		return playbackResult("missing_button")
	}
	if !w.current(ctx) {
		return failure(errSceneWindowChanged)
	}
	next, e := w.responseTarget(ctx, root, inMenu)
	if e != nil {
		return failure(e)
	}
	if next.ref != 0 {
		defer w.release(next.ref)
	}
	if next.active {
		return playbackResult("already_playing")
	}
	if next.ref == 0 || next.menu != t.menu || w.equal(t.ref, next.ref) == 0 || !w.enabled(t.ref) {
		return failure(errSceneWindowChanged)
	}
	label := w.label(t.ref)
	if protectedControl(label) || !(t.menu && responseMenuLabel(label) || !t.menu && isReadAloudLabel(label)) || !w.current(ctx) {
		return failure(errSceneWindowChanged)
	}
	action := w.cfString(0, "AXPress", 0x08000100)
	if action == 0 {
		return failure(errors.New("Нажатие недоступно"))
	}
	defer w.release(action)
	if code := w.press(t.ref, action); code != 0 {
		return failure(axError(code))
	}
	select {
	case <-ctx.Done():
		if t.menu {
			return failure(ctx.Err())
		}
		return playbackResult("press_accepted")
	case <-time.After(300 * time.Millisecond):
	}
	if t.menu {
		if !w.current(ctx) {
			return failure(errSceneWindowChanged)
		}
		// Only inspect a menu owned by this exact trigger. Do not select a global menu.
		sub, _ := w.attr(t.ref, "AXShownMenuUIElement")
		if sub == 0 {
			return w.readAction(ctx, t.ref, true)
		}
		defer w.release(sub)
		if w.text(sub, "AXRole") != "AXMenu" {
			return playbackResult("missing_button")
		}
		return w.readAction(ctx, sub, true)
	}
	if w.current(ctx) && stopAloudLabel(w.label(t.ref)) {
		return playbackResult("playing_observed")
	}
	return playbackResult("press_accepted")
}
func nativeReadResponse(ctx context.Context, pid int32) object {
	w, e := bindReader(ctx)
	if e != nil {
		return failure(e)
	}
	defer w.close()
	if w.pid != pid || nativeAppBundleID(w.pid) != "com.openai.chat" {
		return failure(errSceneWindowChanged)
	}
	return w.readAction(ctx, w.win, false)
}
