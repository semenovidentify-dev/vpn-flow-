package media.semenov.flow.vault

/** Restore is append-only. Conflicting duplicates inside one authenticated backup are
 * malformed and rejected as a whole; an existing local ID always wins. */
internal object BackupMerge {
    data class Plan(val additions: List<Item>, val identical: Int, val conflicts: Int)
    internal class ConflictingIds : Exception("Conflicting backup IDs")
    fun plan(existing: List<Item>, restored: List<Item>): Plan {
        require(existing.all { it.id.isNotBlank() } && existing.map { it.id }.distinct().size == existing.size)
        val byId = existing.associateBy { it.id }
        val input = linkedMapOf<String, Item>()
        var identical = 0
        for (record in restored) {
            require(record.id.isNotBlank())
            val previous = input.putIfAbsent(record.id, record)
            if (previous != null) {
                if (previous != record) throw ConflictingIds()
                identical++
            }
        }
        val additions = mutableListOf<Item>()
        var conflicts = 0
        for (record in input.values) {
            val prior = byId[record.id]
            when {
                prior == null -> additions.add(record)
                prior == record -> identical++
                else -> conflicts++ // preserve existing, do not overwrite with backup version
            }
        }
        return Plan(additions.toList(), identical, conflicts)
    }
}
