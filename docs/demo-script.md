# CultureSafeOps AI demo script

> **This role is simulated; outputs are not community-approved.**

A shared run sheet for each team member's 13 to 15 minute demo video (A3, due Wed 2 Dec, 11:55pm). Follow the same order so every video shows the required parts, and fill in the section marked as yours.

Drafted 9 Nov 2026 and checked against the final build on 1 Dec 2026: the commands, file names and screen names all match.

## What every video must show

From the Trello card "[Team] Each member records their own demo video":

- The disclaimer, on screen and spoken
- Uploading a document
- Findings with their cited sources
- The blocked path: a finding without a valid citation is stopped
- A reviewer decision: approve, edit and reject
- The audit log

## Before you record

### Start everything

From the repo root, each in its own terminal. On Windows, activate the virtual environment with `.venv\Scripts\activate` instead.

```sh
docker compose up -d

cd backend
source .venv/bin/activate
python -m app.data.criteria   # loads Chroma; only the baseline comparison needs it
uvicorn app.main:app

cd frontend
npm run build
npm run start
```

- Open the Ollama app, or set `LLM_PROVIDER=anthropic` in `backend/.env` if your laptop is too slow for the local model.
- Open http://localhost:3000 and check it says "Backend status: connected".
- Do one practice upload first. The first review after starting loads the model and is slower.

### Set up the screen

- Browser window about 1280 × 800, zoomed so text is readable in the video.
- Turn on Do Not Disturb, close other tabs, and hide anything personal.
- Have `backend/eval/synthetic/service_access_policy.pdf` ready to upload. It is short, so the live review takes about a minute.
- Upload `discharge_information_sheet.pdf` before recording, so you have a finished review to show if the live one is slow.
- Use only the synthetic documents. Never upload a real document or anything with real patient information.

**If the live review is too slow or fails:** cut to the review you prepared earlier and say so: "This review ran before recording, because a local model takes about a minute per part." Don't present a slow moment as instant.

## Run sheet

About 14 minutes in total. Times are a guide. The spoken lines are a starting point; say them in your own words.

### 0:00–1:00 Introduction and disclaimer

**Show:** the app's home page with the banner visible.

> "I'm [name], and in our team I worked on [your role]. This is CultureSafeOps AI, a student prototype for ATW306."
>
> "Before anything else: this role is simulated, and the outputs are not community-approved. The reviewer in this demo is simulated, and the criteria are placeholders quoted from published sources."

### 1:00–2:30 The problem and the stakeholder

**Show:** a slide or the README.

> "Our stakeholder is illustrative: a Director, Safety and Quality at a South Australian Local Health Network. There is no real client."
>
> "Patient-facing forms and policies are often hard to read: unexplained medical terms, abbreviations, long sentences. Our tool screens them against accessibility and plain-language criteria, cites the evidence for each suggestion, and a person decides every outcome."

### 2:30–4:00 How it works

**Show:** the architecture diagram from the report.

> "The frontend is Next.js and the backend is FastAPI. A LangGraph flow runs two agents. The Recommendation agent proposes changes and quotes the text it is about, and the Critic agent gives a verdict on each one. Then a citation check written in plain code, not an LLM, blocks anything whose criterion isn't in the library or whose quote isn't in the document. Everything else waits until a person decides."
>
> "MongoDB stores documents, findings and every decision. The agents get the whole criteria library, all 23 criteria, in their prompt. Chroma is used only by a simpler single-prompt version we built to compare against. Each laptop chooses its LLM with one setting: a local Ollama model by default, or the Claude API on laptops that can't run it."

### 4:00–5:00 The criteria library

**Show:** `backend/app/data/criteria.json`, scrolling past a few entries.

> "The library has 23 criteria, quoted word for word from WCAG 2.2 and the Australian Government Style Manual. Each one is labelled PLACEHOLDER with its source. We did not write any cultural-safety criteria ourselves; in a real deployment, Aboriginal reviewers would own this library."

### 5:00–7:30 Upload and findings

**Show:** upload `service_access_policy.pdf`. Let the progress bar count up. Open the findings page.

> "This is a synthetic policy we wrote with problems seeded on purpose. The progress bar shows how many parts have been checked."
>
> "Each finding shows the passage, the suggested change, the criterion and its published source, and the Critic agent's verdict. These are suggestions, not advice, and the document itself is never changed."

Point out one good finding, such as "click here" against WCAG 2.4.4, and one weak one if there is one.

### 7:30–9:30 The reviewer decides

**Show:** open "Review findings". Try a decision without a name, then enter a fictional name. Approve one, edit one, reject one.

> "The reviewer has to give a name before deciding. I'll approve this one, edit the wording of this one, and reject this one because it doesn't help the reader."
>
> "A decision is final: the backend refuses a second decision on the same finding, so a decision can't be quietly overwritten."

### 9:30–11:00 The blocked path

**Show:** a terminal running the citation check tests, then the audit log.

```sh
cd backend
pytest tests/test_citation.py -v
```

> "The model doesn't always produce an invalid citation on demand, so here are the citation check's 18 tests: a valid citation passes; a missing criterion, a changed word or an invented quote is blocked."
>
> "Blocked findings never reach the reviewer, but they are recorded."

If the audit log has a real blocked entry, show it here: it is highlighted, labelled "Blocked (never shown to the reviewer)" and gives the reason.

### 11:00–12:00 The audit log

**Show:** "Audit log for this document", then "Download as CSV" and open the file.

> "Every status a finding reaches is recorded with a time: proposed, approved, edited, rejected or blocked. An edit keeps the original wording as well as the reviewer's. This is the traceable record the Director, Safety and Quality would need. The export starts with the same disclaimer."

### 12:00–13:00 How well it works

**Show:** the baseline comparison table at the end of `backend/eval/synthetic/README.md`, or the results table in the report.

> "On three synthetic documents with 25 seeded problems, the local model found 14 to 19 per run, and Claude found 22 to 23. A fresh run on the final code found 24. We also compared it with a simpler single-prompt version. It found 16 to 17 with Claude and 8 to 9 with the local model. It was cheaper and faster but missed more."
>
> "Runs vary, and the local model also flagged things outside our answer key. The Critic agent agreed with almost every finding, so the human reviewer is doing the real filtering."

### 13:00–14:30 Your contribution and reflection (yours to write)

- Which Trello cards and pull requests you worked on.
- One piece of code you can explain, shown on screen.
- One thing that went wrong and what you learned.
- What you would do next (future work from the report, such as OCR or more agents).

> "To finish: this is a prototype that supports a reviewer and does not replace Aboriginal-led review. This role is simulated, and the outputs are not community-approved."

## What to say and what to avoid

| Say | Avoid |
|---|---|
| "suggestion" or "finding" | "culturally safe", "approved" or "validated" for the tool's output |
| "placeholder criteria quoted from published sources" | Any claim of community engagement or consultation |
| "simulated reviewer" | Any claim of time or money saved; nothing has been measured |
| "synthetic documents we wrote" | "tamper-proof" for the audit log |
| "in our tests" before any number | Calling the findings "advice" |

## After recording

- Watch it back once with sound. Check the disclaimer is visible and spoken.
- Check the length is 13 to 15 minutes and export as MP4.
- Stop the services: `docker compose stop`, and quit Ollama.
- Leave a day of slack before 2 Dec, in case something needs re-recording.
