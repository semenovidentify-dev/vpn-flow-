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

/** User-initiated export only, on IO. These are currently live threads.
 * No PID, TID, raw thread label, file name or /proc line leaves this function. */
internal fun exportLiveThreads368(): String = runCatching {
    val threads = checkNotNull(java.io.File("/proc/self/task").list())
    val fdCount = java.io.File("/proc/self/fd").list()?.size
    val hz = android.system.Os.sysconf(android.system.OsConstants._SC_CLK_TCK)
    require(hz > 0)
    var read = 0
    val ticks = LongArray(5)
    for (tid in threads.take(192)) {
        runCatching {
            val raw = checkNotNull(java.io.File("/proc/self/task/$tid/stat").bufferedReader().use { it.readLine() })
            val start = raw.indexOf('(')
            val end = raw.lastIndexOf(')')
            require(start > 0 && end > start)
            val name = raw.substring(start + 1, end)
            val bucket = when {
                name == "ghostlane-rt" -> 0
                name == "OlcboxTun2Socks" -> 1
                name == "obhodus-dpi" -> 2
                name.startsWith("DefaultDispatch") -> 3
                else -> 4
            }
            val tail = raw.substring(end + 2).split(' ', limit = 14)
            ticks[bucket] += tail[11].toLong() + tail[12].toLong()
            read++
        }
    }
    "Live threads: count=${threads.size} sampled=$read open_fds=${fdCount ?: "unknown"} tick_hz=$hz " +
        "rust_ticks=${ticks[0]} hev_ticks=${ticks[1]} dpi_ticks=${ticks[2]} " +
        "dispatcher_ticks=${ticks[3]} other_ticks=${ticks[4]}"
}.getOrDefault("Live threads: unavailable")
