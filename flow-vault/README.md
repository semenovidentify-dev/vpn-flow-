# Flow Vault 0.1 Local
Android offline-first vault for Pixel 10. Separate module; no dependency on existing VPN or Sales Flow code.

## Implementation contract
- Kotlin Android application, light Bento UI, accent #F97316.
- Android Keystore AES-GCM, unique IV per encryption, authenticated ciphertext, private atomic storage, fail closed on decryption error. Require device authentication before vault access; lock on background. Disable screenshots and OS backup. No INTERNET permission in local edition.
- CRUD, categories, search, explicit sensitive clipboard copy. Never log secrets. No real credentials in repository or tests.
- Future Orbit sync: separate device signing key and end-to-end encrypted vault, explicit pairing and revocation. No assistant plaintext access. Separate scoped service credential broker for automation.

## Release gate
Unit tests for record validation and encryption format; Android instrumentation tests for Keystore, persistence, CRUD, authentication and background locking; lint and debug APK build via isolated GitHub Actions workflow. Verify on Pixel before using real secrets. Do not claim production readiness.

Status: specification only; application and workflow not yet implemented.
