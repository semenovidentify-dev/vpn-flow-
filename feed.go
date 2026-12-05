package main
import("encoding/json";"net/http";"os";"strconv")
const feedLimit=100
const feedCachePages=4
const feedCacheMaxBytes=512<<10

type feedPageKey struct{filter string;offset int}
type feedPageCache struct{info os.FileInfo;pages map[feedPageKey][]byte;order []feedPageKey}
func sameFeedFile(a,b os.FileInfo)bool{return a!=nil&&b!=nil&&os.SameFile(a,b)&&a.Size()==b.Size()&&a.ModTime().Equal(b.ModTime())}
func(c *feedPageCache)reset(info os.FileInfo){c.info=info;c.pages=nil;c.order=nil}
func(c *feedPageCache)put(k feedPageKey,b []byte){
 if c.info==nil||len(b)>feedCacheMaxBytes{return}
 if c.pages==nil{c.pages=map[feedPageKey][]byte{}}
 if _,ok:=c.pages[k];ok{return}
 if len(c.order)>=feedCachePages{delete(c.pages,c.order[0]);c.order=c.order[1:]}
 c.pages[k]=b;c.order=append(c.order,k)
}
func writeFeed(w http.ResponseWriter,b []byte){w.Header().Set("Content-Type","application/json; charset=utf-8");w.WriteHeader(200);_,_=w.Write(b)}
func(a *App)handleFeed(w http.ResponseWriter,r *http.Request){
 q:=r.URL.Query();filter:=q.Get("filter");switch filter{case "","all","draft","review","filtered":default:output(w,400,map[string]string{"error":"Неизвестный фильтр"});return}
 offset:=0;if q.Get("offset")!=""{n,e:=strconv.Atoi(q.Get("offset"));if e!=nil||n<0{output(w,400,map[string]string{"error":"Некорректная страница"});return};offset=n}
 live:=q.Get("mode")=="live";idx:=0;if live{idx=1};path:=a.path(live);k:=feedPageKey{filter,offset}
 a.mu.Lock()
 c:=&a.feedCache[idx];before,e:=os.Stat(path)
 if e!=nil||!sameFeedFile(c.info,before){c.reset(nil);if e==nil{c.info=before}}
 if b,ok:=c.pages[k];ok{a.mu.Unlock();writeFeed(w,b);return}
 s,e:=load(path);if e!=nil{c.reset(nil);a.mu.Unlock();output(w,500,map[string]string{"error":"Ошибка чтения базы"});return}
 counts:=map[string]int{};rows:=make([]Lead,0,feedLimit);total:=0
 for i:=len(s.Rows)-1;i>=0;i--{l:=s.Rows[i];counts[l.State]++;match:=filter==""||(filter=="all"&&l.State!="filtered")||filter==l.State;if !match{continue};total++;if total<=offset||len(rows)>=feedLimit{continue};if l.Source=="local-demo"||l.Source=="shikari-demo"{l.URL="";l.Contact=""};rows=append(rows,l)}
 b,e:=json.Marshal(map[string]any{"rows":rows,"counts":counts,"total":total,"offset":offset,"limit":feedLimit,"has_more":offset<=total&&total-offset>len(rows)})
 if e!=nil{a.mu.Unlock();output(w,500,map[string]string{"error":"Ошибка подготовки ленты"});return}
 after,e:=os.Stat(path);if e==nil&&sameFeedFile(before,after){c.put(k,b)}else{c.reset(nil)}
 a.mu.Unlock();writeFeed(w,b)
}
