# Evaluation samples

Synthetic text written for testing. No real patient information.

`sample_discharge_sheet.txt` has four seeded problems, listed in `sample_answer_key.json`.
It is a small example of the evaluation method. The three starter test documents in
`synthetic/` (Trello card "[Test] 3 synthetic test PDFs") are the set for the A2 results.

Make the PDF on a Mac with `cupsfilter sample_discharge_sheet.txt > sample_discharge_sheet.pdf`,
then from `backend/` run, once per provider:

    LLM_PROVIDER=ollama python -m app.agents.evaluate eval/sample_discharge_sheet.pdf --answer-key eval/sample_answer_key.json
    LLM_PROVIDER=anthropic python -m app.agents.evaluate eval/sample_discharge_sheet.pdf --answer-key eval/sample_answer_key.json

A seeded problem counts as found if a finding passes the citation check, cites one of the
listed criteria and quotes words from the listed text. Findings not in the answer key still
need a person to judge whether they are right.
