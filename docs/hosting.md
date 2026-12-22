# Private preview

Build the root Dockerfile. Set GEOMIND_ACCESS_KEYS as a runtime secret following private-preview.md. Use one instance, host-managed HTTPS and health path /api/. Only expose PORT (default 10000). The sign-in page and bundled synthetic example are public. Real evaluations require a key.

Use synthetic data only until retention and persistent storage are agreed. Container storage can disappear on restart. Configure edge request limits on the hosting provider. The gateway caps bodies at 21 MiB including multipart overhead and passes only its direct peer IP, so users behind a common proxy may share failed-login limits. Do not commit access keys. No uploads are automatically deleted by the app by default.
