# Repair Desk · Voice AI simulation

Ten mock appliance visits, three technicians and four standby customers. Text input simulates a phone keypad and conversation. No telephone numbers or real calls are involved.

**Verified run** • Six original visits scheduled, two standby replacements, three held for staff, one cancellation. See [database output](database-run.txt), [all transcripts and eight test scenarios](results.json), [training examples](samples.jsonl) and [one-page integration design](integration.html). Open the HTML locally or print at A4.

## Version 2 · Interactive dashboard

[Try the dashboard](https://anjalikumari990.github.io/repair-desk-voice-agent/) · [44-second walkthrough](https://anjalikumari990.github.io/repair-desk-voice-agent/walkthrough.mp4) · [Original three-minute demo](https://anjalikumari990.github.io/repair-desk-voice-agent/original.mp4)

Select Asha, cancel and run the call to see Pia take the released slot. Reset, select Dev, choose Move and pick 16:00. Click any visit to inspect the recorded response and decision path. Export CSV downloads confirmed visits only. Refresh or reset to start again.

- **Hosted demo** starts with a snapshot exported from Python. It uses browser rules for new calls. No account, server-side model or database is connected to the hosted page.
- **Local dashboard** runs the Python graph on each call. After installation below, run `python dashboard.py` and visit http://127.0.0.1:8765. Use `USE_LLM=1 python dashboard.py` with OPENAI_API_KEY set privately for optional LangChain model calls. The browser holds the working schedule in memory. Use `python dashboard.py --export` to regenerate the original mock data.
- **Voice** uses browser speech recognition and speech synthesis. Use a supported browser with microphone permission, choose English or Hindi, and select Dictate. Say “AC not cooling near City Park” or “फ्रिज ठंडा नहीं है, मंदिर के पास”. Check the transcript and choose an explicit time window. Spoken prompts use the selected language and result summaries are in English. Audio may be processed by the browser vendor. Use only mock data. Type if speech services are unavailable.
- **Decision view** shows the route after each response, with extracted fields and reasons. It is a summary, not a streaming trace. The CLI still handles database persistence. The original submission is available at [ec10179](https://github.com/Anjalikumari990/repair-desk-voice-agent/tree/ec10179).

## Run locally

From the repository root with Python 3.12 and a POSIX shell:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
python -m unittest -v
python demo.py --interactive
```

The batch rewrites results.json. Interactive mode is an isolated console preview. Enter 1, then “Washer leaking, near Park, 09-11” or “फ्रिज ठंडा नहीं है, मंदिर के पास, 09-11”, then an optional question. A blank keypad simulates no answer. For a change, enter 3 and choose a window other than the original 11-13.

## Agent flow

```mermaid
flowchart TD
  A[Load ten reservations] --> B[Calling agent]
  B -->|1 or 3| C[Detail agent]
  B -->|2, wrong key, silence or stop| D[Decision agent]
  C -->|Question| F[Retrieve FAQ and check support]
  F -->|Answer or unknown| D
  C -->|Details or warning| D
  D -->|Available| G[Reserve requested window]
  D -->|Cancel| H[Release window]
  D -->|Urgent, unclear, full or opt-out| I[Hold and queue for staff]
  G --> J[After all calls]
  H --> J
  I --> J
  J --> K[Match released slots to standby list]
  K --> L[Save schedule and audit records]
```

[agent.py](agent.py) defines LangGraph state and conditional edges. The handoff node marks the transcript for staff and the runner records a queryable human flag. There is no staffed inbox in the simulation. [demo.py](demo.py) runs the graph sequentially, then fills vacancies. Unreviewed reservations stay protected. A move releases the original window only after the new one is available. All technicians can service any appliance. Standby customers have already consented to one window each. FIFO applies within matching windows. These assumptions avoid speculative dispatches.

## Language model and FAQ

The reproducible default uses a LangChain prompt, rule-based extraction and Pydantic output parsing. It supports limited Hindi and English phrasing and exact fixed windows. It makes no model calls. For the full LangChain model and retrieval-augmented generation path, set OPENAI_API_KEY in your shell or secret manager, then run:

```sh
USE_LLM=1 python demo.py --interactive
USE_LLM=1 python demo.py --db
```

The second command also needs the database setup below. MODEL overrides gpt-4o-mini. Only use mock text. The model receives the schema and reply through a prompt and returns typed Details. Guard rules run first for opt-outs, changed plans and hazards. The four-entry FAQ uses bilingual keyword retrieval. Inspection costs INR 250, filter cleaning adds INR 150, payment accepts cash or UPI, and hours are 9 am to 6 pm. In live mode the model must return the retrieved fact verbatim or the agent escalates. Offline mode returns a single matching fact directly. Keyword matching can miss paraphrases or misread complex questions. No final repair quote is available.

## Database demo

Use disposable local instances. With Docker Compose:

```sh
docker compose up -d
export DATABASE_URL=postgresql://postgres:mockonly@127.0.0.1:55432/repair
export MONGO_URI=mongodb://127.0.0.1:57017
python demo.py --db
```

Wait for database startup before running Python. Existing servers also work with those two variables changed. Use the same calendar date for Python and PostgreSQL. Stop containers with `docker compose down`.

PostgreSQL ties customers, visits, technicians, waiting list and response history to consistent IDs. Scheduling needs transactions, foreign keys and uniqueness. Each run represents a separate simulated fleet. Within it, UNIQUE(run,day,tech,slot) prevents duplicate fixed windows and the schedule primary key prevents assigning a visit twice. The demo attempts a conflicting insert inside a savepoint. [Schema](schema.sql) · [Tomorrow by technician](schedule.sql) uses a psycopg run parameter.

MongoDB keeps variable-length conversations, optional extracted JSON, human flags and decision reasons together. The ten calls and four standby decisions are stored per batch. The eight separate test scenarios stay in results.json. In mongosh, substitute the run value from results.json:

```js
use repair_demo
db.calls.findOne({run: "RUN_ID", id: 1})
db.calls.find({run: "RUN_ID", human: true}, {_id:0,id:1,action:1,reason:1})
```

The demo writes SQL first and MongoDB second. A failure between them can leave a missing audit record. The integration design adds a transactional outbox, durable webhooks and retry handling. Customer suppression is scoped to the mock run. Production must check it across campaigns.

## Eight independent tests

| # | Input | Observed outcome |
|---|---|---|
|1|7|Invalid key saved, human review|
|2|Silence|No answer saved, hold|
|3|1 then “Actually, I will not be home”|Availability withdrawn, arrange another date|
|4|“Come sometime after lunch, maybe”|Request clarification, no guessed slot|
|5|All three 09-11 windows occupied|Hold original and offer alternatives through staff|
|6|Burning smell|Urgent handoff before normal extraction|
|7|Unknown repair cost|Admit uncertainty and refer to staff|
|8|Do not call me again|Set suppression and review without another call|

Run tests in default offline mode. [test_demo.py](test_demo.py) also checks standby allocation, collision avoidance, FAQ, ten JSONL examples and an intentional timeout.

## Trace exercise

`python traces.py` records [success](success.json) and [failure](failure.json) locally with LangChain callbacks. The latter injects a timeout before the normal exception handler so the graph itself fails. `python demo.py --failure` reproduces the nonzero exit. An ordinary human referral is a successful policy decision.

The sharing script defaults to AWS US. Set LANGSMITH_ENDPOINT to your regional API URL for other regions. For hosted LangSmith links, set LANGSMITH_API_KEY privately and run `python traces.py --share`. This explicitly uploads and publicly shares two mock runs in repair-demo and writes trace-links.json. Verify the two links before submission. Local JSON is not a hosted trace. For private batch tracing set LANGSMITH_TRACING=true and LANGSMITH_PROJECT=repair-demo. Never commit keys.

## Review guide

Start with the transcript for visit 1, then follow visit 6 moving from 11-13 to 16-18. Show the released capacity, SQL constraint and MongoDB queue. Compare the unknown quote with a known fee. Explain the difference between an injected failure and a deliberate handoff. Finish with the integration page and the limits of offline extraction.

## Reproduce the terminal video

The captioned video replays captured terminal output with edited timing. It uses offline extraction. Run the two interactive calls first, then use the database setup above and run the following commands from the same shell. The review helper reads results.json for the latest run ID. Running the offline batch again will replace that ID, so run the database batch immediately before these queries.

```sh
python demo.py --db > run.log && grep Duplicate run.log
python review.py roster
cat schedule.sql
python review.py schedule
grep UNIQUE schema.sql
python review.py document
grep 'calls.find(' review.py
python review.py queue
python review.py cases
python -m unittest -v
```
