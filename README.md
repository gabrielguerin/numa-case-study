# Numa case study

Better Stays is a fictional serviced-apartment business. This repository contains the two exercises for the Automation & Business Application Specialist case study and the AI-assisted work log. The source data is fictional and the implementation is intended to run locally.

## Sections

| Section | Contents |
| --- | --- |
| [Part 1 – Run the Morning](<Part 1 - Run the Morning/>) | Prioritization, decisions, rationale and two communications. Includes the approved [two-page PDF](<Part 1 - Run the Morning/case-study-part-1.pdf>), Markdown source and [interview guide](<Part 1 - Run the Morning/interview-guide.md>). |
| [Part 2 – Lighthouse Catch-Up](<Part 2 - Lighthouse Catch-Up/>) | Independent Python tool for recovering missing incident-board messages. Includes the original input fixture copies, implementation, automated tests, operational documentation, an optional [visual dashboard](<Part 2 - Lighthouse Catch-Up/dashboard/index.html>) and [beginner interview guide](<Part 2 - Lighthouse Catch-Up/interview-guide.md>) with a [technical source walkthrough](<Part 2 - Lighthouse Catch-Up/dashboard/interview-guide.md>). |
| [Prompt history](prompts/) | Index and shared prompts. [Part 1 prompts](<Part 1 - Run the Morning/prompts/>) and [Part 2 prompts](<Part 2 - Lighthouse Catch-Up/prompts/>) record their respective work verbatim. |
| [Chronological work log](work-log.md) | Decisions, implementation increments, verification results and local commits from the exercise. |
| [Part 2 review and acceptance checklist](review-checklist.md) | Lighthouse acceptance criteria, expected fixture results, linked automated tests and manual operational checks. |

## Getting started

- For Part 1, open the approved [submission PDF](<Part 1 - Run the Morning/case-study-part-1.pdf>) or its [Markdown source](<Part 1 - Run the Morning/case-study.md>).
- For Part 2, read the [technical README](<Part 2 - Lighthouse Catch-Up/README.md>), the [build pack README](<Part 2 - Lighthouse Catch-Up/data/README.md>) and [Marco's notes](<Part 2 - Lighthouse Catch-Up/data/lighthouse/NOTES.md>).
- Read [AGENTS.md](AGENTS.md) for the collaboration and prompt-log conventions.

## Scope

The exercise allows about three hours, divided into reading the pack (20 minutes), Part 1 (40 minutes) and Part 2 (two hours). Part 1 is limited to two pages plus an AI-use note. Part 2 must produce an importable corrected board, support repeated runs safely, report changes and skips, summarize open incidents and include a failure-detection check. It requires focused tests and documentation of assumptions, operational ownership, monitoring, recovery, verification and production-readiness. The first three functional requirements take priority if time runs short.

AI assistance is allowed and expected. Record the work and personally verified checks as the exercise progresses. The implementation should be understandable and suitable for a live change during the presentation. Commit meaningful increments and preserve the history.

## Testing requirement

Every addition or change to Python code, even a one-line edit, must include new or updated automated tests covering multiple relevant use cases. Cover the intended behavior and at least one other relevant boundary, failure, repeated-run or regression scenario. Run those tests and the full existing test suite before committing the change. Fix failures before proceeding and report the checks actually run. See the [Part 2 testing instructions](<Part 2 - Lighthouse Catch-Up/README.md#testing>).

The original brief and private working notes are available in the local workspace under sources/ and notes/. Part 1's PDF has been reviewed and approved by Gabriel and is ready to submit. Part 2's recovery tool, tests, handover, health check and operating instructions are implemented and verified locally.
