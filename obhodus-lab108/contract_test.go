package awglab
import ("testing";"errors")
func TestDirectAcceptedBytes108(t *testing.T){
 for _,c:=range []struct{n,off int;fail bool}{{0,16,true},{71,16,true},{119,16,false},{151,0,false}}{
  r:=&stubWriteTun{n:c.n}
  if c.fail {r.err=errors.New("fixture")}
  d:=&countedDirectTun{Device:r}
  b:=[][]byte{make([]byte,87),make([]byte,64)}
  n,e:=d.Write(b,c.off)
  if e!=r.err||n!=c.n||r.seenOffset!=c.off||d.received.Load()!=uint64(c.n){t.Fatal("count mismatch")}
 }
}