# Invite-only well evaluation

Use HTTPS, an explicit trusted frontend origin and a protected server. Set GEOMIND_REQUIRE_AUTH=1 in the API environment so missing keys prevent startup. Set GEOMIND_ACCESS_KEYS to a JSON object mapping unique lowercase account IDs to SHA-256 hex digests of independent random access keys. Generate each with Python secrets.token_urlsafe(32), hash the UTF-8 bytes using hashlib.sha256 and distribute the original securely. Never use passwords or the short CI fixture values. Restart after rotation. Never recycle account IDs.

Local mode without either variable remains unauthenticated. Do not expose it. Private mode stores LAS under private_logs per account and disables document routes and external AI. Keys and projects are memory-only in the browser. Reload or sign out to clear the session. Sign-out does not revoke a key or delete files. Existing local logs remain separate. Apply proxy limits, rate limits, retention and access controls before hosting.

## Public demo account

Set GEOMIND_GUEST=1 to show a "Try it as a guest" button. Guests share one
folder and one rate limit, and cannot open wells from private accounts. The
guest key is public, so set GEOMIND_RETENTION_HOURS=24 as well.

## Single-worker limits

The private API allows 60 authenticated requests per account and 10 failed
credentials per client IP in a rolling minute. Override with positive integer
GEOMIND_REQUESTS_PER_MINUTE and GEOMIND_FAILED_PER_MINUTE values.
HTTP 429 includes Retry-After in seconds. Only trust forwarded addresses from
your own proxy. Counters reset on restart. Limit request size and traffic
at the proxy too, including health checks and preflight requests.

## Optional automatic deletion

GEOMIND_RETENTION_HOURS defaults to 0 (off). Before enabling, back up logs
you need and review all private_logs account directories, including retired
accounts. A positive integer such as 72 enables permanent deletion on startup
and hourly in private mode. Age uses last file modification time, not reads.
Only lowercase UUIDv4 .las files directly inside account folders are eligible.
Active accounts wait until a later sweep. Recalculation requires a fresh upload
after expiry. Keep private_logs on local storage under the API user's exclusive
control and run one worker. Local well_logs, PDFs and browser data are excluded.
