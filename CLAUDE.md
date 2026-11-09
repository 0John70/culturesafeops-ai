# CultureSafeOps AI

Student project for Torrens ATW306 (Topic H). A web tool that screens patient-facing forms and policy documents (selectable-text PDFs) against a placeholder accessibility and cultural-safety criteria library. It proposes changes with cited evidence, and a human reviewer decides every outcome. The stakeholder is illustrative (a Director, Safety and Quality at a South Australian Local Health Network). There is no real client and no real deployment.

## Rules that must never be broken

- Show this disclaimer in the UI, the README and the demo: "This role is simulated; outputs are not community-approved."
- Use only synthetic or public documents. Never put real patient data or personal information in the repo, tests or prompts.
- Never commit secrets. API keys live in `.env` (gitignored). Keep a `.env.example` with fake values.
- A recommendation is never shown as advice unless it has a valid citation. The citation check is plain code, not an LLM: the cited criterion ID must exist in the library and the quoted passage must appear in the source. A failed check sets status `blocked`, and the finding is logged and hidden.
- The human reviewer approves, edits or rejects every finding. Never change source documents automatically.
- Do not invent cultural-safety criteria. The placeholder library uses only published sources (WCAG 2.2, plain-language guidance, public standards), each labelled PLACEHOLDER with its source.
- Do not claim community engagement, cultural-safety approval or measured savings anywhere in code, UI text or docs.

## Scope (MVP only)

In scope: upload a selectable-text PDF; extract and chunk text; retrieve criteria from Chroma; Recommendation agent proposes a change and cites a passage; Critic agent plus citation check; reviewer approve/edit/reject; audit trail of every decision and blocked finding with a timestamp.

Out of scope (future work): OCR and Document AI, separate Accessibility and Language agents, authentication and roles, OpenTelemetry, health-system integrations, real patient documents. If asked to add one of these, say it is out of scope and ask first. No new features after the feature freeze on Sun 22 Nov.

## Stack

- `frontend/`: Next.js
- `backend/`: Python, FastAPI
- Agent graph: LangGraph (Recommendation node, then Critic node, then `interrupt()` for human review, then resume with the decision). Fallback if this fails: a single-prompt RAG baseline.
- Criteria library: Chroma vector store
- Findings, statuses and decisions: MongoDB
- LLM provider: chosen per laptop with `LLM_PROVIDER` in `backend/.env`: `ollama` (default, runs locally), `anthropic` (the Claude API, for laptops that cannot run a local model) or `fake` (tests; canned answers). All three sit behind `backend/app/agents/llm.py`. Do not hard-code a provider, model or key anywhere else.

A finding record holds: id, document id, criterion id, quoted source passage, proposed change, critic verdict, status (`blocked`, `pending`, `approved`, `edited`, `rejected`), reviewer, timestamp.

## How we work

- Tasks live on the Trello board "Atw". Put the card name in every commit message and PR title.
- Work on a branch (`feat/<short-name>`). Never push to `main`. Every PR needs one human reviewer who is not the author.
- The PR description says what changed and why, in plain language. Each teammate records their own demo video and must be able to explain the code they merge, so keep code simple and add comments where the logic is not obvious.
- Add unit tests for the citation check (valid citation, missing criterion, altered quote) and for the blocked path.
- Our own UI should meet WCAG 2.2 AA: labelled form fields, sufficient contrast, keyboard operation, sensible headings.
- Do not add a dependency without saying why. Prefer free or open-source tools.
- This project acknowledges AI use. Keep the co-author line on commits made with Claude Code.

## Commands

MongoDB and Chroma, from the repo root (needs Docker running):

- Start: `docker compose up -d`
- Stop, keeping data: `docker compose stop`

Backend, from `backend/`:

- Install: `python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`
- Load criteria into Chroma: `python -m app.data.criteria`
- Check criteria wording against the published pages (needs internet): `python -m app.data.verify_criteria`
- Run: `uvicorn app.main:app --reload` (http://localhost:8000)
- Test: `pytest` (tests that need MongoDB or Chroma are skipped if they are not running; tests always use the fake LLM)
- Compare LLM providers: `python -m app.agents.evaluate <pdfs> --answer-key <file>` (see `backend/eval/README.md`)

Frontend, from `frontend/`:

- Install: `npm install`
- Run: `npm run dev` (http://localhost:3000)
- Check: `npm run lint` and `npm run build`

## Key dates (2026)

Prototype ready Sun 8 Nov. A2 progress report due Sun 15 Nov. Feature freeze Sun 22 Nov. A3 final report, slides, videos and code due Wed 2 Dec.
