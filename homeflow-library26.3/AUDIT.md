# Library 26.3 — live feedback corrections

Base exact L26.2 UI SHA256 7e1deb31a56aede4623cb077626e1e86d23a8ad6f523f99fba6528d28a641737.
Candidate UI SHA256 96834a4d6b72b6d9d32b5ab6b7f972e5b2fb528c93c74adbded64d0462117949.
Candidate ZIP SHA256 e9ab8e1940db443993ff9fe6f1280b03a27edcea20a92a116d484ba11b3b964d.

Changes: settled completed classifier result releases arriving PCM immediately on non-action queries rather than retaining it until the 650 ms deadline; potential actions retain the previous budget. Exact standalone assistant name routes wake with settled input, without relying on embedding similarity. PCM engine preserves samples instead of interpolation and keeps adjacent scheduling when >=8 ms lead remains, preserving initial/gap lead and gain ramps. Notes diagnostics report created/failed/unconfirmed and reason without raw error, note body or title.

Verified on supplied archive: 153/153 VM tests; L26.2 150/153 on expanded suite. Real Chromium synthetic 3 kHz continuous waveform max absolute error first 24 samples after boundary 0.782417 -> 0; late schedulable packet gap 12 ms -> 0. Five earlier synthetic edge cases pass. Deterministic UI, ZIP integrity, SHA manifest, update/rollback exact L25/26/26.1/26.2 all checked. Catalog unchanged 204 eligible / 77 tags. Not real Gemini or Mac audio. Actual cause of all reported distortion remains unconfirmed.

Native Notes failure not fixed: new diagnostics separate backend/permission failure from local route mismatch. Never repeat note creation blindly. Freeform remains unsupported in CI36 fixed app list and no open_app call appeared in the relevant live test turns. No native changes or model retraining. Exact non-personal PCM engine and build recipe verified by git blob IDs b2d40d694a05dfbd88324dd8ffdf8bf7449b20f6 and b7aa1b986c3cb780033ffc4d6bf01b1d9628bce0. Full archive, personalized base UI, audio and model weights not published.
