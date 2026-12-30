# Numa case study

Automation & Business Application Specialist exercise, December 2026. Better Stays is a fictional serviced-apartment company operating in Lisbon, Porto and Seville with around 40 guest-support agents. On Monday, December 7, its incident board stopped ingesting Slack messages and its WhatsApp routing left 64 conversations unanswered. The exercise assesses how I prioritize the morning's competing requests and how I build a safe, small recovery tool.

## Review the submission

| Deliverable | Where to start |
| --- | --- |
| Part 1 – Run the Morning | [Approved two-page PDF](<Part 1 - Run the Morning/case-study-part-1.pdf>) and [Part 1 README](<Part 1 - Run the Morning/README.md>) |
| Part 2 – Lighthouse Catch-Up | [Technical README and runbook](<Part 2 - Lighthouse Catch-Up/README.md>) |
| Local review and demo | [Part 2 acceptance checklist](review-checklist.md) and [offline dashboard](<Part 2 - Lighthouse Catch-Up/dashboard/index.html>) |
| Interview preparation | [Part 1 guide](<Part 1 - Run the Morning/interview-guide.md>), [Part 2 guide](<Part 2 - Lighthouse Catch-Up/interview-guide.md>) and [technical source and testing walkthrough](<Part 2 - Lighthouse Catch-Up/dashboard/interview-guide.md>) |
| AI-assisted work | [Prompt history index](prompts/README.md), [chronological work log](work-log.md) and Git commit history |

The [`main` branch](https://github.com/gabrielguerin/numa-case-study/tree/main) contains the submission, including final publication documentation. The [`submission-3h-cutoff` branch](https://github.com/gabrielguerin/numa-case-study/tree/submission-3h-cutoff) records the same submitted state. The [`experiments` branch](https://github.com/gabrielguerin/numa-case-study/tree/experiments) is for subsequent work. [Commit `164c8b3`](https://github.com/gabrielguerin/numa-case-study/commit/164c8b3) identifies the completed exercise implementation immediately before publication cleanup.

## Run Part 2

From a local checkout, with Python 3.10+:

```bash
cd "Part 2 - Lighthouse Catch-Up"
python3 src/lighthouse.py recover
python3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z
```

Recovery writes `output/board.json`, `output/audit.json` and `output/handover.md`. The check prints a JSON alert and returns exit code 1 for the supplied outage, as expected. Neither command needs network access or installed packages. The [technical README](<Part 2 - Lighthouse Catch-Up/README.md>) gives replay commands, expected counts, assumptions, tests, monitoring and rollback instructions.

The original scenario produces 20 incidents (10 open and 10 resolved), 10 new roots, 24 new thread updates and 15 skipped records. Replaying the same export adds nothing and preserves the candidate board and handover byte for byte. The 137-case automated suite includes the 80-case Better Stays fixture contract. To run it, install `requirements-dev.txt` beforehand and execute `python3 -m pytest -q` from Part 2. Open `dashboard/index.html` locally for a visual walkthrough of the committed fictional snapshot; the CLI regenerates actual recovery outputs.

## Repository map

| Path | Purpose |
| --- | --- |
| [Part 1](<Part 1 - Run the Morning/>) | PDF submission, editable Markdown response, interview guide and Part 1 prompts. |
| [Part 2](<Part 2 - Lighthouse Catch-Up/>) | Python CLI and modules in `src/`, original fictional fixture copies in `data/`, tests and additional fixture packs in `tests/`, offline dashboard and its source/refresh scripts, interview guide and Part 2 prompts. |
| [prompts/](prompts/) | Shared exercise requests and links to the two section-specific logs, recorded verbatim from the new case-study sessions. |
| [work-log.md](work-log.md) | Chronological record of decisions, implementation, AI assistance and actual verification. |
| [review-checklist.md](review-checklist.md) | Requirement-to-test mapping and manual acceptance, staging and demo checks. |
| [AGENTS.md](AGENTS.md) | Collaboration, prompt recording and testing conventions used during the exercise. |

## Decisions and scope

Part 1 prioritizes urgent guest impact and operational dependencies, delegates parallel triage and escalates access risk. Part 2 reconciles the complete Slack export by channel and exact timestamp, preserves existing records and source inputs, audits every event and requires manual review for uncertain resolutions or related incidents. The independent health check monitors successful polling, including quiet polls, to detect authentication failures or silence. The runbook explains the backup, staging, import and verification steps required for a live recovery.

The brief allows approximately three hours and AI assistance, with a two-page response for Part 1 and a local, repeatable, testable tool for Part 2. The fictional fixture copies and supplied test contract are retained. The original recruitment PDF and download archives, private application correspondence and local working notes are excluded from Git, as are generated outputs, caches and local configuration. The brief's requirements are summarized here and in the two section READMEs. The public prompt history and commit author metadata retain their historical attribution.
