package org.olcbox.app.vpn.service

private fun stat(tid:Long,name:String,u:Long,s:Long,start:Long):String {
    val fields=MutableList(22){"0"}
    fields[0]="S";fields[11]=u.toString();fields[12]=s.toString();fields[19]=start.toString()
    return "$tid ($name) "+fields.joinToString(" ")
}
private fun reading(tid:Long,name:String,ticks:Long,start:Long=9000000L)=
    checkNotNull(parseThreadCpuStat367(stat(tid,name,ticks,0,start),tid))
private fun capture(at:Long,readings:List<ThreadCpuReading367>,ids:Set<Long> = readings.map { it.identity.tid }.toSet(),
    count:Int=ids.size,hz:Long=100)=ThreadCpuCapture367(count,ids,readings.associateBy { it.identity.tid },hz,at,at+3)
fun main(){
    val tricky=checkNotNull(parseThreadCpuStat367(stat(987654321,"spaces ) ( private label",21,17,456789),987654321))
    check(tricky.identity==ThreadCpuIdentity367(987654321,456789))
    check(tricky.bucket==ThreadCpuBucket367.Other && tricky.ticks==38L)
    check(parseThreadCpuStat367(stat(5,"ghostlane-rt",1,2,3),6)==null)
    check(parseThreadCpuStat367(stat(5,"ghostlane-rt",-1,2,3),5)==null)
    check(parseThreadCpuStat367(stat(5,"ghostlane-rt",Long.MAX_VALUE,2,3),5)==null)
    check(parseThreadCpuStat367("5 (bad) S 0",5)==null)
    check(reading(1,"ghostlane-rt",2).bucket==ThreadCpuBucket367.Rust)
    check(reading(1,"OlcboxTun2Socks",2).bucket==ThreadCpuBucket367.Hev)
    check(reading(1,"obhodus-dpi",2).bucket==ThreadCpuBucket367.Dpi)
    check(reading(1,"DefaultDispatcher-worker-2",2).bucket==ThreadCpuBucket367.Dispatcher)
    check(reading(1,"Go worker",2).bucket==ThreadCpuBucket367.Other)
    val old=capture(100,listOf(
        reading(1,"ghostlane-rt",10),reading(2,"OlcboxTun2Socks",100),
        reading(3,"obhodus-dpi",25),reading(4,"DefaultDispatch",20),
        reading(5,"secret old thread",10),reading(6,"retired",1),
        reading(7,"unknown",7),reading(8,"recycled",8),reading(9,"rollback",10),
        reading(10,"ghostlane-rt",4),tricky
    ),(1L..11L).toSet().minus(11L).plus(987654321L).plus(12L))
    val now=capture(1100,listOf(
        reading(1,"ghostlane-rt",15),reading(2,"OlcboxTun2Socks",103),
        reading(3,"obhodus-dpi",31),reading(4,"DefaultDispatch",22),
        reading(5,"secret old thread",20),reading(8,"reused new thread",100,9000001L),
        reading(9,"rollback",9),reading(10,"obhodus-dpi",20),
        reading(11,"new",88),reading(12,"unread before",99),
        reading(987654321,"spaces ) ( private label",48,456789)
    ),(1L..12L).toSet().minus(6L).plus(987654321L))
    val d=checkNotNull(threadCpuDelta367(old,now))
    check(d.ticks.contentEquals(longArrayOf(5,3,6,2,20)))
    check(d.matched==6 && d.retiredThreads==2 && d.newThreads==2)
    check(d.baselineUnobserved==1 && d.currentUnobserved==1)
    check(d.counterRollback==1 && d.bucketChanged==1)
    check(threadCpuTotals367(now).contentEquals(longArrayOf(15,103,51,22,364)))
    val line=threadCpuIntervalLine367(ThreadCpuRoute367.AwgRouted,old,now)
    check("baseline_route=awg_routed" in line && "interval_ms=1000" in line && "lower_bound=true" in line)
    check("987654321" !in line && "456789" !in line && "secret old thread" !in line && "private label" !in line)
    val truncated=now.copy(listedCount=300)
    val t=checkNotNull(threadCpuDelta367(old,truncated))
    check(t.retiredThreads==1 && t.baselineUnobserved==2)
    val b=checkNotNull(threadCpuDelta367(old.copy(listedCount=300),now))
    check(b.newThreads==1 && b.currentUnobserved==2)
    check(threadCpuDelta367(old,now.copy(tickHz=250))==null)
    check(threadCpuDelta367(old,now.copy(startedMs=101))==null)
    println("AWG_RC_367_THREAD_CPU_INTERVAL_FIXTURES_PASS")
}

