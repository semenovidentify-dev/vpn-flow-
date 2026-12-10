package org.olcbox.app.vpn

fun main() {
    val options = listOf<UpstreamCandidate?>(null) + listOf(false, true).flatMap { validated ->
        UpstreamTransport.entries.map { UpstreamCandidate(false, validated, it) }
    }
    var checked = 0
    var originalCalls = 0
    var actualCalls = 0
    fun verify(values: List<UpstreamCandidate?>) {
        val ids = Array(values.size) { it }
        for (active in -1..values.size) for (excluded in -1..values.size) {
            val candidates = values.mapIndexed { i, c -> c?.copy(isActive = i == active) }
            val eligible = candidates.indices.filter { it != excluded && candidates[it] != null }
            val expected = UpstreamNetworkSelector.selectIndex(eligible.map { checkNotNull(candidates[it]) })
                ?.let { eligible[it] }
            val calls = mutableListOf<Int>()
            val result = UpstreamNetworkSelector.selectBest(ids, excluded,
                UpstreamNetworkSelector.ACTIVE_PRIORITY) { id ->
                calls.add(id)
                val c = candidates[id]
                if (c == null) -1 else UpstreamNetworkSelector.priority(c.isActive, c.isValidated, c.transport)
            }
            check(result == expected) { "selection mismatch $candidates $excluded" }
            val expectedCalls = candidates.indices.filter { it != excluded }.let { all ->
                if (active in eligible) all.takeWhile { it != active } + active else all
            }
            check(calls == expectedCalls) { "callback mismatch $calls $expectedCalls" }
            checked++
            originalCalls += candidates.indices.count { it != excluded }
            actualCalls += calls.size
        }
    }
    fun enumerate(prefix: List<UpstreamCandidate?>, depth: Int) {
        verify(prefix)
        if (depth > 0) for (c in options) enumerate(prefix + c, depth - 1)
    }
    enumerate(emptyList(), 4)
    check(actualCalls < originalCalls)
    println("PASS $checked exhaustive cases; callbacks $originalCalls -> $actualCalls")
    // Old generic callers retain full evaluation except at the absolute Int maximum.
    val seen = mutableListOf<Int>()
    check(UpstreamNetworkSelector.selectBest(arrayOf(0, 1, 2), null) { seen.add(it); 100 + it } == 2)
    check(seen == listOf(0, 1, 2))
    println("PASS generic default remains full scan for normal scores")
}
