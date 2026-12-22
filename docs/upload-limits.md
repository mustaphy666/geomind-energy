# Upload limits for private previews

Set GEOMIND_MAX_FILE_BYTES (default 20 MiB) and GEOMIND_MAX_STORE_BYTES
(default 500 MiB per upload directory) in bytes before starting the API.
Use a single worker with private storage. The lock is process-local.
A full directory rejects new files. Existing uploads remain until an operator
removes them. Removing LAS files prevents recalculation from saved projects.

Before exposing this service, enforce request limits at the proxy before
multipart parsing, add authentication and per-user isolation, and set a
retention policy. These checks do not limit parsed memory, vector storage
or temporary request files. File headers do not establish file safety.
