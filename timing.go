package main
import("time";"sort")
type ImportTiming struct {
 Source string `json:"source"`
 Count int `json:"count"`
 FetchMS float64 `json:"fetch_ms"`
 ProcessMS float64 `json:"process_ms"`
 SaveMS float64 `json:"save_ms"`
 TotalMS float64 `json:"total_ms"`
 Wrote bool `json:"wrote"`
 AgeSamples int `json:"age_samples"`
 AgeMedianSeconds *float64 `json:"age_median_seconds,omitempty"`
}
func elapsedMS(a,b time.Time)float64{return float64(b.Sub(a))/float64(time.Millisecond)}
func recordTime(s string)(time.Time,bool){for _,layout:=range []string{time.RFC3339Nano,time.RFC1123Z,time.RFC1123,time.RFC822Z,time.RFC822}{if t,e:=time.Parse(layout,s);e==nil{return t,true}};return time.Time{},false}
func importTiming(source string,rows []Record,start,fetched,processed,finished time.Time,wrote bool)*ImportTiming{
 m:=&ImportTiming{Source:source,Count:len(rows),FetchMS:elapsedMS(start,fetched),ProcessMS:elapsedMS(fetched,processed),SaveMS:elapsedMS(processed,finished),TotalMS:elapsedMS(start,finished),Wrote:wrote}
 if source!="shikari"&&source!="shikari-rss"{return m}
 ages:=[]float64{};for _,r:=range rows{if t,ok:=recordTime(r.Date);ok&&!t.After(fetched){ages=append(ages,fetched.Sub(t).Seconds())}}
 m.AgeSamples=len(ages);if len(ages)>0{sort.Float64s(ages);v:=ages[len(ages)/2];if len(ages)%2==0{v=(v+ages[len(ages)/2-1])/2};m.AgeMedianSeconds=&v};return m
}
