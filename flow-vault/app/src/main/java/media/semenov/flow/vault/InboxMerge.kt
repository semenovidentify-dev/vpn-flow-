package media.semenov.flow.vault

/** Same event ID handles process crash/retry; unchanged credential retry is not duplicated.
 * Never overwrite a different password or account. */
internal object InboxMerge {
    fun shouldAppend(existing: List<Item>, item: Item): Boolean = existing.none {
        it.id == item.id || (it.category == "Пароли" && it.secret == item.secret && it.extra == item.extra &&
            ((item.sourceApp != null && item.sourceApp.matches(it.sourceApp)) ||
                (item.sourceApp == null && it.sourceApp == null && it.tags == item.tags &&
                    item.tags.startsWith("Приложение: "))))
    }
}
