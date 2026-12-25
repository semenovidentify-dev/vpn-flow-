#!/usr/bin/env python3
"""Gate externally delivered configuration URLs before any lookup or state change."""
from pathlib import Path
import hashlib,sys
base=Path(sys.argv[1])/"sharedUI/src"
def checked(path,sha):
    p=base/path
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha,(p,"unexpected baseline")
    return p,p.read_text()
def one(s,a,b):
    assert s.count(a)==1,(a[:120],s.count(a))
    return s.replace(a,b,1)
p,s=checked("androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt","bfafa4a94b2e32e4754c64c42607889fcfa3240c3303977cca6989669ba746ba")
s=one(s,"import org.olcbox.app.admin.AdminState","""import org.olcbox.app.admin.AdminState
import org.olcbox.app.net.ExternalImportConsent365
import multiplatform_app.sharedui.generated.resources.external_import_title365
import multiplatform_app.sharedui.generated.resources.external_import_body365
import multiplatform_app.sharedui.generated.resources.external_import_accept365
import multiplatform_app.sharedui.generated.resources.action_cancel""")
a="""    // A link from a bot or a panel goes through the same import as a paste;
    // the person sees the list appear, or a toast saying why not.
    if (pendingImportLink != null) {
        LaunchedEffect(pendingImportLink) {
            pendingImportLink.collect { link ->
                if (link == null) return@collect
                pendingImportLink.value = null
                viewModel.onImportLink(
                    uri = link,
                    onComplete = {
                        reloadLocationsAfterImport {
                            Toast.makeText(context, serverListAddedText, Toast.LENGTH_SHORT).show()
                        }
                    },
                    onError = { message -> Toast.makeText(context, message, Toast.LENGTH_LONG).show() }
                )
            }
        }
    }
"""
b="""    // ACTION_VIEW is exported: another app can deliver a link without a user
    // tapping it. Before any subscription request or selected server change,
    // ask for explicit consent. Manual paste/file imports are unchanged.
    // Keep the secret in composition memory only, never SavedState or a log.
    var externalImportRequest365 by remember { mutableStateOf<ExternalImportConsent365.Request?>(null) }
    if (pendingImportLink != null) {
        LaunchedEffect(pendingImportLink) {
            pendingImportLink.collect { link ->
                if (link == null || !pendingImportLink.compareAndSet(link, null)) return@collect
                externalImportRequest365 = ExternalImportConsent365.offer(externalImportRequest365, link)
            }
        }
    }
    externalImportRequest365?.let { request ->
        fun dismissRequest() {
            if (externalImportRequest365 === request) externalImportRequest365 = null
        }
        AlertDialog(
            onDismissRequest = ::dismissRequest,
            title = { Text(stringResource(Res.string.external_import_title365)) },
            text = { Text(stringResource(Res.string.external_import_body365)) },
            confirmButton = {
                TextButton(onClick = {
                    val approved = ExternalImportConsent365.approved(externalImportRequest365, request)
                    if (approved != null) {
                        dismissRequest()
                        viewModel.onImportLink(
                            uri = approved,
                            onComplete = {
                                reloadLocationsAfterImport {
                                    Toast.makeText(context, serverListAddedText, Toast.LENGTH_SHORT).show()
                                }
                            },
                            onError = { message -> Toast.makeText(context, message, Toast.LENGTH_LONG).show() }
                        )
                    }
                }) { Text(stringResource(Res.string.external_import_accept365)) }
            },
            dismissButton = {
                TextButton(onClick = ::dismissRequest) { Text(stringResource(Res.string.action_cancel)) }
            }
        )
    }
"""
s=one(s,a,b)
p.write_text(s)
for locale,sha,strings in [
    ("values","7dd45f9f2fea1f918c99d42b04f40f122daaf0388616614a6df504bcd5e81198",["Import a connection?","This link may change the selected connection and server list. Only import links you trust.","Import"]),
    ("values-ru","655cab80a1de27123009f0457d7b6b405626211f86740ec1feffc5509e2c5659",["Импортировать подключение?","Ссылка может изменить выбранное подключение и список серверов. Импортируйте только доверенные ссылки.","Импортировать"]),
    ("values-fa","39c85003dd6cf04b5957d43de8bb0802f83aea695f1e991044ab4891acc18306",["اتصال وارد شود؟","این پیوند ممکن است اتصال انتخاب‌شده و فهرست سرورها را تغییر دهد. فقط پیوندهای مورد اعتماد را وارد کنید.","وارد کردن"]),
    ("values-zh","66f57406cd4cb9c1d82d3dbb46e307bb356812bcc41956e5e731b8eb606cef26",["导入连接？","此链接可能会更改当前选中的连接和服务器列表。请仅导入可信链接。","导入"])
]:
    p,s=checked(f"commonMain/composeResources/{locale}/strings.xml",sha)
    extra="".join(f'    <string name="{k}">{v}</string>\n' for k,v in zip(["external_import_title365","external_import_body365","external_import_accept365"],strings))
    p.write_text(one(s,"</resources>",extra+"</resources>"))
p=base/"commonMain/kotlin/org/olcbox/app/net/ExternalImportConsent365.kt"
assert not p.exists()
p.write_text('''package org.olcbox.app.net

/** First pending link wins; a stale dialog cannot approve a replacement.
 * No payload in toString, saved-state or persistence. Only the UI can consume
 * an exact observed request after the user presses Import. */
internal object ExternalImportConsent365 {
    class Request internal constructor(internal val uri: String)
    fun offer(current: Request?, uri: String): Request = current ?: Request(uri)
    fun approved(current: Request?, observed: Request): String? =
        observed.uri.takeIf { current === observed }
}
''')
p=base/"commonTest/kotlin/org/olcbox/app/net/ExternalImportConsent365Test.kt"
assert not p.exists()
p.write_text('''package org.olcbox.app.net

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertSame
import kotlin.test.assertFalse

class ExternalImportConsent365Test {
    @Test fun firstPendingLinkCannotBeReplacedByALaterIntent() {
        val first = ExternalImportConsent365.offer(null, "synthetic-1")
        val later = ExternalImportConsent365.offer(first, "synthetic-2")
        assertSame(first, later)
        assertEquals("synthetic-1", ExternalImportConsent365.approved(later, first))
        assertFalse(first.toString().contains("synthetic-1"))
    }
    @Test fun dismissedOrReplacedDialogCannotBeApproved() {
        val first = ExternalImportConsent365.offer(null, "synthetic-1")
        assertNull(ExternalImportConsent365.approved(null, first))
        val next = ExternalImportConsent365.offer(null, "synthetic-1")
        assertNull(ExternalImportConsent365.approved(next, first))
        assertEquals("synthetic-1", ExternalImportConsent365.approved(next, next))
    }
}
''')
print("OBHODUS_365_EXTERNAL_IMPORT_CONSENT_SOURCE PASS")
