# Deployment

Audience: the team preparing a demonstration. This is a **local research prototype**. It is
deployed by running it on one Windows laptop. There is no production deployment, no container
image and no cloud hosting, and it must not be used with real patient data.

## Local deployment (default)

```mermaid
flowchart LR
    B[Browser on the same laptop] -->|http://127.0.0.1:5173| V[Vite dev server<br/>frontend]
    V -->|/api proxy| U[Uvicorn + FastAPI<br/>127.0.0.1:8000]
    U --> DB[(PostgreSQL 127.0.0.1:55432<br/>or SQLite .opd/demo.sqlite3)]
    U --> M[ml/saved_models/h1.joblib]
```

1. `setup.bat` once (see [INSTALLATION.md](INSTALLATION.md)).
2. `start.bat`. Both servers bind to `127.0.0.1` only.
3. Stop with Ctrl+C, which also stops the child processes.

`start.bat` serves the UI through the Vite development server. `run_tests.bat` also runs the
type-checked production build (`npm --prefix frontend run build`, output `frontend\dist`) to prove
it compiles. Nothing serves `dist` yet.

## Packaging the submission

`package_submission.bat` (`scripts.submission.package_h1`) validates `submission\H1_predictions.csv`,
refuses to run if the tracked project has uncommitted changes, clones the committed branch into a
temporary folder and archives only `.gitignore`, `README.md`, `LICENSE` (if present), `submission/`
and `FULL_CODE/` into `M1887_H1.zip`. It checks that `FULL_CODE/setup.bat` and the predictions are
present and identical to the validated file. Commit first, after review.

## Remote demonstration through Microsoft Dev Tunnels


Forward the frontend port only. The default is 5173. Keep FastAPI on loopback. Set OPD_TUNNEL_ORIGIN in the project root .env to the exact HTTPS origin without a path or query, for example `https://example-5173.inc1.devtunnels.ms`. Restart both processes with FULL_CODE/start.bat after changing it. Remove the setting when the tunnel is retired. Use only fictional data and restrict tunnel access to intended testers. The demo includes demo sign-in options.

Vite accepts the configured hostname and proxies /api to the loopback OPD_API_PORT. FastAPI includes that one origin alongside the configured origins. Microsoft can rewrite Origin to the local frontend origin. If overriding OPD_ORIGINS, retain the correct localhost frontend origin. The tunnel setting enables Secure cookies even after TLS termination. The application does not trust arbitrary forwarded hosts, allow wildcard origins, or require cross-site cookies. See [Microsoft Dev Tunnels security](https://learn.microsoft.com/en-us/azure/developer/dev-tunnels/security) and [Vite allowed hosts](https://vite.dev/config/server-options.html#server-allowedhosts).

### Verification with fictional data

1. Open /patient and /workspace in separate browser profiles. Continue through the Microsoft landing page only for the expected tunnel. The /api/health endpoint should return JSON with ready status. A gateway failure before JSON warrants checking the forwarding port and both local listeners.
2. With the nurse screen closed, use **I need help now**. The patient browser opens a signed HttpOnly check-in session, then sends an empty JSON object to POST /api/check-in/emergency. Expect a saved reference and pending delivery. Rejecting the cookie must prevent submission.
3. A repeat submission from the same session returns the same open reference. The patient open key is a 64-character SHA-256 digest. A prefixed digest exceeded PostgreSQL varchar(64), which SQLite did not enforce. Existing open SQLite rows are found by requester digest. The nurse flow uses a separate unique request UUID and requires nurse authentication.
4. Sign in as a nurse. The rendered board posts a receipt to /api/emergency/requests/{reference}/received. Only a nurse can send this receipt. A read-only observer, a lost feed response or an omitted record must not signal delivery. The patient polls for the stored timestamp. Acknowledgement remains a separate nurse action.
5. Raise a separate fictional emergency from the nurse header and check its reference on the board. Neither emergency path needs a paid AI API. Do not send test alerts to a live clinical queue.

The existing patient rate limit uses the API client address. Multiple browsers behind a shared proxy can share this limit. A 429 is a failed submission and must never appear as a successful request. A 401 on the patient POST warrants checking the check-in cookie. A 403 warrants checking the origin and role. A 422 indicates invalid input. Do not record cookies, credentials or patient details in troubleshooting logs.

