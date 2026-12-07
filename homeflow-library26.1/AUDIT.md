 # Library 26.1 — candidate audit

Base Library 26 UI SHA-256: 154bf8711062dd7cfc1cab3237efdb2139a29b3e4675d71da03af1d0cac31fb8.
Candidate UI SHA-256: 803214a693dd3f84eda08b102a7690ebe3d826223a0d188a1fdacb60c68f3173.
Candidate ZIP SHA-256: 066797d57764d8c2bfc08e159391b3cdf9bdc2a0a41807eacd892d9af7824c6f.

Node VM: 142/142, exact L26 baseline 135/142 on expanded suite. Actual Chromium synthetic PCM tests repeated: candidate max step <=0.01389, L25 two 0.5 jumps. File transaction tests passed from exact L25 and L26, including rollback, refusal, interrupted pair and idempotency. Deterministic UI rebuild, bash syntax and ZIP integrity verified.

This directory contains the exact incremental build recipe, helper and eight new test cases (append regression-261.cjs to the L26 regression suite). It does not contain the personalized base UI, audio recordings, model weights, or the full ZIP; use the separately delivered candidate archive for those build inputs that are included. No model retraining, new native capabilities, extension changes or live Mac/Gemini verification. No automatic deployment. Existing model remains version 25.0.0. Warm health probes begin only when the UI is idle; speech starting during a probe can still cause transient fallback. Recovery of a dead extension worker is not guaranteed by this UI patch. Freeform remains unsupported by the fixed CI36 native app map; explicit refusal may use a local recording. Never claim accepted launch is confirmed success.
