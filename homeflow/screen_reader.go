package main

import (
	"context"
	"errors"
	"strings"
	"unicode"
	"unicode/utf8"
)

func controlKey(s string) string {
	s = strings.ToLower(strings.TrimSpace(s))
	s = strings.NewReplacer("-", " ", "_", " ", "ё", "е", "…", " ").Replace(s)
	return strings.Join(strings.Fields(s), " ")
}
func controlMatches(label, query string) bool {
	if query == "" {
		return true
	}
	key := controlKey(query)
	return key != "" && strings.Contains(controlKey(label), key)
}

// Filter during the native traversal, before applying the 50-result display limit.
// Preparation and confirmation re-check the original, unnormalized label.
func (s *screenStore) findControl(ctx context.Context, q string) object {
	if controlKey(q) == "" || !validUIControlLabel("AXButton", q) {
		return failure(errors.New("Назови кнопку или часть её подписи"))
	}
	return s.inspectWith(ctx, func(c context.Context) (string, string, string, []screenControl, error) {
		return nativeAXInspectFiltered(c, q)
	})
}

func (s *screenStore) localWindowText(ctx context.Context) object {
	if !s.operationMu.TryLock() {
		return failure(errors.New("Окно занято другой операцией"))
	}
	defer s.operationMu.Unlock()
	s.invalidateControls()
	if ctx.Err() != nil {
		return failure(ctx.Err())
	}
	return nativeWindowText(ctx)
}

type localReading struct {
	lines   []string
	size    int
	partial bool
}

func skipTextSubtree(role, subrole string) bool {
	switch role {
	case "AXSecureTextField", "AXTextField", "AXTextArea", "AXComboBox", "AXSearchField", "AXPasswordField":
		return true
	}
	return strings.Contains(strings.ToLower(subrole), "secure") || strings.Contains(strings.ToLower(subrole), "password")
}
func (r *localReading) appendText(s string) bool {
	s = strings.TrimSpace(s)
	if s == "" || !utf8.ValidString(s) {
		return true
	}
	s = strings.Map(func(v rune) rune {
		if unicode.IsControl(v) && v != '\n' || unicode.Is(unicode.Cf, v) {
			return ' '
		}
		return v
	}, s)
	if len(r.lines) > 0 && r.lines[len(r.lines)-1] == s {
		return true
	}
	remaining := 6000 - r.size
	if remaining <= 0 || len(r.lines) >= 96 {
		r.partial = true
		return false
	}
	chars := []rune(s)
	if len(chars) > remaining {
		chars = chars[:remaining]
		r.partial = true
	}
	r.lines = append(r.lines, string(chars))
	r.size += len(chars) + 1
	return !r.partial
}

// Only exact, non-destructive playback actions qualify for direct activation.
func isReadAloudLabel(s string) bool {
	switch controlKey(s) {
	case "read aloud", "readaloud", "read response aloud", "read message aloud", "read aloud button", "read aloud response", "прочитать вслух", "читать вслух", "прочесть вслух", "прочитать ответ вслух", "озвучить", "озвучить ответ", "озвучить сообщение":
		return true
	}
	return false
}
func stopAloudLabel(s string) bool {
	switch controlKey(s) {
	case "stop reading", "stop reading aloud", "stop read aloud", "stop playback", "остановить чтение", "остановить чтение вслух", "остановить воспроизведение", "остановить озвучивание", "остановить озвучку":
		return true
	}
	return false
}
func responseMenuLabel(s string) bool {
	switch controlKey(s) {
	case "more", "more actions", "more options", "more response actions", "еще", "другие действия", "больше действий", "дополнительно":
		return true
	}
	return false
}
func responseSibling(s string) bool {
	switch controlKey(s) {
	case "copy response", "copy answer", "good response", "bad response", "good answer", "bad answer", "копировать ответ", "скопировать ответ", "хороший ответ", "плохой ответ":
		return true
	}
	return false
}
func (s *screenStore) readResponse(ctx context.Context) object {
	if !s.operationMu.TryLock() {
		return failure(errors.New("Другая операция с окном ещё выполняется"))
	}
	defer s.operationMu.Unlock()
	s.invalidateControls()
	if ctx.Err() != nil {
		return failure(ctx.Err())
	}
	pid := nativeFrontmostPID()
	switch nativeAppBundleID(pid) {
	case "com.google.Chrome":
		return chatGPTWebRead(ctx)
	case "com.openai.chat":
		return nativeReadResponse(ctx, pid)
	default:
		return failure(errors.New("Открой окно ChatGPT или его вкладку в Chrome и повтори просьбу"))
	}
}
func playbackResult(status string) object {
	switch status {
	case "press_accepted":
		return ok(object{"status": "button_pressed", "note": "Нажатие принято, звук не проверен. Не нажимай повторно."})
	case "playing_observed":
		return ok(object{"status": "playback_control_changed", "note": "Вместо запуска появилась кнопка остановки. Слышимость не проверялась."})
	case "already_playing":
		return ok(object{"status": "already_playing", "note": "Уже видна кнопка остановки. Не нажимала."})
	case "not_chatgpt", "no_window", "not_running":
		return failure(errors.New("В активном окне Chrome открой нужный диалог ChatGPT"))
	case "ambiguous":
		return failure(errors.New("Несколько подходящих элементов ответа. Открой меню нужного ответа и повтори"))
	case "missing_reply":
		return failure(errors.New("Последний ответ ChatGPT пока не найден"))
	case "changed":
		return failure(errSceneWindowChanged)
	default:
		return failure(errors.New("Кнопка «Прочитать вслух» не найдена. Открой меню последнего ответа и повтори"))
	}
}
