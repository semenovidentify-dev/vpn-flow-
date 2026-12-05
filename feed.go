package main
import("net/http";"strconv")
const feedLimit=100
func(a *App)handleFeed(w http.ResponseWriter,r *http.Request){
 q:=r.URL.Query();filter:=q.Get("filter");switch filter{case "","all","draft","review","filtered":default:output(w,400,map[string]string{"error":"Неизвестный фильтр"});return}
 offset:=0;if q.Get("offset")!=""{n,e:=strconv.Atoi(q.Get("offset"));if e!=nil||n<0{output(w,400,map[string]string{"error":"Некорректная страница"});return};offset=n}
 a.mu.Lock();defer a.mu.Unlock();s,e:=load(a.path(q.Get("mode")=="live"));if e!=nil{output(w,500,map[string]string{"error":"Ошибка чтения базы"});return}
 counts:=map[string]int{};rows:=make([]Lead,0,feedLimit);total:=0
 for i:=len(s.Rows)-1;i>=0;i--{l:=s.Rows[i];counts[l.State]++;match:=filter==""||(filter=="all"&&l.State!="filtered")||filter==l.State;if !match{continue};total++;if total<=offset||len(rows)>=feedLimit{continue};if l.Source=="local-demo"||l.Source=="shikari-demo"{l.URL="";l.Contact=""};rows=append(rows,l)}
 output(w,200,map[string]any{"rows":rows,"counts":counts,"total":total,"offset":offset,"limit":feedLimit,"has_more":offset<=total&&total-offset>len(rows)})
}
