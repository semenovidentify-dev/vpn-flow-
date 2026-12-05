package main
import (
 "crypto/rand"
 "crypto/sha256"
 _ "embed"
 "encoding/hex"
 "encoding/json"
 "errors"
 "fmt"
 "io"
 "log"
 "net"
 "net/http"
 "net/url"
 "os"
 "os/exec"
 "path/filepath"
 "regexp"
 "runtime"
 "sort"
 "strconv"
 "strings"
 "sync"
 "syscall"
 "time"
 "unicode"
)
//go:embed dashboard.html
var dashboard string
//go:embed rules.json
var ruleBytes []byte
//go:embed fixtures.json
var fixtures []byte
type Rules struct { Intent, Exclude, Review []string; Services map[string][]string; Template string }
var rules Rules
func init(){if err:=json.Unmarshal(ruleBytes,&rules);err!=nil{panic(err)}}
func norm(s string) string{return strings.Join(strings.FieldsFunc(strings.ReplaceAll(strings.ToLower(s),"ё","е"),func(r rune)bool{return !unicode.IsLetter(r)&&!unicode.IsDigit(r)})," ")}
func hits(s,term string)bool{t:=norm(strings.TrimSuffix(term,"*"));if t==""{return false};if strings.HasSuffix(term,"*"){return strings.Contains(" "+s," "+t)};return strings.Contains(" "+s+" "," "+t+" ")}
func hasAny(s string,terms []string)bool{for _,t:=range terms{if hits(s,t){return true}};return false}
func classify(m string)(string,string,string){s:=norm(m);if hasAny(s,rules.Exclude){return "","filtered","stop_word"};if !hasAny(s,rules.Intent){return "","filtered","no_request_signal"};cats:=[]string{};for k,v:=range rules.Services{if hasAny(s,v){cats=append(cats,k)}};sort.Strings(cats);if len(cats)==0{return "","filtered","no_service_match"};if hasAny(s,rules.Review){return strings.Join(cats,", "),"review","needs_price_review"};return strings.Join(cats,", "),"draft","matched"}
type Record struct {
 ID any `json:"id"`
 Message string `json:"message"`
 Link string `json:"message_link"`
 Date string `json:"date"`
 DateTime string `json:"datetime"`
 UserLink string `json:"user_link"`
 AuthorLink string `json:"author_link"`
 UserURL string `json:"user_url"`
 Resource string `json:"resource"`
 DemoResource string `json:"resourse_name"`
 ProviderCategory string `json:"category"`
 DemoCategory string `json:"category_name"`
}
type Lead struct {
 ID string `json:"id"`
 Source string `json:"source"`
 Category string `json:"category"`
 State string `json:"state"`
 Reason string `json:"reason"`
 Message string `json:"message"`
 Draft string `json:"draft"`
 URL string `json:"url"`
 Published string `json:"published"`
 Contact string `json:"contact"`
 Received string `json:"received"`
 Resource string `json:"resource,omitempty"`
 ProviderCategory string `json:"provider_category,omitempty"`
}
type Store struct { Rows []Lead `json:"rows"`; Seen map[string]bool `json:"seen"` }
type Stats struct {
 Accepted int `json:"accepted"`
 Review int `json:"review"`
 Filtered int `json:"filtered"`
 Duplicates int `json:"duplicates"`
 Invalid int `json:"invalid"`
 Warning string `json:"warning,omitempty"`
}
func safeURL(s string)string{u,e:=url.Parse(s);if e!=nil||u.Scheme!="https"||u.Hostname()==""||u.User!=nil{return ""};host:=strings.ToLower(strings.TrimSuffix(u.Hostname(),"."));if host=="invalid"||strings.HasSuffix(host,".invalid")||host=="localhost"||net.ParseIP(host)!=nil{return ""};return u.String()}
var username=regexp.MustCompile(`^[A-Za-z][A-Za-z0-9_]{4,31}$`)
func contact(r Record)string{for _,v:=range []string{r.UserLink,r.AuthorLink,r.UserURL}{u,e:=url.Parse(safeURL(v));if e!=nil{continue};if u.Hostname()!="t.me"&&u.Hostname()!="telegram.me"{continue};n:=strings.Trim(u.Path,"/");if username.MatchString(n)&&!strings.HasSuffix(strings.ToLower(n),"bot")&&n!="share"&&n!="joinchat"{return strings.ToLower(n)}};return ""}
func similar(a,b string)bool{x,y:=map[string]bool{},map[string]bool{};for _,s:=range strings.Fields(norm(a)){x[s]=true};for _,s:=range strings.Fields(norm(b)){y[s]=true};if len(x)<8||len(y)<8{return false};n:=0;for s:=range x{if y[s]{n++}};return float64(n)/float64(len(x)+len(y)-n)>=.90}
func key(s string)string{h:=sha256.Sum256([]byte(s));return hex.EncodeToString(h[:])}
func(s *Store)ingest(records []Record,source string)Stats{st:=Stats{};if s.Seen==nil{s.Seen=map[string]bool{}};finger,links:=map[string]bool{},map[string]bool{};byContact:=map[string][]string{};for _,l:=range s.Rows{finger[key(norm(l.Message))]=true;if l.URL!=""{links[l.URL]=true};if l.Contact!=""{byContact[l.Contact]=append(byContact[l.Contact],l.Message)}}
for _,r:=range records{var id string;switch v:=r.ID.(type){case string:id=v;case json.Number:id=v.String();case float64:id=strconv.FormatFloat(v,'f',-1,64)};if strings.TrimSpace(id)==""||norm(r.Message)==""||len(r.Message)>100000{st.Invalid++;continue};k:=source+":"+id;if s.Seen[k]{st.Duplicates++;continue};s.Seen[k]=true;f:=key(norm(r.Message));u,c:=safeURL(r.Link),contact(r);if source=="local-demo"||source=="shikari-demo"{u,c="",""};dup:=finger[f]||(u!=""&&links[u]);if !dup&&c!=""{for _,old:=range byContact[c]{if similar(r.Message,old){dup=true;break}}};if dup{st.Duplicates++;continue};cat,state,reason:=classify(r.Message);d:="";switch state{case "draft":st.Accepted++;d=rules.Template;case "review":st.Review++;d=rules.Template;default:st.Filtered++};date:=r.Date;if date==""{date=r.DateTime};resource,providerCat:=r.Resource,r.ProviderCategory;if resource==""{resource=r.DemoResource};if providerCat==""{providerCat=r.DemoCategory};s.Rows=append(s.Rows,Lead{ID:id,Source:source,Category:cat,State:state,Reason:reason,Message:r.Message,Draft:d,URL:u,Published:date,Contact:c,Received:time.Now().UTC().Format(time.RFC3339),Resource:resource,ProviderCategory:providerCat});finger[f]=true;if u!=""{links[u]=true};if c!=""{byContact[c]=append(byContact[c],r.Message)}};return st}
func load(path string)(Store,error){s:=Store{Rows:[]Lead{},Seen:map[string]bool{}};b,e:=os.ReadFile(path);if os.IsNotExist(e){return s,nil};if e!=nil{return s,e};e=json.Unmarshal(b,&s);return s,e}
func save(path string,s Store)error{b,e:=json.Marshal(s);if e!=nil{return e};f,e:=os.CreateTemp(filepath.Dir(path),".flow-");if e!=nil{return e};defer os.Remove(f.Name());if _,e=f.Write(b);e!=nil{f.Close();return e};if e=f.Sync();e!=nil{f.Close();return e};if e=f.Close();e!=nil{return e};return os.Rename(f.Name(),path)}
func decodeBoundedJSON(r io.Reader,max int64,v any)error{b,e:=io.ReadAll(io.LimitReader(r,max+1));if e!=nil{return e};if int64(len(b))>max{return errors.New("response exceeds size limit")};dec:=json.NewDecoder(strings.NewReader(string(b)));dec.UseNumber();if e=dec.Decode(v);e!=nil{return e};var extra any;if e=dec.Decode(&extra);e!=io.EOF{return errors.New("unexpected trailing data")};return nil}
var client=&http.Client{Timeout:20*time.Second,CheckRedirect:func(r *http.Request,via []*http.Request)error{return http.ErrUseLastResponse}}
func fetch(base,token string,cats []int,demo bool,limit int,from,to string,filters ...int)([]Record,error){p:=url.Values{"limit":{strconv.Itoa(limit)}};for _,c:=range cats{p.Add("category[]",strconv.Itoa(c))};ep:="sresults-export";if demo{ep="sr-demo"}else{p.Set("from",from);if to!=""{p.Set("to",to)};if len(filters)>0&&filters[0]>0{p.Set("filter",strconv.Itoa(filters[0]))}};req,e:=http.NewRequest("GET",base+"/api/"+ep+"?"+p.Encode(),nil);if e!=nil{return nil,e};req.Header.Set("Accept","application/json");req.Header.Set("User-Agent","SalesFlow/0.4");if !demo{req.Header.Set("Authorization","Bearer "+token)};r,e:=client.Do(req);if e!=nil{return nil,errors.New("Не удалось подключиться к Shikari: проверьте интернет")};defer r.Body.Close();if r.StatusCode!=200{return nil,shikariHTTPError(r)};var v struct{Status string `json:"status"`;Result []Record `json:"result"`};if e=decodeBoundedJSON(r.Body,16<<20,&v);e!=nil||v.Status!="ok"||v.Result==nil{return nil,errors.New("Неизвестный формат ответа Shikari")};return v.Result,nil}
func fetchLive(base,token string,limit,maxPages int,filters ...int)([]Record,string,error){from:=time.Now().UTC().Add(-24*time.Hour).Format(time.RFC3339);to:="";all:=[]Record{};for i:=0;i<maxPages;i++{rows,e:=fetch(base,token,nil,false,limit,from,to,filters...);if e!=nil{if len(all)>0{return all,"Частичная загрузка: "+e.Error(),nil};return nil,"",e};all=append(all,rows...);if len(rows)<limit{return all,"",nil};next:=rows[len(rows)-1].Date;cursor,err:=time.Parse(time.RFC3339Nano,next);if err!=nil{return all,"Пагинация остановлена: неверная дата; возможны пропуски.",nil};if to!=""{prev,err:=time.Parse(time.RFC3339Nano,to);if err!=nil||!cursor.Before(prev){return all,"Пагинация остановлена: нет прогресса по дате; возможны пропуски.",nil}};for _,row:=range rows{stamp,err:=time.Parse(time.RFC3339Nano,row.Date);if err!=nil||stamp.Before(cursor){return all,"Пагинация остановлена: нарушен порядок дат; возможны пропуски.",nil}};to=next};return all,"Достигнут предел страниц; возможны пропуски.",nil}

type FeedFilter struct { ID int `json:"id"`; Name string `json:"name"` }
func shikariHTTPError(r *http.Response) error {
 switch r.StatusCode {
 case 401: return errors.New("Shikari: HTTP 401 — проверьте API-токен")
 case 403: return errors.New("Shikari: HTTP 403 — проверьте подписку и опцию API")
 case 429: if v:=r.Header.Get("Retry-After");v!=""{if n,e:=strconv.Atoi(v);e==nil&&n>=0{return fmt.Errorf("Shikari: HTTP 429 — повторите не раньше чем через %d сек.",n)};if tm,e:=http.ParseTime(v);e==nil{return fmt.Errorf("Shikari: HTTP 429 — повторите после %s",tm.UTC().Format(time.RFC3339))}};return errors.New("Shikari: HTTP 429 — лимит запросов, повторите позже")
 default: return fmt.Errorf("Shikari: HTTP %d",r.StatusCode)
 }
}
func fetchFilters(base,token string)([]FeedFilter,error){
 req,e:=http.NewRequest("GET",base+"/api/feed-filters",nil);if e!=nil{return nil,e}
 req.Header.Set("Authorization","Bearer "+token);req.Header.Set("Accept","application/json")
 r,e:=client.Do(req);if e!=nil{return nil,errors.New("Не удалось подключиться к Shikari")};defer r.Body.Close()
 if r.StatusCode!=200{return nil,shikariHTTPError(r)}
 var v struct{Status string `json:"status"`; Result []FeedFilter `json:"result"`}
 if e=decodeBoundedJSON(r.Body,1<<20,&v);e!=nil||v.Status!="ok"||v.Result==nil{return nil,errors.New("Неизвестный формат списка фильтров")}
 valid:=[]FeedFilter{};seen:=map[int]bool{}
 for _,f:=range v.Result{if f.ID>0&&!seen[f.ID]&&strings.TrimSpace(f.Name)!=""{valid=append(valid,f);seen[f.ID]=true}}
 return valid,nil
}

var botTokenPattern=regexp.MustCompile(`^[0-9]{5,20}:[A-Za-z0-9_-]{20,100}package main
import (
 "crypto/rand"
 "crypto/sha256"
 _ "embed"
 "encoding/hex"
 "encoding/json"
 "errors"
 "fmt"
 "io"
 "log"
 "net"
 "net/http"
 "net/url"
 "os"
 "os/exec"
 "path/filepath"
 "regexp"
 "runtime"
 "sort"
 "strconv"
 "strings"
 "sync"
 "syscall"
 "time"
 "unicode"
)
//go:embed dashboard.html
var dashboard string
//go:embed rules.json
var ruleBytes []byte
//go:embed fixtures.json
var fixtures []byte
type Rules struct { Intent, Exclude, Review []string; Services map[string][]string; Template string }
var rules Rules
func init(){if err:=json.Unmarshal(ruleBytes,&rules);err!=nil{panic(err)}}
func norm(s string) string{return strings.Join(strings.FieldsFunc(strings.ReplaceAll(strings.ToLower(s),"ё","е"),func(r rune)bool{return !unicode.IsLetter(r)&&!unicode.IsDigit(r)})," ")}
func hits(s,term string)bool{t:=norm(strings.TrimSuffix(term,"*"));if t==""{return false};if strings.HasSuffix(term,"*"){return strings.Contains(" "+s," "+t)};return strings.Contains(" "+s+" "," "+t+" ")}
func hasAny(s string,terms []string)bool{for _,t:=range terms{if hits(s,t){return true}};return false}
func classify(m string)(string,string,string){s:=norm(m);if hasAny(s,rules.Exclude){return "","filtered","stop_word"};if !hasAny(s,rules.Intent){return "","filtered","no_request_signal"};cats:=[]string{};for k,v:=range rules.Services{if hasAny(s,v){cats=append(cats,k)}};sort.Strings(cats);if len(cats)==0{return "","filtered","no_service_match"};if hasAny(s,rules.Review){return strings.Join(cats,", "),"review","needs_price_review"};return strings.Join(cats,", "),"draft","matched"}
type Record struct {
 ID any `json:"id"`
 Message string `json:"message"`
 Link string `json:"message_link"`
 Date string `json:"date"`
 DateTime string `json:"datetime"`
 UserLink string `json:"user_link"`
 AuthorLink string `json:"author_link"`
 UserURL string `json:"user_url"`
 Resource string `json:"resource"`
 DemoResource string `json:"resourse_name"`
 ProviderCategory string `json:"category"`
 DemoCategory string `json:"category_name"`
}
type Lead struct {
 ID string `json:"id"`
 Source string `json:"source"`
 Category string `json:"category"`
 State string `json:"state"`
 Reason string `json:"reason"`
 Message string `json:"message"`
 Draft string `json:"draft"`
 URL string `json:"url"`
 Published string `json:"published"`
 Contact string `json:"contact"`
 Received string `json:"received"`
 Resource string `json:"resource,omitempty"`
 ProviderCategory string `json:"provider_category,omitempty"`
}
type Store struct { Rows []Lead `json:"rows"`; Seen map[string]bool `json:"seen"` }
type Stats struct {
 Accepted int `json:"accepted"`
 Review int `json:"review"`
 Filtered int `json:"filtered"`
 Duplicates int `json:"duplicates"`
 Invalid int `json:"invalid"`
 Warning string `json:"warning,omitempty"`
}
func safeURL(s string)string{u,e:=url.Parse(s);if e!=nil||u.Scheme!="https"||u.Hostname()==""||u.User!=nil{return ""};host:=strings.ToLower(strings.TrimSuffix(u.Hostname(),"."));if host=="invalid"||strings.HasSuffix(host,".invalid")||host=="localhost"||net.ParseIP(host)!=nil{return ""};return u.String()}
var username=regexp.MustCompile(`^[A-Za-z][A-Za-z0-9_]{4,31}$`)
func contact(r Record)string{for _,v:=range []string{r.UserLink,r.AuthorLink,r.UserURL}{u,e:=url.Parse(safeURL(v));if e!=nil{continue};if u.Hostname()!="t.me"&&u.Hostname()!="telegram.me"{continue};n:=strings.Trim(u.Path,"/");if username.MatchString(n)&&!strings.HasSuffix(strings.ToLower(n),"bot")&&n!="share"&&n!="joinchat"{return strings.ToLower(n)}};return ""}
func similar(a,b string)bool{x,y:=map[string]bool{},map[string]bool{};for _,s:=range strings.Fields(norm(a)){x[s]=true};for _,s:=range strings.Fields(norm(b)){y[s]=true};if len(x)<8||len(y)<8{return false};n:=0;for s:=range x{if y[s]{n++}};return float64(n)/float64(len(x)+len(y)-n)>=.90}
func key(s string)string{h:=sha256.Sum256([]byte(s));return hex.EncodeToString(h[:])}
func(s *Store)ingest(records []Record,source string)Stats{st:=Stats{};if s.Seen==nil{s.Seen=map[string]bool{}};finger,links:=map[string]bool{},map[string]bool{};byContact:=map[string][]string{};for _,l:=range s.Rows{finger[key(norm(l.Message))]=true;if l.URL!=""{links[l.URL]=true};if l.Contact!=""{byContact[l.Contact]=append(byContact[l.Contact],l.Message)}}
for _,r:=range records{var id string;switch v:=r.ID.(type){case string:id=v;case json.Number:id=v.String();case float64:id=strconv.FormatFloat(v,'f',-1,64)};if strings.TrimSpace(id)==""||norm(r.Message)==""||len(r.Message)>100000{st.Invalid++;continue};k:=source+":"+id;if s.Seen[k]{st.Duplicates++;continue};s.Seen[k]=true;f:=key(norm(r.Message));u,c:=safeURL(r.Link),contact(r);if source=="local-demo"||source=="shikari-demo"{u,c="",""};dup:=finger[f]||(u!=""&&links[u]);if !dup&&c!=""{for _,old:=range byContact[c]{if similar(r.Message,old){dup=true;break}}};if dup{st.Duplicates++;continue};cat,state,reason:=classify(r.Message);d:="";switch state{case "draft":st.Accepted++;d=rules.Template;case "review":st.Review++;d=rules.Template;default:st.Filtered++};date:=r.Date;if date==""{date=r.DateTime};resource,providerCat:=r.Resource,r.ProviderCategory;if resource==""{resource=r.DemoResource};if providerCat==""{providerCat=r.DemoCategory};s.Rows=append(s.Rows,Lead{ID:id,Source:source,Category:cat,State:state,Reason:reason,Message:r.Message,Draft:d,URL:u,Published:date,Contact:c,Received:time.Now().UTC().Format(time.RFC3339),Resource:resource,ProviderCategory:providerCat});finger[f]=true;if u!=""{links[u]=true};if c!=""{byContact[c]=append(byContact[c],r.Message)}};return st}
func load(path string)(Store,error){s:=Store{Rows:[]Lead{},Seen:map[string]bool{}};b,e:=os.ReadFile(path);if os.IsNotExist(e){return s,nil};if e!=nil{return s,e};e=json.Unmarshal(b,&s);return s,e}
func save(path string,s Store)error{b,e:=json.Marshal(s);if e!=nil{return e};f,e:=os.CreateTemp(filepath.Dir(path),".flow-");if e!=nil{return e};defer os.Remove(f.Name());if _,e=f.Write(b);e!=nil{f.Close();return e};if e=f.Sync();e!=nil{f.Close();return e};if e=f.Close();e!=nil{return e};return os.Rename(f.Name(),path)}
func decodeBoundedJSON(r io.Reader,max int64,v any)error{b,e:=io.ReadAll(io.LimitReader(r,max+1));if e!=nil{return e};if int64(len(b))>max{return errors.New("response exceeds size limit")};dec:=json.NewDecoder(strings.NewReader(string(b)));dec.UseNumber();if e=dec.Decode(v);e!=nil{return e};var extra any;if e=dec.Decode(&extra);e!=io.EOF{return errors.New("unexpected trailing data")};return nil}
var client=&http.Client{Timeout:20*time.Second,CheckRedirect:func(r *http.Request,via []*http.Request)error{return http.ErrUseLastResponse}}
func fetch(base,token string,cats []int,demo bool,limit int,from,to string,filters ...int)([]Record,error){p:=url.Values{"limit":{strconv.Itoa(limit)}};for _,c:=range cats{p.Add("category[]",strconv.Itoa(c))};ep:="sresults-export";if demo{ep="sr-demo"}else{p.Set("from",from);if to!=""{p.Set("to",to)};if len(filters)>0&&filters[0]>0{p.Set("filter",strconv.Itoa(filters[0]))}};req,e:=http.NewRequest("GET",base+"/api/"+ep+"?"+p.Encode(),nil);if e!=nil{return nil,e};req.Header.Set("Accept","application/json");req.Header.Set("User-Agent","SalesFlow/0.4");if !demo{req.Header.Set("Authorization","Bearer "+token)};r,e:=client.Do(req);if e!=nil{return nil,errors.New("Не удалось подключиться к Shikari: проверьте интернет")};defer r.Body.Close();if r.StatusCode!=200{return nil,shikariHTTPError(r)};var v struct{Status string `json:"status"`;Result []Record `json:"result"`};if e=decodeBoundedJSON(r.Body,16<<20,&v);e!=nil||v.Status!="ok"||v.Result==nil{return nil,errors.New("Неизвестный формат ответа Shikari")};return v.Result,nil}
func fetchLive(base,token string,limit,maxPages int,filters ...int)([]Record,string,error){from:=time.Now().UTC().Add(-24*time.Hour).Format(time.RFC3339);to:="";all:=[]Record{};for i:=0;i<maxPages;i++{rows,e:=fetch(base,token,nil,false,limit,from,to,filters...);if e!=nil{if len(all)>0{return all,"Частичная загрузка: "+e.Error(),nil};return nil,"",e};all=append(all,rows...);if len(rows)<limit{return all,"",nil};next:=rows[len(rows)-1].Date;cursor,err:=time.Parse(time.RFC3339Nano,next);if err!=nil{return all,"Пагинация остановлена: неверная дата; возможны пропуски.",nil};if to!=""{prev,err:=time.Parse(time.RFC3339Nano,to);if err!=nil||!cursor.Before(prev){return all,"Пагинация остановлена: нет прогресса по дате; возможны пропуски.",nil}};for _,row:=range rows{stamp,err:=time.Parse(time.RFC3339Nano,row.Date);if err!=nil||stamp.Before(cursor){return all,"Пагинация остановлена: нарушен порядок дат; возможны пропуски.",nil}};to=next};return all,"Достигнут предел страниц; возможны пропуски.",nil}

type FeedFilter struct { ID int `json:"id"`; Name string `json:"name"` }
func shikariHTTPError(r *http.Response) error {
 switch r.StatusCode {
 case 401: return errors.New("Shikari: HTTP 401 — проверьте API-токен")
 case 403: return errors.New("Shikari: HTTP 403 — проверьте подписку и опцию API")
 case 429: if v:=r.Header.Get("Retry-After");v!=""{if n,e:=strconv.Atoi(v);e==nil&&n>=0{return fmt.Errorf("Shikari: HTTP 429 — повторите не раньше чем через %d сек.",n)};if tm,e:=http.ParseTime(v);e==nil{return fmt.Errorf("Shikari: HTTP 429 — повторите после %s",tm.UTC().Format(time.RFC3339))}};return errors.New("Shikari: HTTP 429 — лимит запросов, повторите позже")
 default: return fmt.Errorf("Shikari: HTTP %d",r.StatusCode)
 }
}
func fetchFilters(base,token string)([]FeedFilter,error){
 req,e:=http.NewRequest("GET",base+"/api/feed-filters",nil);if e!=nil{return nil,e}
 req.Header.Set("Authorization","Bearer "+token);req.Header.Set("Accept","application/json")
 r,e:=client.Do(req);if e!=nil{return nil,errors.New("Не удалось подключиться к Shikari")};defer r.Body.Close()
 if r.StatusCode!=200{return nil,shikariHTTPError(r)}
 var v struct{Status string `json:"status"`; Result []FeedFilter `json:"result"`}
 if e=decodeBoundedJSON(r.Body,1<<20,&v);e!=nil||v.Status!="ok"||v.Result==nil{return nil,errors.New("Неизвестный формат списка фильтров")}
 valid:=[]FeedFilter{};seen:=map[int]bool{}
 for _,f:=range v.Result{if f.ID>0&&!seen[f.ID]&&strings.TrimSpace(f.Name)!=""{valid=append(valid,f);seen[f.ID]=true}}
 return valid,nil
}

)
func verifyTelegramBot(base,token string)(string,error){if !botTokenPattern.MatchString(token){return "",errors.New("Неверный формат токена бота")};req,e:=http.NewRequest("POST",base+"/bot"+token+"/getMe",nil);if e!=nil{return "",errors.New("Не удалось создать запрос Telegram")};r,e:=client.Do(req);if e!=nil{return "",errors.New("Не удалось подключиться к Telegram")};defer r.Body.Close();if r.StatusCode!=200{return "",fmt.Errorf("Telegram: HTTP %d — проверьте токен и доступ",r.StatusCode)};var v struct{OK bool `json:"ok"`;Result struct{IsBot bool `json:"is_bot"`;Username string `json:"username"`} `json:"result"`};if e=decodeBoundedJSON(r.Body,1<<20,&v);e!=nil||!v.OK||!v.Result.IsBot||!username.MatchString(v.Result.Username){return "",errors.New("Telegram не подтвердил бота")};return v.Result.Username,nil}
type App struct{dir,key,host string;mu sync.Mutex;remoteMu sync.Mutex;server *http.Server}
func(a *App)path(live bool)string{if live{return filepath.Join(a.dir,"live-v3.json")};return filepath.Join(a.dir,"demo-v3.json")}
func output(w http.ResponseWriter,status int,v any){w.Header().Set("Content-Type","application/json; charset=utf-8");w.WriteHeader(status);json.NewEncoder(w).Encode(v)}
func(a *App)ServeHTTP(w http.ResponseWriter,r *http.Request){w.Header().Set("Cache-Control","no-store");w.Header().Set("X-Content-Type-Options","nosniff");w.Header().Set("Referrer-Policy","no-referrer");w.Header().Set("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'");if r.Host!=a.host{output(w,403,map[string]string{"error":"Host"});return};if r.Method=="GET"&&r.URL.Path=="/"{w.Header().Set("Content-Type","text/html; charset=utf-8");io.WriteString(w,strings.ReplaceAll(dashboard,"__KEY__",a.key));return};if r.Header.Get("X-Flow-Key")!=a.key{output(w,403,map[string]string{"error":"Forbidden"});return}
if r.Method=="GET"&&r.URL.Path=="/api/leads"{a.mu.Lock();defer a.mu.Unlock();s,e:=load(a.path(r.URL.Query().Get("mode")=="live"));if e!=nil{output(w,500,map[string]string{"error":"Ошибка чтения базы"});return};counts:=map[string]int{};rows:=[]Lead{};for i:=len(s.Rows)-1;i>=0;i--{l:=s.Rows[i];if l.Source=="local-demo"||l.Source=="shikari-demo"{l.URL="";l.Contact=""};counts[l.State]++;if len(rows)<100{rows=append(rows,l)}};output(w,200,map[string]any{"rows":rows,"counts":counts});return};if r.Method!="POST"{output(w,404,map[string]string{"error":"Not found"});return};var args struct{Token string `json:"token"`;Categories []int `json:"categories"`; Filter int `json:"filter"`};if e:=json.NewDecoder(http.MaxBytesReader(w,r.Body,16000)).Decode(&args);e!=nil{output(w,400,map[string]string{"error":"Некорректный запрос"});return};if r.URL.Path=="/api/shikari"||r.URL.Path=="/api/shikari-demo"||r.URL.Path=="/api/shikari-filters"{if !a.remoteMu.TryLock(){output(w,409,map[string]string{"error":"Запрос Shikari уже выполняется"});return};defer a.remoteMu.Unlock()};var records []Record;var e error;source,warning:="","";switch r.URL.Path{case "/api/telegram-check":name,err:=verifyTelegramBot("https://api.telegram.org",strings.TrimSpace(args.Token));if err!=nil{output(w,400,map[string]string{"error":err.Error()});return};output(w,200,map[string]string{"username":name});return;case "/api/stop":output(w,200,map[string]bool{"ok":true});if a.server!=nil{go a.server.Close()};return;case "/api/demo":e=json.Unmarshal(fixtures,&records);source="local-demo";case "/api/shikari-demo":if len(args.Categories)<1||len(args.Categories)>10{e=errors.New("Введите ID категорий (1–10)")}else{for _,c:=range args.Categories{if c<=0{e=errors.New("ID должен быть положительным")}}};if e==nil{records,e=fetch("https://shikari.do","",args.Categories,true,20,"","")};source="shikari-demo";case "/api/shikari-filters":if strings.TrimSpace(args.Token)==""{output(w,400,map[string]string{"error":"Введите API-токен"});return};fs,err:=fetchFilters("https://shikari.do",strings.TrimSpace(args.Token));if err!=nil{output(w,400,map[string]string{"error":err.Error()});return};output(w,200,map[string]any{"filters":fs});return;case "/api/shikari":if strings.TrimSpace(args.Token)==""{e=errors.New("Введите API-токен")}else{records,warning,e=fetchLive("https://shikari.do",strings.TrimSpace(args.Token),1000,5,args.Filter)};source="shikari";default:output(w,404,map[string]string{"error":"Not found"});return};if e!=nil{output(w,400,map[string]string{"error":e.Error()});return};a.mu.Lock();defer a.mu.Unlock();path:=a.path(source=="shikari");s,e:=load(path);if e!=nil{output(w,500,map[string]string{"error":"Ошибка чтения базы"});return};st:=s.ingest(records,source);st.Warning=warning;if e=save(path,s);e!=nil{output(w,500,map[string]string{"error":"Ошибка записи базы"});return};output(w,200,st)}
func browser(u string){if runtime.GOOS=="darwin"{exec.Command("/usr/bin/open",u).Run()}else{exec.Command("xdg-open",u).Run()}}
func main(){home,e:=os.UserHomeDir();if e!=nil{log.Fatal(e)};dir:=os.Getenv("SALES_FLOW_DATA");noBrowser:=false;for _,arg:=range os.Args[1:]{if arg=="--no-browser"{noBrowser=true};if strings.HasPrefix(arg,"--data-dir="){dir=strings.TrimPrefix(arg,"--data-dir=")}};if dir==""{dir=filepath.Join(home,"Library","Application Support","Sales Flow")};if e=os.MkdirAll(dir,0700);e!=nil{log.Fatal(e)};lock,e:=os.OpenFile(filepath.Join(dir,"v3.lock"),os.O_CREATE|os.O_RDWR,0600);if e!=nil{log.Fatal(e)};defer lock.Close();if syscall.Flock(int(lock.Fd()),syscall.LOCK_EX|syscall.LOCK_NB)!=nil{b,_:=os.ReadFile(filepath.Join(dir,"v3-url"));u,e:=url.Parse(string(b));if !noBrowser&&e==nil&&u.Scheme=="http"&&u.Hostname()=="127.0.0.1"{browser(u.String())};return};defer syscall.Flock(int(lock.Fd()),syscall.LOCK_UN);ln,e:=net.Listen("tcp","127.0.0.1:0");if e!=nil{log.Fatal(e)};secret:=make([]byte,32);if _,e=rand.Read(secret);e!=nil{log.Fatal(e)};a:=&App{dir:dir,key:hex.EncodeToString(secret),host:ln.Addr().String()};a.server=&http.Server{Handler:a,ReadHeaderTimeout:5*time.Second,ReadTimeout:20*time.Second,WriteTimeout:130*time.Second,IdleTimeout:60*time.Second};u:="http://"+a.host+"/";if e=os.WriteFile(filepath.Join(dir,"v3-url"),[]byte(u),0600);e!=nil{log.Fatal(e)};defer os.Remove(filepath.Join(dir,"v3-url"));fmt.Println(u);if !noBrowser{go browser(u)};if e=a.server.Serve(ln);e!=nil&&e!=http.ErrServerClosed{log.Fatal(e)}}
