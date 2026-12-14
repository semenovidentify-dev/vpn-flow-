-- Perfetto v59.1. Use a separate diagnostic run. Nothing here attributes
-- device-wide power to a UID. Ignore traces with packet loss or truncation.
INCLUDE PERFETTO MODULE android.power_rails;

SELECT name, value FROM stats
WHERE severity IN ('error','data_loss') AND value > 0 ORDER BY name;

-- Count dispatched slices and actual runnable transitions with a known waker
-- separately. A wake is not a GPU, radio or CPU-cluster idle-state exit.
WITH runs AS (
  SELECT utid, sum(dur) AS ns, count(*) AS slices
  FROM sched WHERE dur > 0 GROUP BY utid
), wakes AS (
  SELECT utid, count(*) AS n FROM thread_state
  WHERE state = 'R' AND waker_utid IS NOT NULL GROUP BY utid
), roles AS (
  SELECT upid, CASE
    WHEN name = 'org.proofkit.app.vpnflowpixel356'
      OR name GLOB 'org.proofkit.app.vpnflowpixel356:*' THEN 'Obhodus'
    WHEN name GLOB 'com.google.android.youtube*' THEN 'YouTube'
    WHEN name GLOB '*codec*' OR name GLOB '*media.c2*' THEN 'media processes'
    WHEN name GLOB '*surfaceflinger*' THEN 'SurfaceFlinger'
  END AS role
  FROM process
)
SELECT role, t.upid, t.tid, t.name AS thread, round(r.ns / 1e6, 2) AS cpu_ms,
  r.slices, w.n AS observed_wakes
FROM roles JOIN thread t USING (upid)
JOIN runs r USING (utid) LEFT JOIN wakes w USING (utid)
WHERE role IS NOT NULL ORDER BY role, cpu_ms DESC;

-- The HAL may provide no tracks. The rails may overlap. Do not sum blindly.
-- energy_delta describes the previous interval on some versions. Take
-- both energy and duration from the same successive readings instead.
WITH measured AS (
  SELECT track_id, raw_power_rail_name, power_rail_name,
    lead(ts) OVER rail - ts AS dur,
    lead(energy_since_boot) OVER rail - energy_since_boot AS energy_delta
  FROM android_power_rails_counters
  WINDOW rail AS (PARTITION BY track_id ORDER BY ts, id)
)
SELECT track_id, raw_power_rail_name, power_rail_name,
  round(sum(dur) / 1e9, 3) AS covered_s,
  CASE WHEN min(energy_delta) >= 0 THEN round(sum(energy_delta) / 1e6, 4) END AS joules,
  CASE WHEN min(energy_delta) >= 0 THEN round(sum(energy_delta) * 1.0e6 / sum(dur), 2) END AS avg_mw
FROM measured
WHERE dur > 0 AND energy_delta IS NOT NULL
GROUP BY track_id, raw_power_rail_name, power_rail_name ORDER BY track_id;
