package main
import("testing")
func TestDistinctContactsSameText(t *testing.T){
 s:=Store{};msg:="Нужен дизайнер сайта на Tilda"
 a:=Record{ID:"one",Message:msg,Link:"https://t.me/example_a/1",UserLink:"https://t.me/Example_Author"}
 b:=Record{ID:"two",Message:msg,Link:"https://t.me/example_b/2",UserLink:"https://t.me/Other_Author"}
 if v:=s.ingest([]Record{a,b},"shikari");v.Accepted!=2||v.Duplicates!=0{t.Fatal(v)}
 a.ID="three";if v:=s.ingest([]Record{a},"other");v.Duplicates!=1{t.Fatal("same author",v)}
 b.ID="four";b.Link=a.Link;if v:=s.ingest([]Record{b},"other");v.Duplicates!=1{t.Fatal("same original link",v)}
 a.ID="five";a.Link="";a.UserLink="";if v:=s.ingest([]Record{a},"other");v.Duplicates!=1{t.Fatal("unknown author conservative",v)}
}
func TestAmbiguousContactRejected(t *testing.T){for _,u:=range []string{"https://t.me/SHARE","https://t.me/JOINCHAT","https://t.me/example_user?start=abc","https://t.me/example_user#x","https://t.me:444/example_user"}{if c:=contact(Record{UserLink:u});c!=""{t.Fatal(u,c)}}}
