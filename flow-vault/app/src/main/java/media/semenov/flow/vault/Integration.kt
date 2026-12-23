package media.semenov.flow.vault

/** Точки расширения Orbit и Пикми. Реализаций нет; секреты через них не передаются. */
data class CredentialStatus(val service: String, val configured: Boolean, val expires: String?)

interface SyncTransport {
    suspend fun push(recordId: String, version: Long, encrypted: ByteArray)
}

interface CredentialBroker {
    suspend fun status(service: String): CredentialStatus
    suspend fun requestRotation(service: String)
}
