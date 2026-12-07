# Library 26.2 — candidate audit

Base exact L26.1 UI SHA256 803214a693dd3f84eda08b102a7690ebe3d826223a0d188a1fdacb60c68f3173.
Candidate UI SHA256 7e1deb31a56aede4623cb077626e1e86d23a8ad6f523f99fba6528d28a641737.
Candidate ZIP SHA256 19627ae8638c599d1047a98b35426beb23412f3f5672af00c2266af7cf33064f.

CI36 tool contracts verified at commit 567757bddceca3a774f3135babadfbe466e60bba, homeflow/alarms.go:65–81 and homeflow/mac_v12.go:192–197. Timer route requires an explicit single minute-based request, matching arguments, scheduled status, valid alarm ID and timestamp, default label, no scenario and expected time within ±15s. Notes route requires short plain explicit dictated text, exact argument match and created status/title. Complex or ambiguous requests fall back to Gemini. Timer expiration announcement unchanged; Mac must be awake and Home Flow running. Note body not independently read back. Added explicit action veto and bounded pre-roll for create/set requests. No native command execution changes.

149/149 Node VM tests, same expanded suite on L26.1 143/149. Real Chromium OfflineAudioContext synthetic edge regression repeated, maximum step 0.01389 for unchanged L26 PCM engine vs two 0.5 jumps in L25. Not live Gemini or actual Mac. File transaction tests passed from exact L25, L26 and L26.1; deterministic rebuild, ZIP integrity and checksum manifest verified. 204 eligible clips / 77 tags; all 384 original WAV hashes rechecked. 138 pending conditions, 24 wording review, 18 excluded. No model retraining, dynamic app resolution or Wi-Fi navigation. No auto deployment.

The repository contains exact non-personal incremental source files and seven regression cases (append to previous full suite). The personalized base UI, audio, weights, and complete ZIP are not uploaded to the public repository. Use separately delivered candidate archive for complete build inputs. Blob IDs: task-outcomes.js b65103a94c52afe54c7bd1c2665f27d9313e724a; build.py e41ddaa4ab9ea88b23e34ec0c5b6f187dbbf180d; regression-262.cjs 1c2087e2e22232f4add81580cbc778acde589ebd.
