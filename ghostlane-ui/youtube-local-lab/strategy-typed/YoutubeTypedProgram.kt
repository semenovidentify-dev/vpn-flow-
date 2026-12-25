package org.olcbox.app.vpn

/** Exactly the audited C stage3 capability; numeric ABI, not a command line. */
internal enum class TypedDpiOp(val abi: Int) { Split(0), TlsRecord(1), Disorder(2) }
internal enum class TypedDpiAnchor(val abi: Int) { Absolute(0), SniStart(1), SniMiddle(2), SniEnd(3) }
internal data class TypedDpiStep(val op: TypedDpiOp, val bytes: Int, val anchor: TypedDpiAnchor) {
    init { require(bytes in 1..64) }
}
internal class TypedDpiProgram(steps: List<TypedDpiStep>, val udpFake: Int) {
    private val values = steps.toList()
    init { require(values.size in 1..11 && udpFake in 0..1) }
    fun steps(): List<TypedDpiStep> = values.toList()
    /** New defensive array: triples [op, bytes, anchor], UDP fake count is separate. */
    fun nativeTriples(): IntArray = IntArray(values.size * 3).also { out ->
        values.forEachIndexed { index, step ->
            out[index * 3] = step.op.abi
            out[index * 3 + 1] = step.bytes
            out[index * 3 + 2] = step.anchor.abi
        }
    }
    override fun equals(other: Any?) = other is TypedDpiProgram &&
        udpFake == other.udpFake && values == other.values
    override fun hashCode() = 31 * values.hashCode() + udpFake
    companion object {
        const val CAPABILITY = "byedpi-0.17.3-97bdf6b-obd-typed-wifi-udp-v1"
        fun fromNative(triples: IntArray, udpFake: Int): TypedDpiProgram? = try {
            require(triples.size in 3..33 && triples.size % 3 == 0)
            val steps = triples.toList().chunked(3).map {
                val op = TypedDpiOp.values().single { op -> op.abi == it[0] }
                val anchor = TypedDpiAnchor.values().single { anchor -> anchor.abi == it[2] }
                TypedDpiStep(op, it[1], anchor)
            }
            TypedDpiProgram(steps, udpFake)
        } catch (_: Exception) { null }
        /** Baseline native split 1, no fake UDP. Not equivalent to legacy UDP-denied runtime. */
        fun builtIn() = TypedDpiProgram(listOf(TypedDpiStep(TypedDpiOp.Split, 1, TypedDpiAnchor.Absolute)), 0)
    }
}
internal class TypedDpiCandidate internal constructor(
    val origin: ExternalStrategyOrigin,
    val row: Int,
    val program: TypedDpiProgram
)
internal data class TypedDpiImport(
    val origin: ExternalStrategyOrigin,
    val totalRows: Int,
    val rejectedRows: Int,
    val duplicates: Int,
    val candidates: List<TypedDpiCandidate>
)
