# RideNest Voice Desk — AI Ride-Support Voice Agent

Capstone project (Team 04, SRM Institute of Science and Technology, November 2026).

RideNest is a fictional ride-hailing service whose riders phone a support desk to dispute a fare, report a lost item or complain about a driver. This repository contains the exported voice agent, built in **Google CX Agent Studio** with Gemini, together with its tools, guardrails and evaluation suite.

![Architecture](figures/architecture.png)

## What it does

- **3 agents:** a root voice desk that greets and verifies callers, a Ride Support sub-agent that handles the request, and a Crisis Handoff safety agent.
- **7 deterministic Python tools:** `verify_caller`, `record_intent`, `lookup_ride`, `check_trip_log`, `calculate_adjustment`, `build_handoff`, `get_ride_day_advisory`, plus an **OpenAPI toolset** for the Open-Meteo weather API.
- **6 guardrails:** card and Aadhaar input filter, crisis keyword filter, crisis semantic LLM policy, driver privacy and verified-output policy, and the default prompt and safety guardrails.
- **3 callbacks** and **12 session variables** carry state between turns and agents.

Financial quotes and core policy checks live in Python; the managed agent instructions and guardrails orchestrate routing. This covers three-factor caller verification with retries, date-based fleet eligibility, trip-log checks, the 24 / 72 / 168-hour credit and pickup-fee tiers with half-up rounding, duplicate-credit protection, and transfer tagging. Results are therefore deterministic and testable.

## Requirements and testing

- 11 user stories, 49 edge cases and 41 test-data rows, written before the build.
- **17 evaluation tests** (11 golden, 6 scenario) in `agent/Team04_RideNest_Voice_Desk/evaluations/`, run on 5 saved versions.

| Version | Result |
|---|---|
| First build | 4 / 17 passed (24%) |
| Final build (V5) | 16 / 17 in a single run, **48 / 51 (94%) over 3 repeated runs** |

![Pass rates](figures/pass_rates.png)

Failure analysis separated wrong tests from real agent bugs. The most important bug: a caller in crisis heard "I'm connecting you with a person now" but was never transferred. V5 fixes this with a guardrail that hands the call to the dedicated crisis agent.

## Repository layout

```
agent/Team04_RideNest_Voice_Desk/
  agents/        root agent, Ride Support sub-agent, Crisis Handoff agent (instructions + callbacks)
  tools/         7 Python tools, each with its function and a tool-fake config for stable tests
  guardrails/    6 guardrail definitions
  evaluations/   17 golden and scenario tests
figures/         architecture, pass rates and CX Agent Studio screenshots
```

To run the original voice agent, use the existing Google CX Agent Studio project or import the export if supported by your Studio environment. A Google Cloud account and the appropriate project permissions are required.

## Team roles

| Area | Responsibilities |
|---|---|
| Tools and data (Akshansh Sharma) | Python tools, mock riders and rides, OpenAPI toolset, callbacks, evaluation runs |
| Requirements and agent design | User stories, edge cases, test data, agent instructions, variables |
| Safety | Guardrails, crisis agent, guardrail tests |
| Evaluation and voice | Evaluation suite, failure analysis, spoken calls, report |

All riders, rides and money amounts are fictional.


## Local browser walkthrough (no API key)

From the repository root, run:

```powershell
python demo/server.py
```

If `python` is not your installed command, use `py -3 demo/server.py`. Open **http://127.0.0.1:8002**. Python 3.10+ and a modern browser are sufficient; no package installation, microphone or cloud key is required. Enable **Speak agent responses** if browser text-to-speech is available.

### Interview sequence

1. Select **Fare dispute · ₹500 cap**. Verify RN4001 (2000-04-12, phone last four 4101), choose fare, look up R401 and confirm the returned readback. The tools calculate a ₹500 academic quote (₹900 − ₹200 = ₹700 excess, capped at ₹500) and construct a simulated fleet handoff.
2. Start a new call for the exact 24h, 72h or 168h scenarios. Explain ₹100, ₹50 and human escalation respectively. R415 demonstrates half-up rounding of ₹50.50 to ₹51.
3. Try **Missing trip distance** (R409): no fare quote; human handoff. **Previously credited ride** (R413) returns ₹0. **Lost item** with R409 skips trip-log checks and quotes no fee when unrecovered.
4. Use **Blocked rider** or **Ride belongs to another rider** to show identity and ownership checks. Use the dedicated guardrail buttons to demonstrate refusal, restricted input and safety-first simulated handoff.

The right-hand panel displays real tool outputs and session variables; verification credentials are redacted from trace arguments. The test clock is intentionally fixed to 10 November 2026 at 09:00 to reproduce the original fixtures. The browser executes a deterministic local orchestration of six exported Python tools through the standard-library HTTP server. It is **not** the live Gemini voice agent, ASR, managed callbacks, semantic safety evaluator or real telephone transfer. The seventh weather tool is preserved in the export but not called by the local demo. Browser speech synthesis is optional, not Gemini audio. Money and handoffs are simulations; use only fictional data. Do not expose the local server publicly.

### Rehearse the actual voice agent

If your existing Google CX Agent Studio project is accessible, use its built-in test conversation for the same fictional verification and ride inputs, then inspect the managed tool calls and evaluation view. The repository records V5 results of 16/17 in one run and 48/51 over three runs; these are historical reported scores, not a new cloud evaluation. Present the local simulator as fallback and as a way to explain deterministic tools. 

### Run local regression tests

```powershell
python -m unittest discover -s demo -p "test_*.py" -v
```

Production work remains: real authenticated rider data, durable credit ledger and transaction idempotency, actual telephony routing, reviewed crisis procedures, privacy-safe logging, and real-world evaluations.
