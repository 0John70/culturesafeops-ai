# Synthetic test documents (starter versions)

Three short documents written for testing, with problems seeded on purpose. They are not
real documents and contain no real patient information. Example Health Service is a
made-up name, and the phone number is not real.

STARTER VERSIONS: a teammate should read each document and the answer key, and agree or
change them, before the A2 results are reported.

| Document | Seeded problems | What is seeded |
|---|---|---|
| `discharge_information_sheet` | 8 | Medical terms, abbreviations, a double negative, a very long sentence, colour and position, link text, a vague heading |
| `consent_form` | 9 | Abbreviated form labels, medical terms, passive voice, colour-only required fields, position-only instruction, a double negative in the signed statement |
| `service_access_policy` | 8 | A very long sentence, jargon, an abbreviation, wordy phrases, colour-only directions, link text, a vague heading |

Each document also has plain sentences with no problem, such as "Keep the dressing dry when
you shower.", so findings on them show the agents flagging things they should not.

## Files

- `*.txt`: the document text. Edit these, not the PDFs.
- `*.pdf`: made from the text files. Run `python -m eval.synthetic.make_pdfs` from `backend/`
  after any edit. It needs no extra packages and works on any computer.
- `answer_key.json`: one entry per seeded problem, with the exact sentence and every
  criterion that would reasonably cover it.

## Running the comparison

From `backend/`, once per provider, at least twice each because results vary:

    LLM_PROVIDER=ollama python -m app.agents.evaluate eval/synthetic/*.pdf --answer-key eval/synthetic/answer_key.json --out ollama_run1.json

A seeded problem counts as found when a finding passes the citation check, quotes words
from that sentence and cites one of its listed criteria. Findings that match nothing in the
key still need a person to judge them.

## Results (gemma4:e2b on an M5 Mac with 16 GB, 9 November 2026)

### Before: at most 5 findings per chunk, headings joined to the next sentence

| Run | Seeded problems found | Right place, any criterion | Findings not in the key | Critic said supported | Time |
|---|---|---|---|---|---|
| 1 | 14 of 25 | 16 of 25 | 5 | 20 of 22 | 135 s |
| 2 | 11 of 25 | 14 of 25 | 8 | 19 of 20 | 125 s |

What these showed:
- The consent form is one chunk with 9 seeded problems, but the agent returns at most 5
  per chunk (`MAX_ISSUES`), so it can never find more than 5 there. It found 3 both times.
- Colour and position problems ("marked in red", "below the line", "green line") were
  missed in both runs.
- Headings have no full stop, so the text extraction joins each heading to the next
  sentence. Some quotes start with a heading word, such as "Risks Risks include...".
- The Critic agreed with almost every finding, as in earlier tests.

### After: at most 10 findings per chunk, headings kept on their own line

| Run | Seeded problems found | Right place, any criterion | Findings not in the key | Critic said supported | Time |
|---|---|---|---|---|---|
| 1 | 19 of 25 | 21 of 25 | 14 | 32 of 33 | 181 s |
| 2 | 13 of 25 | 18 of 25 | 19 | 32 of 36 | 212 s |

What changed:
- More seeded problems found (13 to 19, up from 11 to 14), but also more findings outside
  the key (14 to 19, up from 5 to 8), so the reviewer has more to reject.
- No quote started with a joined heading, such as "Risks Risks include...".
- Runs vary a lot: the service access policy went from 5 of 8 to 2 of 8 between runs.
  Two runs are not enough to compare settings; use at least three.
- Still missed in both runs: the abbreviated form labels (MRN, D.O.B.), and the wordy
  sentences in the policy's referral and cancellation sections.
- Reviews take about 50% longer, because there are more findings to check.
