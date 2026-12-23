package media.semenov.flow.vault

import org.junit.Assert.*
import org.junit.Test

class TrustedAppIdentityTest {
    private val a = "a".repeat(64)
    private val b = "b".repeat(64)
    private val c = "c".repeat(64)
    @Test fun exactSigningSetAndPackage() {
        val original = TrustedAppIdentity.create("com.example.test", listOf(a,b))!!
        assertTrue(original.matches(TrustedAppIdentity.create("com.example.test", listOf(b,a))))
        assertFalse(original.matches(TrustedAppIdentity.create("com.example.other", listOf(a,b))))
        assertFalse(original.matches(TrustedAppIdentity.create("com.example.test", listOf(a,c))))
        assertFalse(original.matches(TrustedAppIdentity.create("com.example.test", listOf(a))))
        assertFalse(original.matches(null))
    }
    @Test fun malformedIdentityRejected() {
        assertNull(TrustedAppIdentity.create("com.example/test", listOf(a)))
        assertNull(TrustedAppIdentity.create("com.example.test", emptyList()))
        assertNull(TrustedAppIdentity.create("com.example.test", listOf(a,a)))
        assertNull(TrustedAppIdentity.create("com.example.test", listOf("bogus")))
    }
    @Test fun secretNeverInToStringAndLegacyWithoutProvenance() {
        val fake = Item("id", "Fake", "test-only", "tag", extra = mapOf("Логин" to "test-login"))
        assertNull(fake.sourceApp)
        assertFalse(fake.toString().contains("test-only"))
        assertFalse(fake.toString().contains("test-login"))
        assertEquals("Item(redacted)", fake.toString())
    }
}
