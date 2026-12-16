//go:build darwin

package main
import (
 "context"
 "errors"
 "fmt"
 "strconv"
 "strings"
 "sync"
 "time"
 "github.com/ebitengine/purego"
)
type axDirectAPI struct{
 equal func(uintptr,uintptr)uint8
 trusted func()uint8
 system func()uintptr
 app func(int32)uintptr
 pid func(uintptr,*int32)int32
 copy func(uintptr,uintptr,*uintptr)int32
 timeout func(uintptr,float32)int32
 press func(uintptr,uintptr)int32
 cfString func(uintptr,string,uint32)uintptr
 cfGetString func(uintptr,*byte,int64,uint32)bool
 count func(uintptr)int64
 at func(uintptr,int64)uintptr
 typeID func(uintptr)uintptr
 stringID func()uintptr
 arrayID func()uintptr
 boolID func()uintptr
 boolValue func(uintptr)bool
 retain func(uintptr)uintptr
 release func(uintptr)
}
var axDirectOnce sync.Once
var axDirect axDirectAPI
var axDirectErr error
func loadAXDirect()(p axDirectAPI,e error){
 defer func(){if recover()!=nil{e=errors.New("Не удалось загрузить нативный API Accessibility")}}()
 a,e:=purego.Dlopen("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices",purego.RTLD_LAZY|purego.RTLD_GLOBAL);if e!=nil{return p,e}
 c,e:=purego.Dlopen("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation",purego.RTLD_LAZY|purego.RTLD_GLOBAL);if e!=nil{return p,e}
 purego.RegisterLibFunc(&p.equal,c,"CFEqual")
 purego.RegisterLibFunc(&p.trusted,a,"AXIsProcessTrusted")
 purego.RegisterLibFunc(&p.system,a,"AXUIElementCreateSystemWide")
 purego.RegisterLibFunc(&p.app,a,"AXUIElementCreateApplication")
 purego.RegisterLibFunc(&p.pid,a,"AXUIElementGetPid")
 purego.RegisterLibFunc(&p.copy,a,"AXUIElementCopyAttributeValue")
 purego.RegisterLibFunc(&p.timeout,a,"AXUIElementSetMessagingTimeout")
 purego.RegisterLibFunc(&p.press,a,"AXUIElementPerformAction")
 purego.RegisterLibFunc(&p.cfString,c,"CFStringCreateWithCString")
 purego.RegisterLibFunc(&p.cfGetString,c,"CFStringGetCString")
 purego.RegisterLibFunc(&p.count,c,"CFArrayGetCount")
 purego.RegisterLibFunc(&p.at,c,"CFArrayGetValueAtIndex")
 purego.RegisterLibFunc(&p.typeID,c,"CFGetTypeID")
 purego.RegisterLibFunc(&p.stringID,c,"CFStringGetTypeID")
 purego.RegisterLibFunc(&p.arrayID,c,"CFArrayGetTypeID")
 purego.RegisterLibFunc(&p.boolID,c,"CFBooleanGetTypeID")
 purego.RegisterLibFunc(&p.boolValue,c,"CFBooleanGetValue")
 purego.RegisterLibFunc(&p.retain,c,"CFRetain")
 purego.RegisterLibFunc(&p.release,c,"CFRelease")
 return p,nil
}
func directAPI()(axDirectAPI,error){
 axDirectOnce.Do(func(){axDirect,axDirectErr=loadAXDirect()})
 return axDirect,axDirectErr
}
func axError(code int32)error{
 switch code{
 case -25211:return errors.New("Нативный Accessibility API отключён для Home Flow (-25211)")
 case -25204:return errors.New("Приложение не ответило на AX-запрос (-25204); это не доказательство отсутствия разрешения")
 case -25205,-25212:return errors.New("Приложение не предоставляет нужный AX-атрибут или окно")
 default:return fmt.Errorf("Нативный Accessibility: код %d",code)
 }
}
func(p axDirectAPI) attr(el uintptr,key string)(uintptr,int32){
 if el==0{return 0,-25202}
 k:=p.cfString(0,key,0x08000100);if k==0{return 0,-25201};defer p.release(k)
 var v uintptr
 code:=p.copy(el,k,&v);if code!=0{if v!=0{p.release(v)};return 0,code}
 return v,0
}
func(p axDirectAPI) text(el uintptr,key string)string{
 v,_:=p.attr(el,key);if v==0{return ""};defer p.release(v)
 if p.typeID(v)!=p.stringID(){return ""}
 b:=make([]byte,1024);if !p.cfGetString(v,&b[0],int64(len(b)),0x08000100){return ""}
 return screenClean(strings.SplitN(string(b),"\x00",2)[0])
}
func(p axDirectAPI) appName(app uintptr,pid int32)string{
 if s:=p.text(app,"AXTitle");s!=""{return s}
 return screenClean(nativeAppName(pid))
}
func(p axDirectAPI) label(el uintptr)string{
 first:=""
 for _,k:=range []string{"AXTitle","AXDescription","AXHelp","AXIdentifier"}{if s:=p.text(el,k);s!=""{if stopAloudLabel(s)||protectedControl(s){return s};if isReadAloudLabel(s)||first==""{first=s}}}
 return first
}
// Lab lookup uses exact matches in every supported AX naming attribute.
// Do not change production control labels or authorization rules.
func(p axDirectAPI) labLabel(el uintptr)bool{
 for _,k:=range []string{"AXTitle","AXDescription","AXHelp","AXIdentifier"}{
  if p.text(el,k)=="Home Flow Test Button"{return true}
 }
 return false
}
func(p axDirectAPI) enabled(el uintptr)bool{
 v,_:=p.attr(el,"AXEnabled");if v==0{return false};defer p.release(v)
 return p.typeID(v)==p.boolID()&&p.boolValue(v)
}
// NSWorkspace fallback stays inside the same AppKit process. It does
// not spawn osascript, change focus or require Apple Events permission.
func frontmostPID(ctx context.Context)(int32,error){
 if e:=ctx.Err();e!=nil{return 0,e}
 id:=nativeFrontmostPID()
 if id<=0{return 0,errors.New("NSWorkspace не подтвердил PID активного приложения")}
 return id,nil
}
func(p axDirectAPI) visibleApp(ctx context.Context)(uintptr,int32,error){
 sys:=p.system();if sys==0{return 0,0,errors.New("Системный AX-объект недоступен")};defer p.release(sys)
 // Set the per-process default before creating/querying an application object.
 _=p.timeout(sys,1.8)
 app,code:=p.attr(sys,"AXFocusedApplication")
 if code==0&&app!=0{
  var id int32
  if code=p.pid(app,&id);code==0&&id>0{_=p.timeout(app,2.0);return app,id,nil}
  p.release(app)
 }
 if code==-25211{return 0,0,fmt.Errorf("AXFocusedApplication: %w",axError(code))}
 id,e:=frontmostPID(ctx)
 if e!=nil{return 0,0,fmt.Errorf("AXFocusedApplication (код %d); резерв NSWorkspace: %w",code,e)}
 app=p.app(id);if app==0{return 0,0,errors.New("Не удалось создать AX-объект для PID активного приложения")}
 _=p.timeout(app,2.0)
 return app,id,nil
}
func(p axDirectAPI) focusedWindow(ctx context.Context,app uintptr)(uintptr,error){
 win,code:=p.attr(app,"AXFocusedWindow");if win!=0{return win,nil}
 if code==-25204&&ctx.Err()==nil{
  select{case <-ctx.Done():return 0,ctx.Err();case <-time.After(160*time.Millisecond):}
  win,code=p.attr(app,"AXFocusedWindow");if win!=0{return win,nil}
 }
 if code==-25211||code==-25204{return 0,fmt.Errorf("AXFocusedWindow: %w",axError(code))}
 // Only use AXMainWindow for unsupported/missing focused-window attribute,
 // and only if the app exposes exactly one window. Never guess among windows.
 if code==-25205||code==-25212||code==0{
  list,c:=p.attr(app,"AXWindows");if c==0&&list!=0{
   defer p.release(list)
   if p.typeID(list)==p.arrayID()&&p.count(list)==1{
    w:=p.at(list,0);if w!=0{return p.retain(w),nil}
   }
  }
 }
 return 0,fmt.Errorf("AXFocusedWindow: активное окно не подтверждено (код %d)",code)
}
func axRoleAllowed(r string)bool{switch r{case "AXButton","AXCheckBox","AXRadioButton","AXPopUpButton","AXLink","AXMenuButton","AXMenuItem":return true};return false}
func(p axDirectAPI) walk(ctx context.Context,root uintptr,visit func(uintptr,string)bool)error{
 budget:=1400
 var recur func(uintptr,int)bool
 recur=func(el uintptr,depth int)bool{
  if ctx.Err()!=nil||budget<=0||depth>32{return false}
  budget--
  role:=p.text(el,"AXRole")
  if role=="AXSecureTextField"{return true}
  if axRoleAllowed(role)&&p.enabled(el){if !visit(el,role){return false}}
  v,_:=p.attr(el,"AXChildren");if v==0{return true};defer p.release(v)
  if p.typeID(v)!=p.arrayID(){return true}
  n:=p.count(v)
  for i:=int64(0);i<n;i++{if !recur(p.at(v,i),depth+1){return false}}
  return true
 }
 if !recur(root,0){if ctx.Err()!=nil{return ctx.Err()};return errors.New("AXChildren: дерево слишком большое или достигнут лимит обхода")}
 return nil
}
// Diagnostic search must not reuse the UI preview's 50-control limit.
// Count every matching enabled button within the same bounded traversal;
// a partial tree is never proof of uniqueness.
func nativeAXLabFind(ctx context.Context,expectedTitle string)(string,string,string,int,error){
 p,e:=directAPI();if e!=nil{return "","","",0,e}
 if p.trusted()==0{return "","","",0,axError(-25211)}
 app,pid,e:=p.visibleApp(ctx);if e!=nil{return "","","",0,e};defer p.release(app)
 win,e:=p.focusedWindow(ctx,app);if e!=nil{return "","","",0,e};defer p.release(win)
 name,title:=p.appName(app,pid),p.text(win,"AXTitle")
 if nativeAppBundleID(pid)!="com.google.Chrome"||!strings.Contains(title,expectedTitle){return name,strconv.Itoa(int(pid)),title,0,errors.New("Тестовое окно Chrome не подтверждено")}
 hits:=0
 e=p.walk(ctx,win,func(el uintptr,role string)bool{if role=="AXButton"&&p.labLabel(el){hits++};return true})
 return name,strconv.Itoa(int(pid)),title,hits,e
}
func nativeAXInspect(ctx context.Context)(string,string,string,[]screenControl,error){return nativeAXInspectFiltered(ctx,"")}
func nativeAXInspectFiltered(ctx context.Context,query string)(string,string,string,[]screenControl,error){
 p,e:=directAPI();if e!=nil{return "","","",nil,e}
 if p.trusted()==0{return "","","",nil,axError(-25211)}
 app,pid,e:=p.visibleApp(ctx);if e!=nil{return "","","",nil,e};defer p.release(app)
 win,e:=p.focusedWindow(ctx,app);if e!=nil{return "","","",nil,e};defer p.release(win)
 name:=p.appName(app,pid);if name==""{return "","","",nil,errors.New("Имя активного приложения не подтверждено")}
 title:=p.text(win,"AXTitle")
 if role,code:=p.attr(win,"AXRole");role!=0{p.release(role)}else if code!=0{return "","","",nil,fmt.Errorf("AXRole окна: %w",axError(code))}
 if protectedScreenApp(name)||protectedScreenApp(title){return "","","",nil,errors.New("Защищённое окно не читаю")}
 controls:=[]screenControl{}
 e=p.walk(ctx,win,func(el uintptr,role string)bool{
  if len(controls)>=50{return true}
  if s:=p.label(el);s!=""&&controlMatches(s,query){controls=append(controls,screenControl{Index:len(controls)+1,Role:role,Label:s})}
  return true
 })
 if e!=nil&&(query!=""||len(controls)==0){return "","","",nil,e}
 if nativeFrontmostPID()!=pid||ctx.Err()!=nil{return "","","",nil,errSceneWindowChanged}
 if len(controls)==0{return name,strconv.Itoa(int(pid)),title,controls,nil}
 return name,strconv.Itoa(int(pid)),title,controls,nil
}
func nativeAXPress(ctx context.Context,app,pid,window,role,label string)(string,error){return nativeAXPressInternal(ctx,app,pid,window,role,label,false)}
func nativeAXLabPress(ctx context.Context,app,pid,window string)(string,error){return nativeAXPressInternal(ctx,app,pid,window,"AXButton","Home Flow Test Button",true)}
func nativeAXPressInternal(ctx context.Context,app,pid,window,role,label string,lab bool)(string,error){
 p,e:=directAPI();if e!=nil{return "",e}
 if p.trusted()==0{return "",axError(-25211)}
 id,e:=strconv.ParseInt(pid,10,32);if e!=nil{return "",e}
 // Confirmation occurs in the local browser; revalidate the original process and its focused window.
 a:=p.app(int32(id));if a==0{return "",errors.New("Приложение недоступно")};defer p.release(a)
 _=p.timeout(a,2.0)
 if p.appName(a,int32(id))!=app{return "",errors.New("Приложение изменилось")}
 win,e:=p.focusedWindow(ctx,a);if e!=nil{return "",e};defer p.release(win)
 if window==""||p.text(win,"AXTitle")!=window{return "",errors.New("Окно изменилось")}
 if lab{
 if nativeAppBundleID(int32(id))!="com.google.Chrome"||!strings.HasPrefix(window,"Home Flow Lab ")||role!="AXButton"||label!="Home Flow Test Button"{return "",errors.New("Неверное тестовое окно")}
 }else if protectedScreenApp(app)||protectedScreenApp(window)||protectedControl(label){return "",errors.New("Чувствительное действие выполняется вручную")}
 hits:=0;var chosen uintptr
 defer func(){if chosen!=0{p.release(chosen)}}()
 matches:=func(el uintptr)bool{if lab{return p.labLabel(el)};return p.label(el)==label}
 e=p.walk(ctx,win,func(el uintptr,r string)bool{if r==role&&matches(el){hits++;if hits==1{chosen=p.retain(el)}};return true})
 if e!=nil{return "",e};if hits!=1||chosen==0{return "",errors.New("Элемент исчез или неоднозначен")}
 if ctx.Err()!=nil{return "",ctx.Err()}
 current,e:=p.focusedWindow(ctx,a);if e!=nil{return "",e};defer p.release(current)
 if p.text(current,"AXTitle")!=window||!matches(chosen)||!p.enabled(chosen){return "",errors.New("Элемент или окно изменились")}
 if lab&&nativeFrontmostPID()!=int32(id){return "",errors.New("Тестовое окно больше не активно")}
 action:=p.cfString(0,"AXPress",0x08000100);if action==0{return "",errors.New("AXPress недоступен")};defer p.release(action)
 if code:=p.press(chosen,action);code!=0{return "",axError(code)}
 return "press_accepted",nil
}

