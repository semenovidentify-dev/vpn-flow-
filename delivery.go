package main
import("encoding/json";"errors";"os";"path/filepath";"strconv";"time")
type DeliveryReceipt struct{State string `json:"state"`; ID int64 `json:"message_id,omitempty"`; Updated string `json:"updated"`}
func deliverOnce(dir,chat,source,id string,send func()(int64,error))(int64,bool,error){
 chatID,e:=strconv.ParseInt(chat,10,64);if e!=nil||chatID>=0||source==""||id==""{return 0,false,errors.New("Некорректные данные уведомления")}
 return deliverOnceTo(dir,"notifications-v1",strconv.FormatInt(chatID,10),source,id,send)
}
func deliverOnceTo(dir,folderName,destination,source,id string,send func()(int64,error))(int64,bool,error){
 if destination==""||source==""||id==""{return 0,false,errors.New("Некорректные данные доставки")}
 folder:=filepath.Join(dir,folderName);if e:=os.MkdirAll(folder,0700);e!=nil{return 0,false,errors.New("Не удалось создать журнал доставки")}
 parts,_:=json.Marshal([]string{destination,source,id});p:=filepath.Join(folder,key(string(parts))+".json")
 existing:=func()(int64,bool,error){f,e:=os.Open(p);if e!=nil{return 0,false,errors.New("Не удалось прочитать журнал доставки")};defer f.Close();var r DeliveryReceipt;if e=decodeBoundedJSON(f,8192,&r);e!=nil{return 0,false,errors.New("Запись доставки повреждена; проверьте группу, повтор заблокирован")};if r.State=="sent"&&r.ID>0{return r.ID,true,nil};return 0,false,errors.New("Результат предыдущей отправки неизвестен или отправка выполняется. Проверьте группу; повтор заблокирован")}
 pending:=DeliveryReceipt{State:"pending",Updated:time.Now().UTC().Format(time.RFC3339Nano)}
 f,e:=os.OpenFile(p,os.O_WRONLY|os.O_CREATE|os.O_EXCL,0600);if os.IsExist(e){return existing()};if e!=nil{return 0,false,errors.New("Не удалось записать журнал доставки")}
 e=json.NewEncoder(f).Encode(pending);if e==nil{e=f.Sync()};closeErr:=f.Close();if e!=nil||closeErr!=nil{return 0,false,errors.New("Не удалось подтвердить запись журнала; отправка не выполнена")}
 // Persist the reservation directory entry before any network side effect.
 df,e:=os.Open(folder);if e!=nil{return 0,false,errors.New("Журнал не подтверждён; отправка отменена")};e=df.Sync();df.Close();if e!=nil{return 0,false,errors.New("Журнал не подтверждён; отправка отменена")}
 mid,e:=send();if e!=nil||mid<=0{return 0,false,errors.New("Доставка не подтверждена. Проверьте группу; повтор этой заявки заблокирован")}
 r:=DeliveryReceipt{State:"sent",ID:mid,Updated:time.Now().UTC().Format(time.RFC3339Nano)}
 tmp,e:=os.CreateTemp(folder,".receipt-");if e!=nil{return 0,false,errors.New("Telegram принял сообщение, но журнал не обновлён; повтор заблокирован")};defer os.Remove(tmp.Name());e=json.NewEncoder(tmp).Encode(r);if e==nil{e=tmp.Sync()};closeErr=tmp.Close();if e!=nil||closeErr!=nil{return 0,false,errors.New("Telegram принял сообщение, но журнал не обновлён; повтор заблокирован")};if e=os.Rename(tmp.Name(),p);e!=nil{return 0,false,errors.New("Telegram принял сообщение, но журнал не обновлён; повтор заблокирован")};return mid,false,nil
}
