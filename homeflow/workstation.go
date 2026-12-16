package main
import (
 "context"
 "crypto/rand"
 "encoding/hex"
 "errors"
 "io"
 "image/png"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strings"
 "sync"
 "time"
 "unicode"
)
type workstationStore struct{
 mu sync.Mutex
 root string
 screenshotDir string
 screenshot string
 commandID string
 commandText string
 commandUntil time.Time
 files fileScanStore
 modulesOnce sync.Once
 modules *moduleRegistry
}
func newWorkstation()*workstationStore{
 home,_:=os.UserHomeDir()
 return &workstationStore{root:filepath.Join(home,"Downloads"),screenshotDir:filepath.Join(home,"Library","Application Support","Home Flow","Screenshots")}
}
func permissionPane(ctx context.Context,action string)object{
 var pane string
 switch action{
 case "settings_accessibility":pane="Privacy_Accessibility"
 case "settings_automation":pane="Privacy_Automation"
 default:return failure(errors.New("Неизвестный раздел"))
 }
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 if _,e:=permissionTargetBundlePath();e!=nil{return failure(e)}
 if e:=permissionSettings(ctx,pane);e!=nil{return failure(errors.New("Не удалось открыть настройки"))}
 return ok(object{"status":"open_accepted","note":"Запрос открытия раздела принят. macOS требует, чтобы пользователь сам подтвердил разрешение."})
}
// Write the image as public.png, not a path or text. The fixed script only
// receives a private local screenshot path. Do not read the previous clipboard.
const screenshotClipboardScript = `ObjC.import('AppKit');
function run(argv) {
 if(argv.length!==1) return 'copy_failed';
 var data=$.NSData.dataWithContentsOfFile(argv[0]);
 if(!data || !data.length) return 'copy_failed';
 var board=$.NSPasteboard.generalPasteboard;
 board.clearContents;
 return board.setDataForType(data,$.NSPasteboardTypePNG)?'copied':'copy_failed';
}`
func copyScreenshotPNG(ctx context.Context,path string)error{
 if runtime.GOOS!="darwin"{return errors.New("Требуется macOS")}
 c,cancel:=context.WithTimeout(ctx,4*time.Second);defer cancel()
 b,e:=exec.CommandContext(c,"/usr/bin/osascript","-l","JavaScript","-e",screenshotClipboardScript,path).Output()
 if e!=nil||strings.TrimSpace(string(b))!="copied"{return errors.New("Копирование в буфер не подтверждено")}
 return nil
}
func validScreenshotPNG(path string)bool{
 f,e:=os.Open(path);if e!=nil{return false};defer f.Close()
 cfg,e:=png.DecodeConfig(f);return e==nil&&cfg.Width>0&&cfg.Height>0
}

func (s *workstationStore) capture(ctx context.Context)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 _,permission:=nativePermissionState();if permission!="granted"{return failure(errors.New("macOS не подтвердила доступ к экрану для текущего процесса. Снимок не создавался."))}
 s.mu.Lock();defer s.mu.Unlock()
 if e:=os.MkdirAll(s.screenshotDir,0700);e!=nil{return failure(errors.New("Не удалось создать папку снимков"))}
 st,e:=os.Lstat(s.screenshotDir);if e!=nil||!st.IsDir()||st.Mode()&os.ModeSymlink!=0{return failure(errors.New("Папка снимков недоступна"))}
 f,e:=os.CreateTemp(s.screenshotDir,"screen-*.png");if e!=nil{return failure(errors.New("Не удалось создать снимок"))}
 path:=f.Name();_ = f.Close()
 if e=exec.CommandContext(ctx,"/usr/sbin/screencapture","-x","-m","-t","png",path).Run();e!=nil{_ = os.Remove(path);return failure(errors.New("Снимок не создан; проверь разрешение Запись экрана в macOS"))}
 st,e=os.Lstat(path);if e!=nil||!st.Mode().IsRegular()||st.Size()<100||!validScreenshotPNG(path){_ = os.Remove(path);return failure(errors.New("PNG снимка не подтверждён"))}
 if e=os.Chmod(path,0600);e!=nil{_ = os.Remove(path);return failure(errors.New("Не удалось защитить файл снимка"))};s.screenshot=path
 // An explicit screenshot command replaces the local clipboard; no bytes
 // or path go to Gemini. A clipboard failure never discards the saved PNG.
 if e=copyScreenshotPNG(ctx,path);e!=nil{return ok(object{"status":"saved","clipboard":"not_confirmed","note":"Снимок сохранён локально, но копирование в буфер не подтверждено. Можно открыть его в Finder."})}
 return ok(object{"status":"saved_and_copied","clipboard":"copied","note":"Снимок сохранён и скопирован в буфер обмена. Можно вставить ⌘V. Отправка не выполнялась."})
}
func (s *workstationStore) revealScreenshot(ctx context.Context)object{
 s.mu.Lock();path:=s.screenshot;s.mu.Unlock()
 if path==""{return failure(errors.New("В текущем сеансе снимок ещё не создавался"))}
 if st,e:=os.Lstat(path);e!=nil||!st.Mode().IsRegular(){return failure(errors.New("Снимок недоступен"))}
 if e:=exec.CommandContext(ctx,"/usr/bin/open","-R",path).Run();e!=nil{return failure(errors.New("Finder не открыл снимок"))}
 return ok(object{"status":"revealed","note":"Снимок выделен в Finder. Можно вручную прикрепить к нужному чату."})
}
func findArchive(root,q string)(string,error){
 q=strings.TrimSpace(q)
 if q==""||len([]rune(q))>180||strings.ContainsAny(q,"/\\\x00\r\n"){return "",errors.New("Укажи название ZIP без пути")}
 st,e:=os.Lstat(root);if e!=nil||!st.IsDir()||st.Mode()&os.ModeSymlink!=0{return "",errors.New("Загрузки недоступны")}
 entries,e:=os.ReadDir(root);if e!=nil{return "",errors.New("Нет доступа к Загрузкам")}
 key:=strings.ToLower(q);if !strings.HasSuffix(key,".zip"){key+=".zip"}
 if len([]rune(projectKey(strings.TrimSuffix(key,".zip"))))<3{return "",errors.New("Укажи более точное название ZIP")}
 exact,partial:=[]string{},[]string{}
 for _,v:=range entries{
  n:=v.Name()
  if !strings.EqualFold(filepath.Ext(n),".zip")||strings.HasPrefix(n,"."){continue}
  info,e:=v.Info();if e!=nil||!info.Mode().IsRegular(){continue}
  if strings.EqualFold(n,key){exact=append(exact,n)}else if strings.Contains(projectKey(strings.TrimSuffix(n,filepath.Ext(n))),projectKey(strings.TrimSuffix(key,".zip"))){partial=append(partial,n)}
 }
 if len(exact)==1{return filepath.Join(root,exact[0]),nil}
 if len(exact)>1||len(partial)>1{return "",errors.New("Несколько подходящих ZIP; уточни имя или номер версии")}
 if len(partial)==1{return filepath.Join(root,partial[0]),nil}
 return "",errors.New("ZIP не найден в верхнем уровне Загрузок")
}
func (s *workstationStore) revealArchive(ctx context.Context,q string)object{
 path,e:=findArchive(s.root,q);if e!=nil{return failure(e)}
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 if e=exec.CommandContext(ctx,"/usr/bin/open","-R",path).Run();e!=nil{return failure(errors.New("Finder не открыл архив"))}
 return ok(object{"status":"revealed","note":"ZIP выделен в Finder. Не распакован и не запущен."})
}
func safePasteText(text string)bool{
 if strings.TrimSpace(text)==""||len(text)>8192{return false}
 // A pasted newline, ESC or other control character might execute shell input.
 for _,r:=range text{if unicode.IsControl(r)||unicode.In(r,unicode.Cf,unicode.Zl,unicode.Zp){return false}}
 return true
}
func clipboardText(ctx context.Context)(string,error){
 if runtime.GOOS!="darwin"{return "",errors.New("Требуется macOS")}
 cmd:=exec.CommandContext(ctx,"/usr/bin/pbpaste","-Prefer","txt")
 pipe,e:=cmd.StdoutPipe();if e!=nil{return "",errors.New("Буфер недоступен")}
 if e=cmd.Start();e!=nil{return "",errors.New("Буфер недоступен")}
 b,e:=io.ReadAll(io.LimitReader(pipe,8193));if e!=nil||len(b)>8192{_ = cmd.Process.Kill();_ = cmd.Wait();return "",errors.New("Текст слишком длинный")}
 if e=cmd.Wait();e!=nil{return "",errors.New("Не удалось прочитать буфер")}
 text:=string(b)
 if !safePasteText(text){return "",errors.New("Вставка разрешена только для одной строки без управляющих символов. Многострочные команды вставляй вручную.")}
 return text,nil
}
func (s *workstationStore) previewCommand(ctx context.Context)object{
 text,e:=clipboardText(ctx);if e!=nil{return failure(e)}
 raw:=make([]byte,16);if _,e=rand.Read(raw);e!=nil{return failure(errors.New("Не удалось создать план"))}
 s.mu.Lock();defer s.mu.Unlock()
 s.commandID=hex.EncodeToString(raw);s.commandText=text;s.commandUntil=time.Now().Add(2*time.Minute)
 // Only the authenticated local GUI route returns the preview; never /tool.
 return ok(object{"id":s.commandID,"preview":text})
}
const terminalPasteScript=`on run argv
tell application "Terminal"
 activate
 set newTab to do script ""
 set newWindow to front window
 delay 0.4
 if selected tab of newWindow is not newTab then return "changed"
end tell
tell application "System Events"
 if not (exists application process "Terminal") then return "changed"
 if frontmost of application process "Terminal" is not true then return "changed"
end tell
return "terminal_ready"
end run`
func (s *workstationStore) pasteCommand(ctx context.Context,id string)object{
 s.mu.Lock()
 if id==""||id!=s.commandID||time.Now().After(s.commandUntil){s.mu.Unlock();return failure(errors.New("План устарел"))}
 expected:=s.commandText;s.commandID="";s.commandText="";s.mu.Unlock()
 text,e:=clipboardText(ctx);if e!=nil{return failure(e)}
 if text!=expected||!safePasteText(text){return failure(errors.New("Буфер изменился. Подготовь команду заново."))}
 // Do not inject a shell command; the user performs the paste and execution.
 status,e:=macScript(ctx,terminalPasteScript)
 if e!=nil{return failure(e)}
 if status!="terminal_ready"{return failure(errors.New("Вставка не подтверждена; не повторяю автоматически"))}
 return ok(object{"status":"terminal_ready","note":"Новое окно Терминала готово. Нажми ⌘V, проверь текст и нажми Enter самостоятельно."})
}
func (s *workstationStore) command(ctx context.Context,a map[string]string)object{
 if r,found:=workstationModules(s).invoke(ctx,a["action"],a);found{return r}
 return failure(errors.New("Неизвестное действие"))
}
func (s *workstationStore) legacyCommand(ctx context.Context,a map[string]string)object{
 switch a["action"]{
 case "settings_accessibility","settings_automation":return permissionPane(ctx,a["action"])
 case "folder_open":return openStandardMacFolder(ctx,a["query"])
 case "file_search":return s.files.run(ctx,"search",a["scope"],a["query"])
 case "duplicates_scan":return s.files.run(ctx,"duplicates",a["scope"],"")
 case "settings_wifi","settings_bluetooth","settings_sound","settings_displays":return openTypedSettingsPane(ctx,a["action"])
 case "screenshot":return s.capture(ctx)
 case "screenshot_reveal":return s.revealScreenshot(ctx)
 case "archive_reveal":return s.revealArchive(ctx,a["query"])
 case "command_prepare":return ok(object{"status":"local_preview_requested","note":"Открываю локальный предварительный просмотр. Не выполняю и не читаю команду модели."})
 default:return failure(errors.New("Неизвестное действие"))
 }
}

const chatGPTWebScript=`on run argv
set fixedScript to item 1 of argv
if application "Google Chrome" is not running then return "not_running"
tell application "Google Chrome"
 if (count of windows) is 0 then return "no_window"
 set t to active tab of front window
 if URL of t does not start with "https://chatgpt.com/" then return "not_chatgpt"
 return execute t javascript fixedScript
end tell
end run`
// Fixed code only. Bind a menu follow-up to the exact last turn that opened it.
// No message body, page code, clipboard data or arbitrary selector crosses the bridge.
const chatGPTWebReadJS=`(()=>{
 if(location.origin!=='https://chatgpt.com')return 'not_chatgpt';
 const messages=[...document.querySelectorAll('[data-message-author-role="assistant"]')];
 if(!messages.length)return 'missing_reply';
 const msg=messages[messages.length-1],turn=msg.closest('article,[data-testid^="conversation-turn-"]')||msg;
 const mode='FIRST',stamp='LOCAL_MARK';
 const norm=s=>(s||'').trim().toLowerCase().replace(/ё/g,'е').replace(/[-_…\s]+/g,' ').trim();
 const labels=b=>[b.getAttribute('aria-label'),b.getAttribute('title'),b.getAttribute('data-testid'),b.innerText].map(norm).filter(Boolean);
 const visible=b=>!b.disabled&&b.getAttribute('aria-disabled')!=='true'&&b.getAttribute('aria-hidden')!=='true'&&b.getClientRects().length;
 const read=s=>/^(?:read ?aloud(?: button| response)?|read (?:response|message) aloud|про(?:читать|честь) (?:ответ )?вслух|читать вслух|озвучить(?: ответ| сообщение)?)$/.test(s);
 const stop=s=>/^(?:stop (?:read(?:ing)?(?: aloud)?|playback)|остановить (?:чтение(?: вслух)?|воспроизведение|озвучивание|озвучку))$/.test(s);
 const more=s=>/^(?:more(?: actions| options| response actions)?|еще|другие действия|больше действий|дополнительно)$/.test(s);
 const row=[...turn.querySelectorAll('button,[role="button"]')].filter(b=>visible(b)&&!b.closest?.('pre,code,[contenteditable="true"],[data-message-author-role="user"]'));
 const unique=bs=>bs.filter((b,i)=>!bs.some((a,j)=>j!==i&&b.contains?.(a)));
 const act=bs=>{
  if(bs.some(b=>labels(b).some(stop)))return 'already_playing';
  const found=unique(bs.filter(b=>labels(b).some(read)&&!labels(b).some(s=>/stop|останов|отправ|удал|delete|send/.test(s))));
  if(found.length!==1)return found.length?'ambiguous':'missing_button';
  found[0].click();return 'press_accepted';
 };
 if(mode==='VERIFY'){
  if(turn.getAttribute('data-hf-read')!==stamp)return 'changed';
  turn.removeAttribute('data-hf-read');
  return row.some(b=>labels(b).some(stop))?'playing_observed':'press_accepted';
 }
 if(mode==='FIRST'){
  turn.setAttribute?.('data-hf-read',stamp);
  const direct=act(row);if(direct!=='missing_button')return direct;
 }
 if(turn.getAttribute?.('data-hf-read')!==stamp)return mode==='FIRST'?'missing_button':'changed';
 const toggles=unique(row.filter(b=>labels(b).some(more)&&!b.closest?.('pre,code,[contenteditable="true"]')));
 if(toggles.length!==1)return toggles.length?'ambiguous':'missing_button';
 const b=toggles[0];
 if(mode==='FIRST'&&b.getAttribute('aria-expanded')!=='true'&&b.getAttribute('data-state')!=='open'){
  b.click();return 'menu_opened';
 }
 const menus=[...document.querySelectorAll('[role="menu"]')].filter(visible);
 const linked=menus.filter(m=>(m.id&&m.id===b.getAttribute('aria-controls'))||(b.id&&b.id===m.getAttribute('aria-labelledby'))||turn.contains(m));
 const menu=linked.length===1?linked[0]:menus.length===1&&(b.getAttribute('aria-expanded')==='true'||b.getAttribute('data-state')==='open')?menus[0]:null;
 if(!menu)return 'missing_button';
 return act([...menu.querySelectorAll('[role="menuitem"],button')].filter(visible));
})()`
func chatGPTWebRead(ctx context.Context)object{
 stamp:=screenID();pid:=nativeFrontmostPID()
 if stamp==""||pid<=0||nativeAppBundleID(pid)!="com.google.Chrome"{return failure(errSceneWindowChanged)}
 run:=func(mode string)(string,error){
  if ctx.Err()!=nil||nativeFrontmostPID()!=pid{return "",errSceneWindowChanged}
  js:=strings.NewReplacer("'FIRST',stamp=","'"+mode+"',stamp=","LOCAL_MARK",stamp).Replace(chatGPTWebReadJS)
  return macScript(ctx,chatGPTWebScript,js)
 }
 status,e:=run("FIRST")
 if e==nil&&status=="menu_opened"{
  select{case <-ctx.Done():return failure(ctx.Err());case <-time.After(300*time.Millisecond):}
  status,e=run("MENU")
 }
 if e!=nil{return failure(e)}
 if status=="press_accepted"{
  select{case <-ctx.Done():return playbackResult(status);case <-time.After(420*time.Millisecond):}
  // A read-only second observation can never replay a click.
  if after,err:=run("VERIFY");err==nil&&after=="playing_observed"{status=after}
 }
 return playbackResult(status)
}
