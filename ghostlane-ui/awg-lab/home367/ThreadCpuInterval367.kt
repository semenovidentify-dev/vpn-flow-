package org.olcbox.app.vpn.service

/** Pure parsing and accounting for two bounded /proc/self/task reads. */
internal enum class ThreadCpuBucket367 { Rust, Hev, Dpi, Dispatcher, Other }
internal enum class ThreadCpuRoute367(val label: String) {
    AwgRouted("awg_routed"), AwgNativeDirect("awg_native_direct"),
    AwgWithLocalYoutube("awg_with_local_youtube"), YoutubeLocalOnly("youtube_local_only"),
    YoutubeLocalAndRtc("youtube_local_and_rtc"), YoutubeLocal("youtube_local"),
    YoutubeRtc("youtube_rtc"), YoutubeWaiting("youtube_waiting"), Standard("standard")
}
internal data class ThreadCpuIdentity367(val tid: Long, val startTicks: Long)
internal data class ThreadCpuReading367(
    val identity: ThreadCpuIdentity367, val bucket: ThreadCpuBucket367, val ticks: Long
)
internal data class ThreadCpuCapture367(
    val listedCount: Int, val attemptedIds: Set<Long>, val readings: Map<Long, ThreadCpuReading367>,
    val tickHz: Long, val startedMs: Long, val finishedMs: Long
) {
    val completeListing: Boolean get() = listedCount == attemptedIds.size
}
internal data class ThreadCpuDelta367(
    val ticks: LongArray, val matched: Int, val newThreads: Int, val retiredThreads: Int,
    val baselineUnobserved: Int, val currentUnobserved: Int, val counterRollback: Int, val bucketChanged: Int
)
private fun addThreadTicks367(a: Long,b: Long): Long {
    require(a>=0 && b>=0 && b<=Long.MAX_VALUE-a)
    return a+b
}
internal fun parseThreadCpuStat367(raw: String, expectedTid: Long): ThreadCpuReading367? = runCatching {
    require(raw.length<=4096 && expectedTid>0)
    val left=raw.indexOf('('); val right=raw.lastIndexOf(')')
    require(left>1 && right>left && right+2<raw.length && raw[right+1]==' ')
    val tid=raw.substring(0,left).trim().toLong()
    require(tid==expectedTid)
    val name=raw.substring(left+1,right)
    val tail=raw.substring(right+2).trim().split(Regex("\\s+"))
    require(tail.size>=20 && tail[0].length==1)
    // Tail begins at field 3 (state); proc stat utime/stime are 14/15, starttime 22.
    val ticks=addThreadTicks367(tail[11].toLong(),tail[12].toLong())
    val start=tail[19].toLong();require(start>=0)
    val bucket=when {
        name=="ghostlane-rt" -> ThreadCpuBucket367.Rust
        name=="OlcboxTun2Socks" -> ThreadCpuBucket367.Hev
        name=="obhodus-dpi" -> ThreadCpuBucket367.Dpi
        name.startsWith("DefaultDispatch") -> ThreadCpuBucket367.Dispatcher
        else -> ThreadCpuBucket367.Other
    }
    ThreadCpuReading367(ThreadCpuIdentity367(tid,start),bucket,ticks)
}.getOrNull()
internal fun threadCpuTotals367(capture: ThreadCpuCapture367): LongArray {
    val totals=LongArray(ThreadCpuBucket367.entries.size)
    for (r in capture.readings.values) {
        val i=r.bucket.ordinal;totals[i]=addThreadTicks367(totals[i],r.ticks)
    }
    return totals
}
internal fun threadCpuDelta367(base: ThreadCpuCapture367, now: ThreadCpuCapture367): ThreadCpuDelta367? = runCatching {
    require(base.tickHz>0 && base.tickHz==now.tickHz && now.startedMs>=base.finishedMs)
    val ticks=LongArray(ThreadCpuBucket367.entries.size)
    var matched=0;var newThreads=0;var retired=0;var oldUnknown=0;var newUnknown=0
    var rollback=0;var bucketChanged=0
    for ((tid,old) in base.readings) {
        val live=now.readings[tid]
        if(live==null) {
            if(now.completeListing && tid !in now.attemptedIds) retired++ else oldUnknown++
            continue
        }
        if(live.identity!=old.identity){retired++;continue}
        if(live.ticks<old.ticks){rollback++;continue}
        // Thread can rename. Never assign its interval to a guessed bucket.
        if(live.bucket!=old.bucket){bucketChanged++;continue}
        val i=old.bucket.ordinal
        ticks[i]=addThreadTicks367(ticks[i],live.ticks-old.ticks)
        matched++
    }
    for ((tid,live) in now.readings) {
        val old=base.readings[tid]
        if(old!=null) {
            if(live.identity!=old.identity)newThreads++
        } else if(base.completeListing && tid !in base.attemptedIds) newThreads++ else newUnknown++
    }
    ThreadCpuDelta367(ticks,matched,newThreads,retired,oldUnknown,newUnknown,rollback,bucketChanged)
}.getOrNull()
internal fun threadCpuBucketFields367(ticks: LongArray): String =
    "rust_ticks=${ticks[0]} hev_ticks=${ticks[1]} dpi_ticks=${ticks[2]} dispatcher_ticks=${ticks[3]} other_ticks=${ticks[4]}"
internal fun threadCpuIntervalLine367(route: ThreadCpuRoute367, base: ThreadCpuCapture367, now: ThreadCpuCapture367): String {
    val delta=threadCpuDelta367(base,now)?:return "Thread CPU interval: unavailable (incomparable snapshots)"
    return "Thread CPU interval: baseline_route=${route.label} interval_ms=${now.startedMs-base.startedMs} " +
        "baseline_capture_ms=${base.finishedMs-base.startedMs} export_capture_ms=${now.finishedMs-now.startedMs} " +
        "tick_hz=${now.tickHz} baseline_count=${base.listedCount} baseline_sampled=${base.readings.size} " +
        "current_count=${now.listedCount} current_sampled=${now.readings.size} matched=${delta.matched} " +
        "new=${delta.newThreads} retired=${delta.retiredThreads} baseline_unobserved=${delta.baselineUnobserved} " +
        "current_unobserved=${delta.currentUnobserved} rollback=${delta.counterRollback} renamed=${delta.bucketChanged} " +
        "lower_bound=true " + threadCpuBucketFields367(delta.ticks)
}

