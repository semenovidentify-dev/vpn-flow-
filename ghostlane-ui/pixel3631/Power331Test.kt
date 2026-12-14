
fun main() {
    val api33 = listOf(12 to 500, 10 to 424, 8 to 346, 7 to 280)
    for ((pct, raw) in api33) {
        val line = Power331.fields(pct, raw, false, 293)
        check(line.contains("charge_uah=unknown") && line.contains("charge_raw=$raw "))
        check(line.endsWith("charge_status=suspect_scale temp_deci_c=293"))
    }
    check(Power331.fields(79, 3785000, false, -12) ==
        "battery_pct=79 charge_uah=3785000 charging_at_sample=false charge_raw=3785000 charge_status=plausible temp_deci_c=-12")
    for (v in listOf(null, 0, Int.MIN_VALUE, -1)) {
        val line = Power331.fields(30, v, null, Int.MIN_VALUE)
        check(line.endsWith("charging_at_sample=unknown charge_raw=unknown charge_status=missing temp_deci_c=unknown"))
    }
    for (v in listOf(null, 0, 1, -1, 101)) {
        check(Power331.fields(v, 12000, true, 0).endsWith("charge_status=unverified temp_deci_c=0"))
    }
    check(Power331.fields(100, Int.MAX_VALUE, true, 2000).endsWith("charge_status=suspect_scale temp_deci_c=unknown"))
    println("OBHODUS_331_POWER_JVM PASS")
}
