package media.semenov.flow.vault

import org.junit.Assert.*
import org.junit.Test

class TemplateTitleTest {
    @Test fun automaticTitleFollowsEveryTemplateAndClears() {
        var title = templateTitle("", false, true, "GitHub")
        for (next in listOf("OpenAI", "Яндекс", "Claude")) {
            title = templateTitle(title.title, title.automatic, true, next)
            assertEquals(TemplateTitleDecision(next, true), title)
        }
        assertEquals(TemplateTitleDecision("", false), templateTitle(title.title, title.automatic, true, null))
    }

    @Test fun customTitleIsPreservedAcrossTemplateAndCategory() {
        for (next in listOf("OpenAI", "Яндекс", "Claude", null)) {
            assertEquals(TemplateTitleDecision("Мой проект", false), templateTitle("Мой проект", false, true, next))
            assertEquals(TemplateTitleDecision("GitHub", false), templateTitle("GitHub", false, true, next))
        }
    }

    @Test fun existingRecordTitleIsNeverAutomaticallyEdited() {
        assertEquals(TemplateTitleDecision("GitHub", false), templateTitle("GitHub", true, false, "Claude"))
        assertEquals(TemplateTitleDecision("GitHub", false), templateTitle("GitHub", false, false, null))
    }
}
