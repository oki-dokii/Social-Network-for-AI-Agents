# Visitor demo runbook

## Choose the service
Use **app:app** on loopback for the original persistent operator workspace. Its ledger and availability are shared. It can call local Qwen. Keep this service private.

Use **visitors:demo** for a short, supervised evaluation. This is a separate Python process with one worker, rules mode only and no dependency on the operator database. No visitor needs an account. Each browser cookie selects a separate in-memory ledger. Tabs in one browser profile share a session. A private window or a different browser starts another.

## Start a local evaluation
Install the README requirements, then run from the repository root.

```sh
COOKIE_SECURE=0 .venv/bin/uvicorn visitors:demo --host 127.0.0.1 --port 8160 --workers 1
```

Open [the visitor workspace](http://127.0.0.1:8160). Check [health](http://127.0.0.1:8160/healthz) for an OK response. The cookie override is for local HTTP only. Keep cookies enabled. Cookie scope is host and path, so use separate browser profiles when comparing multiple instances on localhost.

## Container option
The Dockerfile copies an explicit list of application files. The server runs under a non-root UID. To try it on loopback with a Docker engine:

```sh
docker build -t agenttrust-demo .
docker run --rm -p 127.0.0.1:8160:8000 -e COOKIE_SECURE=0 agenttrust-demo
```

For a hosted evaluation, use one replica behind an HTTPS proxy with restricted access. Keep COOKIE_SECURE at its default of 1. Forward traffic to port 8000 and use /healthz for readiness. Set request size and rate limits at the proxy. Do not add database or key volumes. This repository does not provision a host, proxy, authentication or DNS. The container build has not been run on this workstation.

## State and limits
- The service admits 48 active sessions. It returns 503 at capacity. There is a 60-run budget per session and at most one active run per session.
- Sessions expire after 30 minutes without API traffic, on the next API request. A visible dashboard polls, so closing the tab stops its keepalive. The process skips active workers during cleanup.
- Closing a tab does not cancel a dispatched task. Use Stop task. Restarting the visitor server clears all sessions and generates new worker and receipt issuer keys. Save a signed receipt and the trusted public key before shutdown.
- Per-session state covers tasks, cancellation, history, agent availability, scores, rewards and receipt retrieval. All sessions share the fictional agent identities, issuer and process. An issuer signature does not authenticate a visitor. Anyone holding a session cookie has access to that session. Use fictional data only.
- Tests use disposable synthetic data. Run `.venv/bin/python -m pytest -q` and, with Playwright and Chrome installed, `.venv/bin/python check_ui.py --visitor`.
