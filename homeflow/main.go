package main

import (
	"context"
	"crypto/rand"
	"crypto/subtle"
	"embed"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"time"
)

//go:embed index.html
var assets embed.FS

type commandRunner func(context.Context, string) error

func nativeCommand(ctx context.Context, action string) error {
	if runtime.GOOS != "darwin" {
		return fmt.Errorf("Требуется macOS")
	}
	var cmd *exec.Cmd
	switch action {
	case "off":
		cmd = exec.CommandContext(ctx, "/usr/bin/pmset", "displaysleepnow")
	case "on":
		cmd = exec.CommandContext(ctx, "/usr/bin/caffeinate", "-u", "-t", "2")
	default:
		return fmt.Errorf("Неизвестная команда")
	}
	if action == "on" { // The user-activity assertion starts immediately; do not wait two seconds for it to expire.
		cmd = exec.Command("/usr/bin/caffeinate", "-u", "-t", "2")
		if err := cmd.Start(); err != nil {
			return err
		}
		go cmd.Wait()
		return nil
	}
	return cmd.Run()
}
func handler(host, token, key string, run commandRunner, exit func()) http.Handler {
 return handlerWithAlarms(host,token,key,run,exit,nil)
}
func handlerWithAlarms(host, token, key string, run commandRunner, exit func(), schedulerCtx context.Context, restart ...func() error) http.Handler {
 return handlerWithCore(&homeCore{},host,token,key,run,exit,schedulerCtx,restart...)
}
func handlerWithCore(core *homeCore,host, token, key string, run commandRunner, exit func(), schedulerCtx context.Context, restart ...func() error) http.Handler {
	// Serialize display and browser actions without leaving cancelled requests
	// blocked behind an unrelated slow native operation.
	gate := make(chan struct{}, 1)
	acquire := func(ctx context.Context) bool {
		if ctx.Err() != nil {
			return false
		}
		select {
		case <-ctx.Done():
			return false
		case gate <- struct{}{}:
			if ctx.Err() != nil {
				<-gate
				return false
			}
			return true
		}
	}
	release := func() { <-gate }
 var restartMu sync.Mutex
 var tabs tabLifecycle
 // AppKit owns the lifetime of the process.
 restartAccepted:=false
	memory := defaultMemory()
	music := core.voiceMusic()
 downloads:=newDownloadsManager()
 workstation:=newWorkstation()
 screen:=&screenStore{}
 lab:=&diagnosticSession{}
 var labMu sync.Mutex
 stateDir:=filepath.Dir(memory.path)
 habits:=&habitsStore{path:filepath.Join(stateDir,"habits.json")}
 keyPath:=filepath.Join(stateDir,"gemini.key")
 var keyMu sync.RWMutex
 currentKey:=key
	smart := defaultSmart()
	scenarios := defaultScenarios(memory)
	runStep := func(ctx context.Context, st scenarioStep) object {
		if ctx.Err() != nil { return failure(ctx.Err()) }
		st=canonicalStep(st)
 a := st.Args
 switch st.Tool {
		case "display":
			if !acquire(ctx) { return failure(ctx.Err()) }
			defer release()
			if e := run(ctx, a["action"]); e != nil {
				return failure(e)
			}
			return ok(object{"status": "command_accepted"})
		case "music":
			return music.command(ctx, a["action"], a["value"])
		case "smart_home":
			return smart.command(ctx, a["action"], a["target"])
		case "open_app":
			return launchMac(ctx, a["app"], openMac)
		case "minimize_app":
   return minimizeMac(ctx, a["app"])
  case "close_app":
   return closeMac(ctx,a["app"])
		}
		return failure(fmt.Errorf("Недопустимый шаг"))
	}
	alarms := newAlarmStore(filepath.Join(filepath.Dir(memory.path),"alarms.json"))
 if schedulerCtx!=nil { go alarms.loop(schedulerCtx, func(ctx context.Context,a alarm) error {
   _ = run(ctx,"on")
   soundErr:=ringAlarm(ctx)
   if a.Scenario!="" {
    r:=scenarios.command(ctx,map[string]string{"action":"run","name":a.Scenario},runStep)
    if r["ok"]!=true {return fmt.Errorf("Сценарий будильника не выполнен")}
   }
   return soundErr
 }) }
 page, _ := assets.ReadFile("index.html")
 if schedulerCtx!=nil {page=loadVoiceUI(filepath.Join(stateDir,"Mac07","index.html"),page)}
	tokenJSON, _ := json.Marshal(token)
 pageTemplate:=strings.Replace(string(page), `"__LOCAL_TOKEN__"`, string(tokenJSON), 1)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "no-store")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Referrer-Policy", "no-referrer")
		w.Header().Set("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; worker-src 'self'; style-src 'unsafe-inline'; connect-src 'self' http://127.0.0.1:8767 https://generativelanguage.googleapis.com wss://generativelanguage.googleapis.com; media-src 'self' blob:; img-src data:; frame-ancestors 'none'; base-uri 'none'")
		if r.Host != host {
			http.Error(w, "Invalid host", 403)
			return
		}
		if r.URL.IsAbs() && (r.URL.Host!=host || r.URL.Scheme!="http") || r.URL.EscapedPath()!=r.URL.Path || strings.Contains(r.URL.Path,"..") || strings.Contains(r.URL.Path,"//"){http.Error(w,"Invalid path",400);return}
  if o:=r.Header.Get("Origin");r.Method=="GET" && r.URL.Path=="/" && (len(r.Header.Values("Origin"))>1 || o!="" && o!="http://"+host || r.Header.Get("Sec-Fetch-Site")=="cross-site"){http.Error(w,"Forbidden",403);return}
  if r.Method=="GET"&&r.URL.Path=="/diagnostic"{lab.page(w,r);return}
  if r.URL.Path=="/diagnostic_event"{lab.event(w,r,host);return}
  if schedulerCtx!=nil && r.Method=="GET" && r.URL.Path=="/worker.js" {
   body,err:=privateUIFile(filepath.Join(stateDir,"Mac07","worker.js"),8<<20)
   if err!=nil{http.NotFound(w,r);return}
   w.Header().Set("Content-Type","text/javascript")
   w.Header().Set("Cross-Origin-Resource-Policy","same-origin")
   w.Header().Set("Content-Security-Policy","default-src 'none'; script-src 'wasm-unsafe-eval' 'unsafe-eval'; connect-src 'self' data: blob:")
   w.Write(body);return
  }
  if r.Method == "GET" && r.URL.Path == "/" {
   if schedulerCtx!=nil && subtle.ConstantTimeCompare([]byte(r.Header.Get("X-Home-Flow")),[]byte(token))!=1 {http.Error(w,"Forbidden",403);return}
			w.Header().Set("Content-Type", "text/html; charset=utf-8")
			keyMu.RLock();keyJSON,_:=json.Marshal(currentKey);keyMu.RUnlock()
   html:=strings.Replace(pageTemplate, `"__LOCAL_KEY__"`,string(keyJSON),1)
   io.WriteString(w, html)
			return
		}
		if r.Method != "POST" || len(r.Header.Values("Origin"))!=1 || len(r.Header.Values("X-Home-Flow"))!=1 || r.Header.Get("Origin") != "http://"+host || subtle.ConstantTimeCompare([]byte(r.Header.Get("X-Home-Flow")), []byte(token)) != 1 {
			http.Error(w, "Forbidden", 403)
			return
		}
		w.Header().Set("Content-Type", "application/json")
  if schedulerCtx!=nil && r.URL.Path=="/window_ready" {
   // Local self-check. No URL, credentials or application data are persisted.
   f,err:=os.CreateTemp(filepath.Join(stateDir,"Mac07"),".ready-")
   if err!=nil{http.Error(w,"Not ready",503);return}
   defer os.Remove(f.Name())
   err=json.NewEncoder(f).Encode(map[string]any{"pid":os.Getpid(),"ui":moduleUIHash(page),"build":homeFlowBuildID})
   if f.Close()!=nil||err!=nil||os.Rename(f.Name(),filepath.Join(stateDir,"Mac07","ready.json"))!=nil{http.Error(w,"Not ready",503);return}
   w.WriteHeader(204);return
  }
  if schedulerCtx!=nil && r.URL.Path=="/data" {
   body,err:=privateUIFile(filepath.Join(stateDir,"Mac07","data.bin"),64<<20)
   if err!=nil{http.NotFound(w,r);return}
   w.Header().Set("Content-Type","application/octet-stream")
   w.Write(body);return
  }
  if r.URL.Path=="/tab_lifecycle"{
   var req struct{ID string `json:"id"`;Action string `json:"action"`}
   dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,256));dec.DisallowUnknownFields()
   if dec.Decode(&req)!=nil||!validTabID(req.ID)||(req.Action!="open"&&req.Action!="close"){http.Error(w,"Invalid tab event",400);return}
   if !tabs.update(req.ID,req.Action=="open",time.Now()){http.Error(w,"Session is closing",409);return}
   w.WriteHeader(http.StatusNoContent);return
  }
  if r.URL.Path=="/restart"{
   restartMu.Lock()
   defer restartMu.Unlock()
   if restartAccepted{json.NewEncoder(w).Encode(failure(fmt.Errorf("Перезапуск уже выполняется")));return}
   if len(restart)!=1||restart[0]==nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Перезапуск недоступен")));return}
   if e:=restart[0]();e!=nil{json.NewEncoder(w).Encode(failure(e));return}
   restartAccepted=true
   json.NewEncoder(w).Encode(ok(object{"status":"restart_scheduled"}))
   if f,ok:=w.(http.Flusher);ok{f.Flush()}
   go exit()
   return
  }
		if r.URL.Path == "/exit" {
			io.WriteString(w, `{"ok":true}`)
			go exit()
			return
		}
		if r.URL.Path=="/screen_preview"||r.URL.Path=="/screen_consume"||r.URL.Path=="/screen_proposal"||r.URL.Path=="/screen_press"||r.URL.Path=="/screen_discard"{
   id,err:=decodeScreenRequestID(http.MaxBytesReader(w,r.Body,1024))
   if err!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Неверный снимок или действие")));return}
   switch r.URL.Path{case "/screen_preview","/screen_consume":json.NewEncoder(w).Encode(screen.imagePreview(id,r.URL.Path=="/screen_consume"))
   case "/screen_proposal":json.NewEncoder(w).Encode(screen.proposalView(id))
   case "/screen_discard":json.NewEncoder(w).Encode(screen.discard(id))
   case "/screen_press":ctx,cancel:=context.WithTimeout(r.Context(),12*time.Second);defer cancel();json.NewEncoder(w).Encode(screen.press(ctx,id))}
   return
  }
  if r.URL.Path=="/file_report"||r.URL.Path=="/file_reveal"{
   var req struct{ID string `json:"id"`;Index *int `json:"index"`}
   dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields()
   if dec.Decode(&req)!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Неверный отчёт")));return}
   if r.URL.Path=="/file_report"{json.NewEncoder(w).Encode(workstation.files.report(req.ID));return}
   if req.Index==nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Не выбран файл")));return}
   ctx,cancel:=context.WithTimeout(r.Context(),5*time.Second);defer cancel()
   json.NewEncoder(w).Encode(workstation.files.reveal(ctx,req.ID,*req.Index));return
  }
  if r.URL.Path=="/command_preview"{ctx,cancel:=context.WithTimeout(r.Context(),5*time.Second);defer cancel();json.NewEncoder(w).Encode(workstation.previewCommand(ctx));return}
  if r.URL.Path=="/command_paste"{var req struct{ID string `json:"id"`};dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields();if dec.Decode(&req)!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Неверный план")));return};ctx,cancel:=context.WithTimeout(r.Context(),10*time.Second);defer cancel();json.NewEncoder(w).Encode(workstation.pasteCommand(ctx,req.ID));return}
  if r.URL.Path == "/gemini_save" {
    var req struct{Key string `json:"key"`}
    dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,2048));dec.DisallowUnknownFields()
    if dec.Decode(&req)!=nil||!validGeminiKey(strings.TrimSpace(req.Key)){json.NewEncoder(w).Encode(failure(fmt.Errorf("Некорректный ключ")));return}
    k:=strings.TrimSpace(req.Key)
    keyMu.Lock();defer keyMu.Unlock()
    if e:=atomicPrivateFile(keyPath,[]byte(k));e!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Не удалось сохранить ключ")));return}
    currentKey=k;json.NewEncoder(w).Encode(ok(object{"saved":true}));return
  }
  if r.URL.Path=="/habits_settings"{
    var req struct{Action string `json:"action"`}
    dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields()
    if dec.Decode(&req)!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Неверная настройка")));return}
    json.NewEncoder(w).Encode(habits.command(req.Action));return
  }
  if r.URL.Path == "/downloads_preview" {
    var req struct{Query string `json:"query"`;Period string `json:"period"`;Date string `json:"date"`}
    dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields()
    if dec.Decode(&req)!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Неверный проект или дата")));return}
    json.NewEncoder(w).Encode(downloads.previewPeriod(true,req.Query,req.Period,req.Date));return
  }
  if r.URL.Path=="/downloads_current"{var req struct{ID string `json:"id"`};dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields();if dec.Decode(&req)!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Неверный план")));return};json.NewEncoder(w).Encode(downloads.current(req.ID));return}
  if r.URL.Path == "/downloads_apply" {
    var req struct{ID string `json:"id"`}
    dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields()
    if dec.Decode(&req)!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Неверный план")));return}
    json.NewEncoder(w).Encode(downloads.apply(req.ID));return
  }
  if r.URL.Path=="/lab_tcc_report"{if !labMu.TryLock(){json.NewEncoder(w).Encode(failure(fmt.Errorf("Проверка уже выполняется")));return};defer labMu.Unlock();ctx,cancel:=context.WithTimeout(r.Context(),15*time.Second);defer cancel();json.NewEncoder(w).Encode(diagnosticTCC(ctx));return}
  if r.URL.Path=="/voice_import"{core.voiceImport(w,r);return}
  if r.URL.Path=="/audio_outputs"{json.NewEncoder(w).Encode(nativeAudioOutputs());return}
  if r.URL.Path=="/music_connections"{
   peer,_,e:=net.SplitHostPort(r.RemoteAddr)
   if e!=nil||net.ParseIP(peer)==nil||!net.ParseIP(peer).IsLoopback(){http.Error(w,"Forbidden",403);return}
   if core.connections==nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Модуль MusicFlow не готов")));return}
   var req struct{Action string `json:"action"`; IP string `json:"ip"`; Confirm bool `json:"confirm"`}
   dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields()
   if dec.Decode(&req)!=nil||dec.Decode(new(any))!=io.EOF||(req.Action=="enable" && !req.Confirm)||(req.Action!="enable"&&req.IP!=""){http.Error(w,"Invalid request",400);return}
   json.NewEncoder(w).Encode(core.connections.command(r.Context(),req.Action,req.IP));return
  }
  if r.URL.Path=="/module_capabilities"{json.NewEncoder(w).Encode(moduleCapabilities(workstationModules(workstation),page));return}
  if r.URL.Path=="/lab_identity"{json.NewEncoder(w).Encode(diagnosticIdentity());return}
  if r.URL.Path=="/lab_code_identity"{json.NewEncoder(w).Encode(nativeCodeIdentity());return}
  if r.URL.Path=="/lab_ax_probe"{if !labMu.TryLock(){json.NewEncoder(w).Encode(failure(fmt.Errorf("Проверка уже выполняется")));return};defer labMu.Unlock();json.NewEncoder(w).Encode(nativeFinderProbe());return}
  if r.URL.Path=="/lab_control"||r.URL.Path=="/lab_screen"{if !labMu.TryLock(){json.NewEncoder(w).Encode(failure(fmt.Errorf("Проверка уже выполняется")));return};defer labMu.Unlock();ctx,cancel:=context.WithTimeout(r.Context(),42*time.Second);defer cancel();if r.URL.Path=="/lab_control"{json.NewEncoder(w).Encode(lab.run(ctx,host))}else{json.NewEncoder(w).Encode(diagnosticScreen(ctx))};return}
  if r.URL.Path=="/permission_state"{ax,sc:=nativePermissionState();json.NewEncoder(w).Encode(ok(object{"ax":ax,"screen":sc}));return}
  if r.URL.Path=="/permissions_verify"{var req struct{Kind string `json:"kind"`};dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields();if dec.Decode(&req)!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Неверный шаг")));return};ctx,cancel:=context.WithTimeout(r.Context(),18*time.Second);defer cancel();json.NewEncoder(w).Encode(permissionVerify(ctx,req.Kind));return}
  if r.URL.Path=="/permissions_step"{var req struct{Kind string `json:"kind"`};dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields();if dec.Decode(&req)!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Неверный шаг")));return};ctx,cancel:=context.WithTimeout(r.Context(),25*time.Second);defer cancel();json.NewEncoder(w).Encode(permissionStep(ctx,req.Kind));return}
  if r.URL.Path == "/permissions_setup" {
    var req struct{Kind string `json:"kind"`};dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields();if dec.Decode(&req)!=nil{json.NewEncoder(w).Encode(failure(fmt.Errorf("Неверное разрешение")));return};ctx,cancel:=context.WithTimeout(r.Context(),30*time.Second);defer cancel();json.NewEncoder(w).Encode(setupPermissions(ctx,req.Kind));return
  }
  if r.URL.Path == "/permissions_check" {
    ctx,cancel:=context.WithTimeout(r.Context(),24*time.Second);defer cancel()
    json.NewEncoder(w).Encode(permissionStatus(ctx,true));return
  }
  if r.URL.Path == "/permissions_open" {
    json.NewEncoder(w).Encode(openPermissionSettings(r.Context()));return
  }
  if r.URL.Path == "/yandex_pair" {
			var req struct {
				Token string `json:"token"`
			}
			dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096))
			dec.DisallowUnknownFields()
			if dec.Decode(&req) != nil {
				w.WriteHeader(400)
				json.NewEncoder(w).Encode(failure(fmt.Errorf("Недопустимый запрос")))
				return
			}
			ctx, cancel := context.WithTimeout(r.Context(), 8*time.Second)
			defer cancel()
			json.NewEncoder(w).Encode(smart.pair(ctx, req.Token))
			return
		}
		if r.URL.Path == "/music_pair" {
			var req struct {
				Code string `json:"code"`
			}
			dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024))
			dec.DisallowUnknownFields()
			if dec.Decode(&req) != nil {
				w.WriteHeader(400)
				json.NewEncoder(w).Encode(failure(fmt.Errorf("Недопустимый запрос")))
				return
			}
			ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
			defer cancel()
			json.NewEncoder(w).Encode(music.pair(ctx, req.Code))
			return
		}
		if r.URL.Path == "/tool" {
			req, err := decodeVoiceToolRequest(http.MaxBytesReader(w, r.Body, 8192))
			if err != nil {
				w.WriteHeader(400)
				json.NewEncoder(w).Encode(failure(fmt.Errorf("Недопустимый запрос")))
				return
			}
			limit := 16 * time.Second
			if req.Name == "scenario" {
				limit = 45 * time.Second
			}
			ctx, cancel := context.WithTimeout(r.Context(), limit)
			defer cancel()
   writeResult:=func(result object){if schedulerCtx!=nil{habits.record(req.Name,req.Args,result,time.Now())};json.NewEncoder(w).Encode(result)}
			if req.Name == "music" {
    result:=music.command(ctx,req.Args["action"],req.Args["value"])
    if req.Args["action"]=="play_track"||req.Args["action"]=="play_artist" {
     if result["ok"]==false && result["search_fallback"]==true{
      result=musicBrowserSearch(ctx,req.Args["value"])
     }
    }
    writeResult(result)
			} else if req.Name == "smart_home" {
				json.NewEncoder(w).Encode(smart.command(ctx, req.Args["action"], req.Args["target"]))
			} else if req.Name == "scenario" {
				json.NewEncoder(w).Encode(scenarios.command(ctx, req.Args, runStep))
			} else if req.Name == "display" {
    if !validStep(scenarioStep{Tool:"display",Args:req.Args}) { json.NewEncoder(w).Encode(failure(fmt.Errorf("Нужна команда on или off"))) } else { writeResult(runStep(ctx,scenarioStep{Tool:"display",Args:req.Args})) }
   } else if req.Name == "browser" {
    if !acquire(ctx) { json.NewEncoder(w).Encode(failure(ctx.Err())); return }
    defer release()
    writeResult(browserCommand(ctx,req.Args))
   } else if req.Name=="downloads" {
    if req.Args["action"]=="preview"||req.Args["action"]=="group"{query:="";if req.Args["action"]=="group"{query=req.Args["query"];if strings.TrimSpace(query)==""{json.NewEncoder(w).Encode(failure(fmt.Errorf("Укажи название проекта")));return}};json.NewEncoder(w).Encode(downloads.previewPeriod(false,query,req.Args["period"],req.Args["date"]))}else if req.Args["action"]=="open"{json.NewEncoder(w).Encode(downloads.open(ctx))}else if req.Args["action"]=="report"{json.NewEncoder(w).Encode(downloads.lastReport())}else{json.NewEncoder(w).Encode(failure(fmt.Errorf("Доступны open, preview, group и report; перемещение подтверждается только в интерфейсе")))}
   } else if req.Name=="screen"{
    json.NewEncoder(w).Encode(screen.command(ctx,req.Args))
   } else if req.Name=="telegram"{
    json.NewEncoder(w).Encode(telegramCommand(ctx,req.Args))
   } else if req.Name=="workstation"{
    json.NewEncoder(w).Encode(workstation.command(ctx,req.Args))
   } else if req.Name=="personal_habits"{
    json.NewEncoder(w).Encode(habits.summary())
   } else if req.Name=="desktop_context"{
    json.NewEncoder(w).Encode(desktopContext(ctx))
   } else if req.Name=="permissions_status"{
    json.NewEncoder(w).Encode(permissionStatus(ctx,false))
   } else if req.Name == "close_app" {
    json.NewEncoder(w).Encode(closeMac(ctx,req.Args["app"]))
   } else if req.Name == "window_app" {
    switch req.Args["action"] {
    case "restore", "fullscreen", "unfullscreen", "center", "tile_left", "tile_right", "fill":
     json.NewEncoder(w).Encode(runNativeWindowAction(ctx, req.Args["app"], req.Args["action"]))
    default:
     json.NewEncoder(w).Encode(windowMac(ctx,req.Args["app"],req.Args["action"]))
    }
   } else if req.Name == "apple_note" {
    json.NewEncoder(w).Encode(createAppleNote(ctx,req.Args["title"],req.Args["text"]))
   } else if req.Name == "chatgpt_read" {
    json.NewEncoder(w).Encode(chatGPTRead(ctx))
   } else if req.Name == "alarm" {
    if (req.Args["action"]=="timer"||req.Args["action"]=="set")&&strings.TrimSpace(req.Args["scenario"])!=""{
     r:=scenarios.command(ctx,map[string]string{"action":"list"},runStep)
     all,okList:=r["scenarios"].([]scenario)
     found:=false
     if okList{for _,sc:=range all{if normalized(sc.Name)==normalized(req.Args["scenario"]){req.Args["scenario"]=sc.Name;found=true;break}}}
     if !found{json.NewEncoder(w).Encode(failure(fmt.Errorf("Сценарий будильника не найден")));return}
    }
    json.NewEncoder(w).Encode(alarms.command(req.Args,time.Now()))
   } else if req.Name == "minimize_app" {
				json.NewEncoder(w).Encode(minimizeMac(ctx, req.Args["app"]))
			} else if req.Name == "open_app" {
				writeResult(launchInstalledMacApp(ctx, req.Args["app"]))
			} else {
				json.NewEncoder(w).Encode(extraTool(ctx, memory, req.Name, req.Args))
			}
			return
		}
		if r.URL.Path != "/display" {
			http.NotFound(w, r)
			return
		}
		var req struct {
			Action string `json:"action"`
		}
		dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 256))
		dec.DisallowUnknownFields()
		if dec.Decode(&req) != nil || (req.Action != "on" && req.Action != "off") {
			http.Error(w, `{"ok":false,"error":"Недопустимая команда"}`, 400)
			return
		}
		ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
		defer cancel()
		if !acquire(ctx) {
			w.WriteHeader(http.StatusRequestTimeout)
			json.NewEncoder(w).Encode(failure(ctx.Err()))
			return
		}
		defer release()
		if err := run(ctx, req.Action); err != nil {
			w.WriteHeader(500)
			json.NewEncoder(w).Encode(map[string]any{"ok": false, "error": "macOS не приняла команду: " + err.Error()})
			return
		}
		json.NewEncoder(w).Encode(map[string]any{"ok": true, "action": req.Action, "status": "command_accepted"})
	})
}
func main() {
	if runtime.GOOS != "darwin" {
		log.Fatal("Home Flow требует macOS")
	}
	if handled,e:=runRestartSupervisor(os.Args);handled{if e!=nil{log.Fatal(e)};return}
	exe, err := os.Executable()
	if err != nil {
		log.Fatal(err)
	}
	stateDir:=filepath.Dir(defaultMemory().path)
 if os.MkdirAll(stateDir,0700)==nil{logPath:=filepath.Join(stateDir,"startup.log");if st,e:=os.Stat(logPath);e==nil&&st.Size()>256*1024{_ = os.Remove(logPath)};if f,e:=os.OpenFile(logPath,os.O_CREATE|os.O_APPEND|os.O_WRONLY,0600);e==nil{defer f.Close();log.SetOutput(f)}}
 key := loadGeminiKey(filepath.Join(stateDir,"gemini.key"),filepath.Join(filepath.Dir(exe),"../Resources/gemini.key"),os.Getenv("GEMINI_API_KEY"))
	bytes := make([]byte, 32)
	if _, err = rand.Read(bytes); err != nil {
		log.Fatal(err)
	}
	token := hex.EncodeToString(bytes)
	ln, err := net.Listen("tcp4", "127.0.0.1:8766")
	if err != nil {
		log.Fatal("Home Flow: локальный порт 8766 занят или недоступен: ",err)
	}
	host := ln.Addr().String()
 log.Printf("Home Flow: host protocol=%s pid=%d listener=%s",voiceHostProtocol,os.Getpid(),host)
	srv := &http.Server{ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second, WriteTimeout: 50 * time.Second, IdleTimeout: 60 * time.Second}
	schedulerCtx, stopScheduler := context.WithCancel(context.Background())
 defer stopScheduler()
 var shutdownOnce sync.Once
 shutdown:=func(){shutdownOnce.Do(func(){
  stopScheduler()
  ctx,cancel:=context.WithTimeout(context.Background(),3*time.Second)
  defer cancel()
  if e:=srv.Shutdown(ctx);e!=nil{_ = srv.Close()}
 })}
 core:=newHomeCore(stateDir)
 srv.Handler=core.loopback(host,handlerWithCore(core,host,token,key,nativeCommand,shutdown,schedulerCtx,scheduleAppRestart))
 closeMusicLAN:=core.startMusicLAN(stateDir)
 defer closeMusicLAN()
	// Keep the Mac awake, not the display. Automatically released when Home Flow exits.
	keep := exec.Command("/usr/bin/caffeinate", "-i", "-w", fmt.Sprint(os.Getpid()))
	if keep.Start() == nil {
		defer keep.Process.Kill()
		go keep.Wait()
	}
 prepareWindow(token)
 serveResult:=make(chan error,1)
 go func(){
  serveResult<-srv.Serve(ln)
  stopNativeApplication()
 }()
 // AppKit runs on the initial OS thread. LaunchServices reopen events
 // are handled by the actual signed app, not by a second local server.
 runNativeApplication(false,func(){},shutdown)
 shutdown()
 err=<-serveResult
 if err!=nil&&err!=http.ErrServerClosed{log.Print(err)}
}

