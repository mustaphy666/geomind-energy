# Invite-only well evaluation

Use HTTPS, an explicit trusted frontend origin and a protected server. Set GEOMIND_REQUIRE_AUTH=1 in the API environment so missing keys prevent startup. Set GEOMIND_ACCESS_KEYS to a JSON object mapping unique lowercase account IDs to SHA-256 hex digests of independent random access keys. Generate each with Python secrets.token_urlsafe(32), hash the UTF-8 bytes using hashlib.sha256 and distribute the original securely. Never use passwords or the short CI fixture values. Restart after rotation. Never recycle account IDs.

Local mode without either variable remains unauthenticated. Do not expose it. Private mode stores LAS under private_logs per account and disables document routes and external AI. Keys and projects are memory-only in the browser. Reload or sign out to clear the session. Sign-out does not revoke a key or delete files. Existing local logs remain separate. Apply proxy limits, rate limits, retention and access controls before hosting.
