//go:build darwin

package main
import (
 "context"
 "errors"
 "fmt"
 "strconv"
 "strings"
 "sync"
 "os/exec"
 "path/filepath"
 "github.com/ebitengine/purego"
)
type axDirectAPI struct{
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
 b,e:=exec.Command("/bin/ps","-p",strconv.Itoa(int(pid)),"-o","comm=").Output();if e==nil{if s:=screenClean(filepath.Base(strings.TrimSpace(string(b))));s!=""&&s!="."{return s}}
 return ""
}
func(p axDirectAPI) label(el uintptr)string{
 first:=""
 for _,k:=range []string{"AXTitle","AXDescription","AXHelp","AXIdentifier"}{if s:=p.text(el,k);s!=""{if isReadAloudLabel(s){return s};if first==""{first=s}}}
 return first
}
func(p axDirectAPI) enabled(el uintptr)bool{
 v,_:=p.attr(el,"AXEnabled");if v==0{return false};defer p.release(v)
 return p.typeID(v)==p.boolID()&&p.boolValue(v)
}
func(p axDirectAPI) visibleApp()(uintptr,int32,error){
 sys:=p.system();if sys==0{return 0,0,errors.New("Системный AX-объект недоступен")};defer p.release(sys)
 app,code:=p.attr(sys,"AXFocusedApplication");if code!=0{return 0,0,axError(code)}
 if app==0{return 0,0,errors.New("Активное приложение не найдено")}
 var id int32
 if code=p.pid(app,&id);code!=0||id<=0{p.release(app);return 0,0,errors.New("PID активного приложения недоступен")}
 _=p.timeout(app,0.6)
 return app,id,nil
}
func(p axDirectAPI) focusedWindow(app uintptr)(uintptr,error){
 win,code:=p.attr(app,"AXFocusedWindow");if win!=0{return win,nil}
 if code==-25211{return 0,axError(code)}
 return 0,errors.New("Активное приложение найдено, но не предоставляет AXFocusedWindow")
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
 if !recur(root,0){if ctx.Err()!=nil{return ctx.Err()};return errors.New("Дерево AX слишком большое или достигнут лимит обхода")}
 return nil
}
func nativeAXInspect(ctx context.Context)(string,string,string,[]screenControl,error){return nativeAXInspectFiltered(ctx,false)}
func nativeAXInspectRead(ctx context.Context)(string,string,string,[]screenControl,error){return nativeAXInspectFiltered(ctx,true)}
func nativeAXInspectFiltered(ctx context.Context,readOnly bool)(string,string,string,[]screenControl,error){
 p,e:=directAPI();if e!=nil{return "","","",nil,e}
 if p.trusted()==0{return "","","",nil,axError(-25211)}
 app,pid,e:=p.visibleApp();if e!=nil{return "","","",nil,e};defer p.release(app)
 win,e:=p.focusedWindow(app);if e!=nil{return "","","",nil,e};defer p.release(win)
 name:=p.appName(app,pid);if name==""{return "","","",nil,errors.New("Имя активного приложения не подтверждено")}
 title:=p.text(win,"AXTitle")
 if role,code:=p.attr(win,"AXRole");role!=0{p.release(role)}else if code!=0{return "","","",nil,axError(code)}
 controls:=[]screenControl{}
 e=p.walk(ctx,win,func(el uintptr,role string)bool{
  if len(controls)>=50{return true}
  if s:=p.label(el);s!=""&&(!readOnly||isReadAloudLabel(s)){controls=append(controls,screenControl{Index:len(controls)+1,Role:role,Label:s})}
  return true
 })
 if e!=nil&&len(controls)==0{return "","","",nil,e}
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
 _=p.timeout(a,0.6)
 if p.appName(a,int32(id))!=app{return "",errors.New("Приложение изменилось")}
 win,e:=p.focusedWindow(a);if e!=nil{return "",e};defer p.release(win)
 if window==""||p.text(win,"AXTitle")!=window{return "",errors.New("Окно изменилось")}
 if lab{
 if !strings.EqualFold(app,"Google Chrome")||!strings.HasPrefix(window,"Home Flow Lab ")||role!="AXButton"||label!="Home Flow Test Button"{return "",errors.New("Неверное тестовое окно")}
 }else if protectedScreenApp(app)||protectedScreenApp(window)||protectedControl(label){return "",errors.New("Чувствительное действие выполняется вручную")}
 hits:=0;var chosen uintptr
 defer func(){if chosen!=0{p.release(chosen)}}()
 e=p.walk(ctx,win,func(el uintptr,r string)bool{if r==role&&p.label(el)==label{hits++;if hits==1{chosen=p.retain(el)}};return true})
 if e!=nil{return "",e};if hits!=1||chosen==0{return "",errors.New("Элемент исчез или неоднозначен")}
 if ctx.Err()!=nil{return "",ctx.Err()}
 current,e:=p.focusedWindow(a);if e!=nil{return "",e};defer p.release(current)
 if p.text(current,"AXTitle")!=window||p.label(chosen)!=label||!p.enabled(chosen){return "",errors.New("Элемент или окно изменились")}
 action:=p.cfString(0,"AXPress",0x08000100);if action==0{return "",errors.New("AXPress недоступен")};defer p.release(action)
 if code:=p.press(chosen,action);code!=0{return "",axError(code)}
 return "press_accepted",nil
}
