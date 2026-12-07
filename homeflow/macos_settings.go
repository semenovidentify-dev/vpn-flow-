package main

import (
 "context"
 "errors"
 "os/exec"
 "runtime"
)

// Apple identifies these Settings extensions in its Device Management schema.
// The URL route is OS-dependent; open success is not confirmation of the pane.
func typedSettingsURL(action string)string{
 panes:=map[string]string{
  "settings_wifi":"com.apple.wifi-settings-extension",
  "settings_bluetooth":"com.apple.BluetoothSettings",
  "settings_sound":"com.apple.Sound-Settings.extension",
  "settings_displays":"com.apple.Displays-Settings.extension",
 }
 if p:=panes[action];p!=""{return "x-apple.systempreferences:"+p}
 return ""
}
func openTypedSettingsPane(ctx context.Context,action string)object{
 url:=typedSettingsURL(action);if url==""{return failure(errors.New("Неизвестный раздел настроек"))}
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 if e:=exec.CommandContext(ctx,"/usr/bin/open",url).Run();e!=nil{return failure(errors.New("Не удалось открыть раздел настроек"))}
 return ok(object{"status":"open_accepted","section":action,"note":"Запрос открытия принят; точный раздел не подтверждён."})
}
