# culturesafeops-ai

ATW306 Topic H: CultureSafeOps AI. Evidence-backed accessibility and cultural-safety review with a human reviewer gate (student project).

> **This role is simulated; outputs are not community-approved.**

## What you need

- Node (current LTS release)
- Python 3.11 or newer

## Run it locally

Use two terminals, both starting from the repo root.

**Backend** (http://localhost:8000):

```sh
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

**Frontend** (http://localhost:3000):

```sh
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The page should say "Backend status: connected". To use a different backend address, copy `frontend/.env.example` to `frontend/.env.local` and edit it.

## Run the tests

```sh
cd backend
source .venv/bin/activate
pytest
```

Check the frontend with `npm run lint` and `npm run build` from `frontend/`.
