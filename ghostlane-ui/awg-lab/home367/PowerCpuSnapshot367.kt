package org.olcbox.app.vpn.service

import org.olcbox.app.vpn.ProcessSample368

/** No sampler or callback. Called at the existing baseline, watchdog and export points. */
internal fun processSample368() = ProcessSample368(
    android.os.Process.getStartElapsedRealtime(),
    android.os.SystemClock.elapsedRealtime(),
    android.os.Process.getElapsedCpuTime(),
    android.os.SystemClock.uptimeMillis()
)

internal fun powerCpuSnapshot363(s: ProcessSample368 = processSample368()): String =
    "process_cpu_ms=${s.cpu} elapsed_realtime_ms=${s.elapsed} process_start_ms=${s.started} uptime_ms=${s.awake}"

/** One non-atomic local read of at most 192 live task stat files. ID/start tick
 * are retained in memory only, and the name is classified then discarded. */
private fun takeThreadCpuCapture367(): ThreadCpuCapture367 {
    val started=android.os.SystemClock.elapsedRealtime()
    val tasks=checkNotNull(java.io.File("/proc/self/task").list())
    val hz=android.system.Os.sysconf(android.system.OsConstants._SC_CLK_TCK)
    require(hz>0)
    val ids=tasks.asSequence().mapNotNull{it.toLongOrNull()?.takeIf{n->n>0}}.sorted().take(192).toSet()
    val readings=linkedMapOf<Long,ThreadCpuReading367>()
    for(tid in ids) {
        runCatching {
            val raw=checkNotNull(java.io.File("/proc/self/task/$tid/stat").bufferedReader().use{it.readLine()})
            parseThreadCpuStat367(raw,tid)
        }.getOrNull()?.let { readings[tid]=it }
    }
    return ThreadCpuCapture367(tasks.size,ids,readings,hz,started,android.os.SystemClock.elapsedRealtime())
}

/** A fenced process-memory baseline, never persisted. Begin/retire are constant
 * time; capture uses the already-owned IO job. A stale completion is discarded. */
private object ThreadCpuBaselineStore367 {
    data class Saved(val route:ThreadCpuRoute367,val capture:ThreadCpuCapture367)
    private var sequence=0L
    private var saved:Saved?=null
    @Synchronized fun begin():Long {saved=null;return ++sequence}
    @Synchronized fun retire(){++sequence;saved=null}
    @Synchronized fun current(token:Long):Boolean=token==sequence
    @Synchronized fun publish(token:Long,route:ThreadCpuRoute367,capture:ThreadCpuCapture367){
        if(token==sequence)saved=Saved(route,capture)
    }
    @Synchronized fun snapshot(): Pair<Long,Saved?> = sequence to saved
}
internal fun beginThreadCpuBaseline367():Long=ThreadCpuBaselineStore367.begin()
internal fun retireThreadCpuBaseline367()=ThreadCpuBaselineStore367.retire()

/** Called on IO only at a verified existing power baseline. */
internal fun captureThreadCpuBaseline367(token:Long,route:ThreadCpuRoute367,stillCurrent:()->Boolean) {
    if(!ThreadCpuBaselineStore367.current(token)||!stillCurrent())return
    val capture=runCatching{takeThreadCpuCapture367()}.getOrNull()?:return
    if(stillCurrent())ThreadCpuBaselineStore367.publish(token,route,capture)
}

/** User-initiated export only, on IO. Preserve the existing lifetime summary
 * and use the exact same live snapshot for a conservative interval comparison.
 * No PID, TID, raw thread label, file name or /proc line leaves this function. */
internal fun exportLiveThreads368(): String = runCatching {
    val (token,baseline)=ThreadCpuBaselineStore367.snapshot()
    val now=takeThreadCpuCapture367()
    val fdCount=java.io.File("/proc/self/fd").list()?.size
    val lifetime=threadCpuTotals367(now)
    val interval=when {
        baseline==null -> "Thread CPU interval: unavailable (no verified baseline)"
        !ThreadCpuBaselineStore367.current(token) -> "Thread CPU interval: unavailable (baseline changed during export)"
        else -> threadCpuIntervalLine367(baseline.route,baseline.capture,now)
    }
    "Live threads: count=${now.listedCount} sampled=${now.readings.size} open_fds=${fdCount ?: "unknown"} tick_hz=${now.tickHz} " +
        threadCpuBucketFields367(lifetime) + "\n" + interval
}.getOrDefault("Live threads: unavailable\nThread CPU interval: unavailable")

