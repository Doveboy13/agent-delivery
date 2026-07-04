# FDE Agent Streamlit Demo

This is the Streamlit-compatible component split of the FDE Agent V7.6 HTML demo.

## What Changed

- Preserved the original single-file V7.6 demo in `legacy/source-v7-6.html`.
- Split the UI into independent HTML components under `frontend/components/`.
- Moved shared visual rules into `frontend/assets/styles.css`.
- Added `SKILL.md` as the component contract and state/event protocol.
- Added mock data under `data/`.
- Added `app.py` to control state with Streamlit.

## Run Locally

```bash
cd /Users/shin/WORKSPACE/AI-Workbench/THX-OS/output/fde-agent-demo/fde-agent-streamlit-demo-2026-07-04
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.port 9187 --server.address 127.0.0.1 --server.headless true
```

Open:

```text
http://127.0.0.1:9187/
```

## Stop Current Local Server

```bash
kill 27362
```

If the PID has changed:

```bash
lsof -nP -iTCP:9187 -sTCP:LISTEN
```

## Current MVP Boundary

- AI analysis is still simulated by Streamlit state.
- File upload records filenames and can be wired to a parser later.
- Global chat is stateful mock logic and ready to be replaced by `/api/chat`.
- VOC Skill runner is mock logic and ready to be replaced by a real model-backed skill endpoint.
- HTML components do not store credentials or call models directly.

