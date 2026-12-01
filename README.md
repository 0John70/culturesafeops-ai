# culturesafeops-ai

ATW306 Topic H: CultureSafeOps AI. Evidence-backed accessibility and cultural-safety review with a human reviewer gate (student project).

> **This role is simulated; outputs are not community-approved.**

## What you need

- Node (current LTS release)
- Python 3.11 or newer
- Docker Desktop, running (for MongoDB and Chroma)
- One LLM: [Ollama](https://ollama.com) with a model pulled (`ollama pull gemma4:e2b`), or a Claude API key if your laptop cannot run a local model

## Run it locally

Start MongoDB and Chroma from the repo root:

```sh
docker compose up -d
```

Copy `backend/.env.example` to `backend/.env`. `LLM_PROVIDER=ollama` is the default. If a local model is too slow on your laptop, set `LLM_PROVIDER=anthropic` and add the team's Claude API key there instead. Never commit `backend/.env`.

Stop them with `docker compose stop`. Your data is kept. `docker compose down -v` also deletes the data.

Then use two terminals, both starting from the repo root.

**Backend** (http://localhost:8000):

```sh
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.data.criteria
uvicorn app.main:app --reload
```

`python -m app.data.criteria` loads the placeholder criteria library into Chroma. The first run downloads an embedding model of about 80 MB. The library quotes published sources only. It is not community-approved.

**Frontend** (http://localhost:3000):

```sh
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The page should say "Backend status: connected". Upload a PDF there, see its findings, then approve, edit or reject each one. To use a different backend address, copy `frontend/.env.example` to `frontend/.env.local` and edit it.

The audit log is at http://localhost:3000/audit, or for one document via the link on its findings page. It lists every status each finding reached, including blocked findings, and can be downloaded as CSV. The same data is at http://localhost:8000/api/audit.

## Run the tests

```sh
cd backend
source .venv/bin/activate
pytest
```

Tests that need MongoDB or Chroma are skipped, with a message, if `docker compose up -d` has not been run. Check the frontend with `npm run lint` and `npm run build` from `frontend/`.

## Demo

The run sheet for the product demonstration recording is in [`docs/demo-script.md`](docs/demo-script.md).

## Deployment and login

This prototype runs locally only, with the steps above. There is no hosted version. It has no login: reviewer accounts and roles are future work, so the reviewer types a fictional name before deciding.

## Accessibility of this interface

The WCAG 2.2 AA self-audit, with its method, results and what it does not cover, is in [`docs/wcag-audit.md`](docs/wcag-audit.md).
