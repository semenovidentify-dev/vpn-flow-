package main

import (
 "bytes"
 "context"
 "encoding/json"
 "errors"
 "io"
 "net/http"
 "time"
)

// No authentication or paid plan: use the documented shared keyless allowance.
var tavilyClient = &http.Client{Timeout: 5*time.Second, CheckRedirect: func(*http.Request, []*http.Request) error {return errors.New("redirect blocked")}}
func parseTavily(b []byte) []result {
 var v struct { Results []struct { Title string `json:"title"`; URL string `json:"url"`; Content string `json:"content"`; Published string `json:"published_date"` } `json:"results"` }
 if json.Unmarshal(b,&v)!=nil {return nil}
 out:=[]result{}
 for _,x:=range v.Results {u:=safeURL(x.URL); if u==""||x.Title=="" {continue}; out=append(out,result{Title:short(x.Title,250),URL:u,Snippet:short(x.Content,900),Date:short(x.Published,80)});if len(out)>=5{break}}
 return out
}
func tavilySearch(ctx context.Context,q,mode string) []result {
 topic:="general";if mode=="news"{topic="news"}
 body,_:=json.Marshal(object{"query":q,"topic":topic,"search_depth":"basic","max_results":5,"include_answer":false,"include_raw_content":false,"auto_parameters":false})
 req,e:=http.NewRequestWithContext(ctx,"POST","https://api.tavily.com/search",bytes.NewReader(body));if e!=nil{return nil}
 req.Header.Set("Content-Type","application/json");req.Header.Set("Accept","application/json");req.Header.Set("X-Tavily-Access-Mode","keyless");req.Header.Set("X-Client-Source","homeflow-keyless")
 res,e:=tavilyClient.Do(req);if e!=nil{return nil};defer res.Body.Close();if res.StatusCode!=200{return nil}
 b,e:=io.ReadAll(io.LimitReader(res.Body,512<<10));if e!=nil{return nil};return parseTavily(b)
}
