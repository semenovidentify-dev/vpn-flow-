package main
import("context";"net/http";"io";"encoding/json";"strings";"fmt";"errors")
type fixtureMusicClient struct{path,base string;client *http.Client;key string}
func(m *fixtureMusicClient)Paired(s string)bool{return s==m.key}
func(m *fixtureMusicClient)Status(ctx context.Context,wait string)(musicStatus,error){
 var out musicStatus

 path:="status";if wait!=""{path+="?wait="+wait}
 e:=m.request(ctx,m.key,path,nil,&out);return out,e
}
func(m *fixtureMusicClient)Submit(ctx context.Context,body object)(string,error){
 var v struct{ID string};e:=m.request(ctx,m.key,"command",body,&v);return v.ID,e
}
func (m *fixtureMusicClient) request(ctx context.Context, key, path string, body object, out any) error {
	var rd io.Reader
	method := "GET"
	if body != nil {
		b, e := json.Marshal(body)
		if e != nil {
			return e
		}
		rd = strings.NewReader(string(b))
		method = "POST"
	}
	req, e := http.NewRequestWithContext(ctx, method, m.base+"/api/"+path, rd)
	if e != nil {
		return e
	}
	req.Header.Set("Authorization", "Bearer "+key)
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	res, e := m.client.Do(req)
	if e != nil {
		return errors.New("Music Flow недоступен. Проверь, что его Mac-приложение запущено")
	}
	defer res.Body.Close()
	if res.StatusCode == 401 || res.StatusCode == 403 {
		return errors.New("Music Flow отклонил код сопряжения")
	}
	if res.StatusCode != 200 {
		return fmt.Errorf("Music Flow вернул HTTP %d", res.StatusCode)
	}
	if e = json.NewDecoder(io.LimitReader(res.Body, 1<<20)).Decode(out); e != nil {
		return errors.New("Непонятный ответ Music Flow")
	}
	return nil
}
