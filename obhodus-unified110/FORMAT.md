# Obhodus offline access v1

Treat the entire value as a private credential. No resolver, analytics, URL query, storage in browser, API keys or server URL are involved.

Transport text is the literal obhodus://import/v1/ followed by unpadded canonical base64url. Decode at most 12,288 bytes as strict UTF-8. Payload is a compact JSON object in this order.

* v is the integer 1
* lte is optional and contains a validated olcrtc-bundle v1 link
* wifi is optional and contains one AmneziaWG config

At least one profile must be present. No nulls, other keys, duplicates, nesting, padding or extra whitespace. Encode using json.dumps with ensure_ascii=False and compact separators. Require byte-for-byte equality after decoding and re-encoding. Confirm locally before replacing only the supplied sides. A pair uses the same atomic rename for the RTC entry and Android Keystore ciphertext. Never share a live sample. For chat delivery copy and paste as text. Use only a trusted channel.
