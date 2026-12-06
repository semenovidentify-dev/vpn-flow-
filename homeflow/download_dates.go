package main
import (
 "errors"
 "time"
)
func downloadDateRange(now time.Time,period,date string)(time.Time,time.Time,error){
 loc:=now.Location()
 today:=time.Date(now.Year(),now.Month(),now.Day(),0,0,0,0,loc)
 switch period{
 case "","all":if date!=""{return time.Time{},time.Time{},errors.New("Укажи период для даты")};return time.Time{},time.Time{},nil
 case "today":return today,today.AddDate(0,0,1),nil
 case "yesterday":return today.AddDate(0,0,-1),today,nil
 case "last7":return today.AddDate(0,0,-6),today.AddDate(0,0,1),nil
 case "date":
  d,e:=time.ParseInLocation("2006-01-02",date,loc)
  if e!=nil{return time.Time{},time.Time{},errors.New("Укажи дату YYYY-MM-DD")}
  return d,d.AddDate(0,0,1),nil
 default:return time.Time{},time.Time{},errors.New("Неизвестный период сортировки")
 }
}
