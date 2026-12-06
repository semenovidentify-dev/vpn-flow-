package main

import (
	"context"
	"errors"
	"os/exec"
	"runtime"
	"strings"
)

// Only fixed app names; no arbitrary commands, arguments, or paths.
var macApps = map[string][]string{"telegram": {"Telegram", "Telegram Desktop"}, "chrome": {"Google Chrome"}, "safari": {"Safari"}, "finder": {"Finder"}, "notes": {"Notes"}, "calendar": {"Calendar"}, "calculator": {"Calculator"}, "terminal": {"Terminal"}, "settings": {"System Settings"}, "photoshop": {"Adobe Photoshop 2026", "Adobe Photoshop 2025", "Adobe Photoshop"}, "figma": {"Figma"}, "chatgpt": {"ChatGPT", "ChatGPT Classic"}}

func launchMac(ctx context.Context, name string, run func(context.Context, string) error) object {
	apps := macApps[strings.ToLower(strings.TrimSpace(name))]
	if len(apps) == 0 {
		return failure(errors.New("Это приложение ещё не добавлено"))
	}
	for _, a := range apps {
		if run(ctx, a) == nil {
			return ok(object{"app": a, "status": "launch_accepted"})
		}
		if ctx.Err() != nil {
			break
		}
	}
	return failure(errors.New("Не удалось открыть приложение; проверь, установлено ли оно"))
}
func openMac(ctx context.Context, a string) error {
	if runtime.GOOS != "darwin" {
		return errors.New("Требуется macOS")
	}
	return exec.CommandContext(ctx, "/usr/bin/open", "-a", a).Run()
}

// Try AXMinimized, then the actual accessibility minimize button. Do not hide or quit.
func minimizeMac(ctx context.Context,name string) object {
 name=strings.ToLower(strings.TrimSpace(name))
 apps:=macApps[name]
 if len(apps)==0{return failure(errors.New("Уточни приложение из разрешённого списка"))}
 bundle:=""
 if name=="chatgpt"{bundle="com.openai.chat"}
 script:=`on run argv
set appName to item 1 of argv
set wantedBundle to item 2 of argv
tell application "System Events"
 set targetProc to missing value
 if wantedBundle is not "" then
  try
   set matching to every application process whose bundle identifier is wantedBundle
   if (count of matching) is 1 then set targetProc to item 1 of matching
  end try
 end if
 if targetProc is missing value then
  if not (exists application process appName) then return "not_running"
  set targetProc to application process appName
 end if
 tell targetProc
  if (count of windows) is 0 then return "no_window"
  set targetWindow to window 1
  try
   set targetWindow to value of attribute "AXFocusedWindow"
  end try
  try
   if value of attribute "AXMinimized" of targetWindow is true then return "minimized"
  end try
  try
   set value of attribute "AXMinimized" of targetWindow to true
   delay 0.15
   if value of attribute "AXMinimized" of targetWindow is true then return "minimized"
  end try
  try
   set miniButton to value of attribute "AXMinimizeButton" of targetWindow
   if miniButton is not missing value then
    perform action "AXPress" of miniButton
    delay 0.3
    if value of attribute "AXMinimized" of targetWindow is true then return "minimized"
   end if
  end try
  return "unconfirmed"
 end tell
end tell
end run`
 for _,app:=range apps {
  status,e:=macScript(ctx,script,app,bundle)
  if e!=nil{return failure(e)}
  switch status{case "minimized":return ok(object{"app":app,"status":"minimized"});case "not_running","no_window":continue;default:return failure(errors.New("Окно не подтвердило сворачивание. Возможно, полноэкранный режим или нестандартное окно"))}
 }
 return failure(errors.New("Открытое окно приложения не найдено"))
}
