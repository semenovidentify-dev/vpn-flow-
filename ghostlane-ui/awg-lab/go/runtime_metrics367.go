package awglab

import (
 "math"
 "runtime/metrics"
)

// RuntimeMetrics367 is a manual/start-only diagnostic snapshot of the Go
// runtime. CPU classes are estimates, not measured OS per-thread CPU.
const RuntimeMetrics367Count = 6
func RuntimeMetrics367() ([RuntimeMetrics367Count]uint64,bool) {
 samples:=[RuntimeMetrics367Count]metrics.Sample{
  {Name:"/cpu/classes/user:cpu-seconds"},
  {Name:"/cpu/classes/gc/total:cpu-seconds"},
  {Name:"/cpu/classes/scavenge/total:cpu-seconds"},
  {Name:"/gc/heap/allocs:bytes"},
  {Name:"/sched/goroutines:goroutines"},
  {Name:"/memory/classes/heap/objects:bytes"},
 }
 var result [RuntimeMetrics367Count]uint64
 metrics.Read(samples[:])
 for i,s:=range samples{
  if i<3 {
   if s.Value.Kind()!=metrics.KindFloat64{return result,false}
   v:=s.Value.Float64()*1000
   if math.IsNaN(v)||math.IsInf(v,0)||v<0||v>=float64(1<<63){return result,false}
   result[i]=uint64(v)
  }else{
   if s.Value.Kind()!=metrics.KindUint64{return result,false}
   v:=s.Value.Uint64()
   if v>uint64(1<<63-1){return result,false}
   result[i]=v
  }
 }
 return result,true
}
