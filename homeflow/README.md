# Home Flow — Test 05

Standalone macOS ARM64 proof of concept, not a fully native GUI. The existing user-tested Gemini 4 Live voice transport is retained, Sulafat default, Leda alternative. Chrome opens a loopback-only server. Google VAD detects end of speech; microphone remains active after the user presses Start. This is not a local wake-word detector. No other projects should be changed.

Display tools: explicit display_off and display_on only. Local Go bridge invokes fixed macOS pmset displaysleepnow and caffeinate -u -t 2 arguments, no arbitrary shell. A successful response means macOS accepted the command / process started, not confirmation of the monitor's physical state. The keep-awake assertion prevents idle system sleep but does not keep the display on. Monitor must be in standby rather than physically powered off.

Build from this directory: GOOS=darwin GOARCH=arm64 CGO_ENABLED=0 go build -trimpath -ldflags '-s -w' -o HomeFlow .
Run tests: go test ./... and go vet ./...
Use GEMINI_API_KEY or a private local Resources/gemini.key in the app bundle, or enter the key in Settings. Do not commit credentials.
A standalone ARM64 ZIP was cross-compiled in Linux; native macOS execution, tool delivery from the real API, microphone with the display asleep and actual monitor wake require the user's test. HTTP handler tests with simulated command runner, JS syntax, Mach-O architecture and ZIP integrity checked locally. No notarization.

Next after acceptance: native GUI/wake word and reconnection, Music Flow and Music Ducker, official Yandex Smart Home user API with OAuth, morning/night scenarios, local cached Sulafat TTS audio. No extra servers or paid APIs.

## Test 06 — Local wake activation
User confirmed Test 05 live conversation and display sleep/wake. Test 06 keeps the existing Gemini transport. Chrome on-device SpeechRecognition with ru-RU language pack is checked at runtime; no cloud STT fallback in standby. Accepts final recognized utterances starting with the exact word Соня, forwards the command text after local recognition stops and the live microphone starts. Returns to standby after 20 seconds of inactivity. Ordinary live conversation remains available. Network failures require manual reconnect in this iteration. Keep Chrome tab open; real screen-off/background behavior, voice pickup and wake accuracy require Mac testing. No Vosk dependency yet, no TTS library yet. Linux cross-build and mock recognition tests passed; not notarized. Local user-specific archive contains a private credential; GitHub source does not.
