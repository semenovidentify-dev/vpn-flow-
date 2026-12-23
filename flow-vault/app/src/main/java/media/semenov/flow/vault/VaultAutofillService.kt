package media.semenov.flow.vault

import android.app.assist.AssistStructure
import android.os.Build
import android.os.Bundle
import android.os.CancellationSignal
import android.service.autofill.AutofillService
import android.service.autofill.FillCallback
import android.service.autofill.FillRequest
import android.service.autofill.FillResponse
import android.service.autofill.SaveCallback
import android.service.autofill.SaveInfo
import android.service.autofill.SaveRequest
import android.view.View
import android.view.autofill.AutofillId

/**
 * Experimental save-only native Android provider. The system asks for consent before
 * onSaveRequest; we never extract field values during onFillRequest or return Datasets.
 * Restrict to one explicitly hinted password field, one optional login, same activity.
 * WebView/browser domains are deliberately excluded until secure origin validation exists.
 */
class VaultAutofillService : AutofillService() {
    private class Field(val id: AutofillId, val node: AssistStructure.ViewNode)
    private class Form(val origin: String, val packageName: String, val password: Field, val username: Field?)

    private fun form(structure: AssistStructure, cancellation: CancellationSignal? = null): Form? {
        val component = structure.activityComponent ?: return null
        val caller = component.packageName
        if (!QuickImport.validPackage(caller) || caller == packageName ||
            caller == "com.android.settings" || caller == "com.android.systemui") return null
        var nodes = 0
        var web = false
        var invalid = false
        val passwords = mutableListOf<Field>()
        val usernames = mutableListOf<Field>()
        fun walk(node: AssistStructure.ViewNode, depth: Int) {
            if (invalid || web) return
            if (cancellation?.isCanceled == true || depth > 64 || ++nodes > 2048) {
                invalid = true; return
            }
            if (!node.webDomain.isNullOrBlank() || node.htmlInfo != null ||
                node.className?.endsWith("WebView", ignoreCase = true) == true) {
                web = true; return
            }
            val hints = node.autofillHints.orEmpty()
            val id = node.autofillId
            if (id != null && node.autofillType == View.AUTOFILL_TYPE_TEXT && node.isEnabled && node.visibility == View.VISIBLE) {
                val password = hints.any { it == View.AUTOFILL_HINT_PASSWORD || it == "newPassword" }
                val username = hints.any { it == View.AUTOFILL_HINT_USERNAME || it == View.AUTOFILL_HINT_EMAIL_ADDRESS || it == "newUsername" }
                if (password && username) { invalid = true; return }
                if (password) passwords.add(Field(id, node))
                if (username) usernames.add(Field(id, node))
                if (passwords.size > 1 || usernames.size > 1) { invalid = true; return }
            }
            for (i in 0 until node.childCount) {
                walk(node.getChildAt(i), depth + 1)
                if (invalid || web) break
            }
        }
        if (structure.windowNodeCount !in 1..16) return null
        for (i in 0 until structure.windowNodeCount) {
            walk(structure.getWindowNodeAt(i).rootViewNode, 0)
            if (invalid || web) return null
        }
        val password = passwords.singleOrNull() ?: return null
        val username = usernames.singleOrNull()
        if (username?.id == password.id) return null
        return Form(component.flattenToString(), caller, password, username)
    }

    override fun onFillRequest(request: FillRequest, cancellationSignal: CancellationSignal, callback: FillCallback) {
        // Only field structure, not autofillValue/text. Android collects user input for its
        // own consent dialog; no local vault read, credential dataset or background write.
        val response = runCatching {
            if (!EncryptedInbox(this).canAccept()) return@runCatching null
            val current = request.fillContexts.lastOrNull()?.structure ?: return@runCatching null
            val form = form(current, cancellationSignal) ?: return@runCatching null
            if (cancellationSignal.isCanceled) return@runCatching null
            val save = SaveInfo.Builder(
                if (form.username == null) SaveInfo.SAVE_DATA_TYPE_PASSWORD
                else SaveInfo.SAVE_DATA_TYPE_PASSWORD or SaveInfo.SAVE_DATA_TYPE_USERNAME,
                arrayOf(form.password.id)
            )
            form.username?.let { save.setOptionalIds(arrayOf(it.id)) }
            // System-owned consent only; no custom overlay or secret in the description.
            save.setDescription("Локально, в зашифрованном виде")
            val state = Bundle().apply {
                putString("origin", form.origin)
                putString("eventId", java.util.UUID.randomUUID().toString())
                installedIdentity(this@VaultAutofillService, form.packageName)?.let { identity ->
                    putStringArrayList("certificates", ArrayList(identity.certificates))
                }
                putParcelable("passwordId", form.password.id)
                putParcelable("usernameId", form.username?.id)
            }
            FillResponse.Builder().setSaveInfo(save.build()).setClientState(state).build()
        }.getOrNull()
        callback.onSuccess(response)
    }

    @Suppress("DEPRECATION")
    private fun fieldId(state: Bundle, key: String): AutofillId? =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) state.getParcelable(key, AutofillId::class.java)
        else state.getParcelable(key)

    private fun value(field: Field?, max: Int): String? {
        val v = field?.node?.autofillValue ?: return null
        if (!v.isText) return null
        val text = v.textValue ?: return null
        if (text.length !in 1..max) return null
        // Preserve the exact submitted text. Do not fetch any other field by guessing.
        return text.toString().takeIf { it.isNotBlank() && it.length <= max }
    }

    private fun sourceTitle(sourcePackage: String): String = runCatching {
        @Suppress("DEPRECATION")
        val info = packageManager.getApplicationInfo(sourcePackage, 0)
        packageManager.getApplicationLabel(info).toString().filterNot {
            it.isISOControl() || Character.getType(it) == Character.FORMAT.toInt()
        }.trim().take(80).ifBlank { sourcePackage }
    }.getOrDefault(sourcePackage)

    override fun onSaveRequest(request: SaveRequest, callback: SaveCallback) {
        nativeSaveDiagnostic(this, NativeSaveStage.REQUEST)
        fun reject(stage: NativeSaveStage): Boolean {
            nativeSaveDiagnostic(this, stage)
            return false
        }
        var failureMessage = "Не удалось сохранить пароль. Откройте «Ключи» и проверьте хранилище."
        val saved = runCatching {
            val state = request.clientState ?: return@runCatching reject(NativeSaveStage.REJECT_STATE)
            val origin = state.getString("origin") ?: return@runCatching reject(NativeSaveStage.REJECT_STATE)
            val passwordId = fieldId(state, "passwordId") ?: return@runCatching reject(NativeSaveStage.REJECT_STATE)
            val eventId = state.getString("eventId") ?: return@runCatching reject(NativeSaveStage.REJECT_STATE)
            val usernameId = fieldId(state, "usernameId")
            val current = request.fillContexts.lastOrNull()?.structure ?: return@runCatching reject(NativeSaveStage.REJECT_FORM)
            val form = form(current) ?: return@runCatching reject(NativeSaveStage.REJECT_FORM)
            if (!QuickImport.matchesBinding(origin, form.origin, passwordId, form.password.id, usernameId, form.username?.id))
                return@runCatching reject(NativeSaveStage.REJECT_BINDING)
            val initialIdentity = state.getStringArrayList("certificates")?.let { TrustedAppIdentity.create(form.packageName, it) }
            if (state.containsKey("certificates") && initialIdentity == null) return@runCatching reject(NativeSaveStage.REJECT_IDENTITY)
            val actualIdentity = installedIdentity(this, form.packageName)
            // Verify a known source before extracting fields. Where package visibility
            // prevents signing identity lookup, the origin remains OS-bound, without a trusted provenance label.
            if (initialIdentity != null && !initialIdentity.matches(actualIdentity)) return@runCatching reject(NativeSaveStage.REJECT_IDENTITY)
            val password = value(form.password, QuickImport.MAX_SECRET) ?: return@runCatching reject(NativeSaveStage.REJECT_VALUE)
            val login = value(form.username, QuickImport.MAX_LOGIN)
            val item = Item(eventId, sourceTitle(form.packageName), password, "Приложение: ${form.packageName}",
                category = "Пароли", extra = login?.let { mapOf("Логин" to it) } ?: emptyMap(),
                sourceApp = initialIdentity).withSaveMetadata(null)
            EncryptedInbox(this).enqueue(eventId, item)
            true
        }.onFailure {
            if (it is InboxAlreadyQueued) failureMessage = "Запись уже находится в защищённой очереди. Откройте «Ключи»."
            nativeSaveDiagnostic(this, NativeSaveStage.PREPARE_FAILED)
        }.getOrDefault(false)
        if (saved) {
            // OS confirmed Save; ciphertext has been atomically written and verified.
            // No IntentSender or Activity launch: the originating app stays open.
            callback.onSuccess()
            nativeSaveDiagnostic(this, NativeSaveStage.CALLBACK_SENT)
        } else callback.onFailure(failureMessage)
    }
}
