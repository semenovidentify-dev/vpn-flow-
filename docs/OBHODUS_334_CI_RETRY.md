# 334 CI retry

Run 49560357338: exact 334 overlay scope passed, native 332 build and verification passed, finished native core saved. Gradle failed before Kotlin compile because desktop-jvm-linux-x64:1.12.0-beta03 could not be downloaded: HTTP 429 on repo.maven.apache.org (JAR) and repo1.maven.org (POM). No Kotlin test execution or APK. Configuration cache error is the enclosing dependency failure, not evidence of an application source error.

Retry: keep all version pins, dependency verification and test gates. Alternate the two existing official Maven Central endpoints for the exact throttled module on HTTP 429, recognize POM as well as JAR failures, use bounded 60/120/180/240 second backoff and permit Gradle cache writes on this dedicated branch. Do not retry actual compiler or test failures. Native cache already saved on this branch; validate its identity before reuse. No source, signing, or transport changes. No APK until successful CI and artifact check.
