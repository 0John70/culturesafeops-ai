# CultureSafeOps AI product demo script

> **This role is simulated; outputs are not community-approved.**

A run sheet for the **separate product demonstration** in A3 (due Wed 2 Dec, 11:55pm NSW time). The final requirements email asks for two recordings:

1. The **10-minute team presentation**: recorded on Microsoft Teams in one unedited take, with all four members speaking. It follows the slides, and its speaker notes are in the PowerPoint file.
2. The **product demonstration** (this sheet): one team member represents the team and shows the working system and how it is built. The email does not set a length for it, and this sheet runs about 14 minutes. Teams is fine for recording it; the email only requires Teams for the team presentation.

File and function names below were checked against the code on 1 Dec 2026 (commit `ea4a4db`). Run the whole sheet once before you record.

## What the demo must cover

From the tutor's final requirements, and where this sheet covers each part:

| The tutor asked for | Section |
|---|---|
| Product walkthrough, overall user flow, main functions and final outcome | 2 |
| How the application works, system architecture and how the components connect | 3 |
| Front-end, back-end and database structure | 4, 5, 7 |
| APIs, AI and agent components | 5, 6 |
| Key parts of the coding | 4, 5, 6 |
| Important technical design decisions | 6 |
| Testing, validation and error handling | 8 |
| Limitations and unfinished features | 9 |

The disclaimer must be on screen and spoken at the start and the end.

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

- Open the Ollama app, or set `LLM_PROVIDER=anthropic` in `backend/.env` if your laptop is too slow for the local model. Say which one you used.
- **Never open `backend/.env` on screen.** It holds the API key. Show `backend/.env.example` instead.
- Open http://localhost:3000 and check it says "Backend status: connected".
- Do one practice upload first. The first review after starting loads the model and is slower.

### Set up the screen

- Browser window about 1280 × 800, zoomed so text is readable in the video. Use a large font in the code editor and terminal.
- Turn on Do Not Disturb, close other tabs and apps, and hide anything personal.
- Have these ready in separate tabs or windows: the app (http://localhost:3000), the API docs (http://localhost:8000/docs), the code editor with the repo open, and a terminal in `backend/`.
- Have `backend/eval/synthetic/service_access_policy.pdf` ready to upload. It is short, so the live review takes about a minute.
- Upload `discharge_information_sheet.pdf` before recording, so you have a finished review to show if the live one is slow.
- Use only the synthetic documents. Never upload a real document or anything with real patient information.
- Have the component diagram ready (Figure 1 in the report, or slide 4 of the presentation).

**If the live review is too slow or fails:** cut to the review you prepared earlier and say so: "This review ran before recording, because a local model takes about a minute per part." Don't present a slow moment as instant.

## Run sheet

About 14 minutes in total. Times are a guide. The spoken lines are a starting point; say them in your own words. Say "in our tests" before any number.

### 1. 0:00–0:45 Introduction and disclaimer

**Show:** the app's home page with the banner visible.

> "I'm John Kinga. This is the product demonstration for CultureSafeOps AI, our ATW306 student prototype. It is separate from our team presentation, so I'll show the working system and then how it is built."
>
> "Before anything else: this role is simulated, and the outputs are not community-approved. The reviewer in this demo is simulated, and the criteria are placeholders quoted from published sources."

### 2. 0:45–4:45 Product walkthrough and user flow

**Show:** upload `service_access_policy.pdf`. Let the progress bar count up. Open the findings page, then "Review findings". Then the audit log.

> "The flow has five steps: upload a PDF, the agents check it, a reviewer decides each finding, and every decision goes into an audit log. This is a synthetic policy we wrote with problems seeded on purpose."

**Upload and progress.** Point out that the page says how many parts have been checked.

**Findings.** Open one finding and point to each field.

> "Each finding shows the passage, the suggested change, the criterion and its published source, and the Critic agent's verdict. These are suggestions, not advice, and the document itself is never changed."

Point out one good finding, such as "click here" against WCAG 2.4.4, and one weak one if there is one.

**Reviewer decides.** Try a decision without a name, to show the error, then enter a fictional name. Approve one, edit one, reject one.

> "The reviewer has to give a name before deciding. I'll approve this one, edit the wording of this one, and reject this one because it doesn't help the reader. A decision is final: the backend refuses a second decision on the same finding."

**Audit log.** Open "Audit log for this document", then "Download as CSV" and open the file.

> "Every status a finding reaches is recorded with a time: proposed, approved, edited, rejected or blocked. An edit keeps the original wording as well as the reviewer's. This is the traceable record the Director, Safety and Quality would need. The export starts with the same disclaimer."

**Outcome.** One sentence to close the section:

> "The result is a working prototype that finds candidate problems quickly and leaves every decision to a person."

### 3. 4:45–6:00 Architecture and how the parts connect

**Show:** the component diagram, then `docker-compose.yml`, then the running terminals.

> "There are four running parts. A Next.js frontend on port 3000. A FastAPI backend on port 8000. MongoDB on 27017, which stores documents, findings, decisions and the audit trail. And Chroma on 8001, which holds the criteria library for the baseline we compared against. MongoDB and Chroma start with one command, `docker compose up -d`, and listen only on this machine."
>
> "The browser calls the backend as JSON over HTTP. The backend runs the agents, and every language-model call goes through one provider layer."

### 4. 6:00–7:00 Front end

**Show:** `frontend/lib/api.ts`, then `frontend/app/components/UploadForm.tsx`, then `ReviewDashboard.tsx`.

> "The frontend is Next.js 16 with React and TypeScript. It has four pages: upload, findings, review and the audit log."
>
> "`lib/api.ts` is the only place the browser talks to the backend. One `request()` function turns any failure into a plain message. Notice the `Finding` type has no blocked status, so the frontend cannot show a blocked finding as advice."
>
> "In `UploadForm.tsx` the review is one long request, so a timer polls the progress endpoint every two seconds to move the progress bar. In `ReviewDashboard.tsx` the reviewer's name is required before any decision, and focus moves to a status message after each decision. We built the interface to WCAG 2.2 AA and audited it ourselves."

### 5. 7:00–8:15 Back end and API

**Show:** http://localhost:8000/docs, then `backend/app/main.py`, then `backend/app/data/documents.py`.

> "The backend is FastAPI in Python 3.12. FastAPI generates this documentation page from the code, so it always matches. There are eight endpoints: health, upload a document, get a document, run the review, check progress, list findings, submit a decision and read the audit log."
>
> "Validation lives next to the endpoints. `Decision` in `main.py` only accepts approve, edit or reject, and strips the reviewer's name so a blank name is refused. Uploads over 10 MB get a 413."
>
> "`documents.py` reads the PDF with pypdf. It rejects files that are not PDFs, password-protected, damaged or scanned, with a message written for the person uploading. Then it splits the text into chunks of up to 1,000 characters, keeping sentences whole and headings on their own line, so a quote usually sits inside one chunk. The original file is not kept, and is never changed."

### 6. 8:15–10:30 Agents and key design decisions

**Show:** `backend/app/data/criteria.json` (scroll past a few entries), then `agents.py`, `graph.py`, `citation.py`, `review_flow.py` and `llm.py`.

> "The criteria library has 23 criteria, quoted word for word from WCAG 2.2 and the Australian Government Style Manual. Each is labelled PLACEHOLDER with its source. We wrote no cultural-safety criteria ourselves; in real use, Aboriginal reviewers would own this library."
>
> "In `agents.py` the Recommendation agent gets the whole library in its prompt and returns up to ten problems per chunk. The reply format only allows criterion ids from the library, and the document text is treated as data, never as instructions. The Critic agent then gives a verdict. It cannot approve anything."
>
> "`graph.py` is the LangGraph flow: recommend, then critic, then the citation check, then `interrupt()` to pause for the reviewer, then resume with their decision. A failed citation goes down the block path instead."
>
> "`citation.py` is plain code, not an LLM. A finding is valid only if its criterion is in the library and its quote appears word for word in the document. It returns one of three reasons when it fails: criterion not in library, empty quote, or quote not in source."
>
> "`review_flow.py` runs each finding as its own LangGraph thread, with the finding id as the thread id. The checkpointer is MongoDB, so a paused review survives a backend restart."

**Design decisions to say out loud:**

1. **The citation check is code, not an LLM**, so a model cannot argue its way past the rule.
2. **The whole library goes in the prompt, not retrieval.** In testing, Chroma never returned the right criterion for 7 of the 25 seeded problems, and with only 23 criteria the full library costs little.
3. **One provider layer, `llm.py`.** `LLM_PROVIDER` picks Ollama (the default), the Claude API or a fake model for tests. The local model is the default because these are health documents and privacy matters.
4. **Paused reviews are stored in MongoDB**, so a restart loses nothing.
5. **The audit log is append-only in code**: its entry id is the finding id plus the status, so a step that re-runs keeps the original entry. Be exact: that is a rule of our code, not tamper-proofing.
6. **Blocked findings are hidden at the query level**, in `list_reviewable_findings`, so no screen can show one as advice.

### 7. 10:30–11:15 Database structure

**Show:** a terminal in the repo root.

```sh
docker compose exec mongodb mongosh culturesafeops --quiet --eval 'printjson(db.getCollectionNames())'
docker compose exec mongodb mongosh culturesafeops --quiet --eval 'printjson(db.findings.findOne())'
```

> "MongoDB holds four collections of our own: `documents` with the extracted chunks, `findings` with each finding's latest state, `audit_log` with one entry per status a finding reached, and `chunk_reviews`, which saves the Recommendation agent's answer for each chunk so running a review again does not ask the model again. LangGraph adds its own checkpoint collections for paused reviews."
>
> "A finding holds its document, criterion, quoted passage, proposed change, the Critic's verdict, status, reviewer and a timestamp. The status is one of blocked, pending, approved, edited or rejected."

### 8. 11:15–13:00 Testing, validation and error handling

**Show:** a terminal in `backend/` for the tests.

```sh
pytest -q
pytest tests/test_citation.py -v
pytest tests/test_graph.py tests/test_api.py -v -k "blocked"
```

> "There are 147 automated tests, and they all passed on the final code. They use a fake language model, so they are fast and repeatable, and they show the code behaves as designed, not that the model is accurate."
>
> "The model doesn't always produce an invalid citation on demand, and none of our evaluation runs blocked a finding. So the blocked path is shown here by tests. These are the citation check's 18 cases: a valid citation passes; a missing criterion, a changed word, a changed capital, a part of a word, an invented ending, or an empty quote is blocked. And these tests show a blocked finding never reaches the reviewer but stays in the audit log."

If the full suite is slow, show its finished output from a run before recording and say so.

**Show error handling live.** From the repo root, upload something that is not a PDF:

```sh
curl -s -w '\nHTTP %{http_code}\n' -F "file=@backend/eval/synthetic/consent_form.txt" http://localhost:8000/api/documents
```

> "A file that is not a PDF is refused with a clear message and a 422. A second decision on the same finding gets a 409. If the database is down, the API answers 503 with a plain message. If the language model is not running, it also answers 503 and says how to fix it, and findings already checked are kept, so running the review again carries on. Anything unexpected is logged and returns a JSON error the browser can read. Each of these has a test, for example `test_second_decision_is_refused` and `test_review_gives_a_clear_503_when_the_llm_is_unavailable`."

Also mention the frontend checks: the file size limit and the reviewer's name are checked in the browser first, and the backend repeats the checks.

### 9. 13:00–13:45 Limitations and unfinished features

**Show:** the "Future work" part of the report, or slide 11.

> "What it does not do matters as much. A clean result is not a statement that a document is accessible or culturally safe. In our tests the agents missed between 2 and 11 of 25 seeded problems, depending on the model, and the Critic agent agreed with almost every finding, so the citation check and the human reviewer are the real safeguards. Our results come from a small synthetic set with an answer key written by one person."
>
> "Unfinished, on purpose: scanned documents and OCR, separate Accessibility and Language agents, reviewer accounts and roles, OpenTelemetry, and integration with health systems. We also did not do a screen-reader check with VoiceOver or test with real users. There is no login: reviewer accounts and roles are future work. An online copy is linked in our submission; this demo runs from my own laptop."

### 10. 13:45–14:15 Close

**Show:** the app's home page with the banner.

> "To finish: this is a prototype that supports a reviewer and does not replace Aboriginal-led review. This role is simulated, and the outputs are not community-approved."

## What to say and what to avoid

| Say | Avoid |
|---|---|
| "suggestion" or "finding" | "culturally safe", "approved" or "validated" for the tool's output |
| "placeholder criteria quoted from published sources" | Any claim of community engagement or consultation |
| "simulated reviewer" | Any claim of time or money saved; nothing has been measured |
| "synthetic documents we wrote" | "tamper-proof" for the audit log |
| "in our tests" before any number | Calling the findings "advice" |
| Which model you used for this recording | Opening `backend/.env` or showing an API key |

## After recording

- Watch it back once with sound. Check the disclaimer is visible and spoken at the start and the end, and that no key or personal information is on screen.
- Export as MP4. The brief's pattern is `ATW306LastNameFirstNameAssessment3_video.MP4`; adding `demo`, as in `ATW306KingaJohnAssessment3_demo_video.MP4`, tells it apart from the team presentation recording.
- Stop the services: `docker compose stop`, and quit Ollama.
- Leave slack before the deadline, in case something needs re-recording.
