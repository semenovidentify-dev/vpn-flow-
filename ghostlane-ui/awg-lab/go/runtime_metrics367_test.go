package awglab
import "testing"
func TestRuntimeMetrics367SupportedAndMonotonic(t *testing.T){
 a,ok:=RuntimeMetrics367();if !ok||a[4]<1{t.Fatal("runtime metrics unavailable")}
 b,ok:=RuntimeMetrics367();if !ok{t.Fatal("second snapshot missing")}
 for i:=0;i<4;i++{if b[i]<a[i]{t.Fatal("cumulative metric rolled back",i)}}
}
