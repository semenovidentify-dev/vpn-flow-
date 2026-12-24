package media.semenov.flow.vault

/** Editor-only ownership: an automatic title follows the selected service, a person's title does not. */
internal data class TemplateTitleDecision(val title: String, val automatic: Boolean)

internal fun templateTitle(current: String, automatic: Boolean, newRecord: Boolean, template: String?): TemplateTitleDecision {
    if (!newRecord) return TemplateTitleDecision(current, false)
    if (template == null) return TemplateTitleDecision(if (automatic) "" else current, false)
    return if (automatic || current.isBlank()) TemplateTitleDecision(template, true)
    else TemplateTitleDecision(current, false)
}
