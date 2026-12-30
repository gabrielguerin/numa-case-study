# Part 2 interview preparation

Start here if you have never opened the case study. Read the one-minute explanation first, then the walkthrough and questions. Use the [technical README](README.md) for precise implementation and real-world operating instructions. The [offline dashboard](dashboard/index.html) and its [source and testing guide](dashboard/interview-guide.md) are optional visual aids for the live call.

## The story in one minute

Better Stays is a fictional company that rents furnished apartments to guests in Lisbon, Porto and Seville. Around 40 agents answer guest messages at all hours. Someone may report a broken heater, a missing key or water leaking from a ceiling. The company needs a shared list of these problems so the next team knows which guests still need help.

Lighthouse is that list. It copies messages from three Slack channels every two minutes. On Monday at 01:02, its old Slack token stopped working after IT rotated the credentials. The Lighthouse page still opened, so a simple uptime check said it was fine. In reality, it missed 37 Slack messages by 07:30. The day team needs the board at 08:00.

Restarting Lighthouse alone would leave the missing messages behind because it starts reading from the current moment. I built a small Python tool that fills the gap from the saved Slack exports and old board, produces an audit of every exported record and prepares a morning handover. It can run twice without duplicating incidents. A separate command catches a broken Slack poll immediately or a missing successful poll after five minutes by default. A four-minute threshold is available for the test contract.

**The five things I had to build**

| Requirement | What I deliver |
| --- | --- |
| Reconstruct the board | `output/board.json`, a corrected file Lighthouse can import after review |
| Repeat safely | The same export produces identical board and handover files on the second run |
| Explain every decision | `output/audit.json` describes adds, edits, skips, status changes and review flags |
| Help the morning team | `output/handover.md` lists urgent actions, contacts, deadlines and open incident context |
| Detect the failure quickly | `python3 src/lighthouse.py check` reads an independent poller log and returns an alert and exit code |

## Words worth knowing

| Word | Simple meaning |
| --- | --- |
| Guest support | The people who help guests with their stay and questions |
| Day team / night shift | The staff working different hours. The handover tells the next shift what happened and what remains to do. |
| Incident | A guest problem that needs attention, such as a blocked sink. A resolved incident is one confirmed fixed. |
| Incident board | A shared list of problems, their status, reporter and updates |
| Helpdesk | Software where agents answer guest conversations. A bot can automatically send relevant alerts into Slack. |
| Slack / channel | A messaging application and a named group conversation, here one channel per city |
| Root message / thread / reply | The first post reporting a problem and subsequent messages attached to it. Example: “Leak in 2.14,” then “plumber booked.” |
| Bot | Software that posts automatically. A helpdesk incident alert counts as a report, while a standup reminder is routine noise. |
| Export / import | Save information from one tool into a file / load information back into a tool. Lighthouse import replaces the whole board. |
| JSON | A text format which stores structured information, like a list of incidents, each with named fields and values |
| CLI / command | A program used by typing instructions into the terminal. `recover` and `check` are the two operations. |
| API / token | A way for programs to exchange data / the credential that allows Lighthouse to read Slack |
| Poll / heartbeat | Repeatedly ask a service for information / evidence a full poll completed even when there were no new messages |
| UTC / timestamp | Common reference clock / exact time associated with an event. Lisbon uses UTC in December for this fictional scenario. |
| Event identity | A stable label for a root or reply, made of its channel and exact Slack timestamp |
| Index | A Python dictionary used to quickly find the incident or update with a given identity |
| Idempotency | Running the same operation again has the same end result. It adds nothing twice. |
| Audit | A written record of what was done, including items skipped and why |
| Orphan reply | A reply whose original post is missing, so we cannot confidently attach it to any incident |
| False resolution | A problem marked fixed even though the text does not confirm it was fixed |
| Backup / rollback | A saved copy from before a change / restoration of that copy if a change goes wrong |
| Staging | A separate test environment where changes can be tried before they affect live guests |
| Fixture / regression test | Saved example data for tests / an automated check that prevents a known problem from coming back |
| Exit code | The number a command returns to the operating system. Here 0 means success, 1 means an unhealthy poller, and 2 means invalid input or an execution error. |

## What the tool reads and writes

All files are local. `data/` contains the original fictional build pack copies. `output/` holds generated files and can safely be regenerated. Use a new output directory when trying something different.

| Input | Why it matters |
| --- | --- |
| `data/lighthouse/board.json` | What Lighthouse already knew, including 10 incident records |
| Three `data/slack_export/incidents-*.json` files | The source posts and replies, including the missing night messages |
| `data/slack_export/users.json` | Converts names such as `U01` into readable author names such as Ana Costa |
| `data/lighthouse/lighthouse.log` | Shows when the Slack polls worked or failed |
| `data/lighthouse/NOTES.md` | Marco's description of how Lighthouse operates, including its dangerous replacement import |

The candidate board and both reports are written after reconciliation completes; the original board is copied into memory first. No Slack login or external service is needed. The dashboard reads a generated static snapshot of these outputs.

## How the Python code is organized

| File | Main responsibilities | Start by reading |
| --- | --- | --- |
| [src/lighthouse.py](src/lighthouse.py) | CLI, loading and validating files, indexing, event recovery, edit handling, audit, output safety | `main()`, `recover_files()`, `recover()` |
| [src/records.py](src/records.py) | Shared Slack identity, exact timestamps, UTC display and resolution wording | `event_key()`, `slack_time()`, `confirms_resolution()` |
| [src/handover.py](src/handover.py) | Priority actions, contacts, related records and list of open incidents | `build_handover()`, `action_item()`, `related_reports()` |
| [src/health.py](src/health.py) | Poll failures, heartbeat and time cutoff | `check_health()` |
| [tests/](tests/) | Independent assertions with original and synthetic cases | start with `test_recovery.py`, `test_handover.py` and `test_health.py` |

The command entry point remains `src/lighthouse.py`. Open the [technical source guide](dashboard/interview-guide.md) for exact Python excerpts, local line links and the associated tests. The recovery logic is regular Python functions and dictionaries, with no runtime framework or third-party library. The added test pack uses pytest to execute 80 independent JSON scenarios.

### How a recovery run works

1. `recover_files()` reads the old board and exported messages, and checks that its output paths cannot replace input files.
2. `recover()` makes a deep copy of the board so the original remains safe. `board_index()` checks IDs, channels, times, statuses and duplicate events, then builds a dictionary of known messages.
3. It sorts every exported event by exact Slack timestamp across all three cities. For example, 01:05:00.000001 comes before 01:05:00.000002. Decimal arithmetic preserves that precision.
4. It makes one audit entry per exported record. It ignores membership messages and the standup reminder. It retains helpdesk alerts because they report real guest problems.
5. It checks whether the exact channel/timestamp pair already exists. If it does, it skips the record or applies a confirmed newer edit in place. If it is a new root, it creates the next `LH-` ID. If it is a reply, it finds its root in the same channel and adds the update. A missing or malformed parent is audited and skipped so the rest can recover.
6. It looks for definite resolution replies. A new root saying “resolved” cannot close itself. An uncertain reply stays available for human review. The board keeps the earliest qualifying closure timestamp; an edit retracting that closure can reopen the incident or move closure to another confirmation.
7. It validates the candidate again and calculates actual counts from the audit. Review flags are also derived from retained board text, so an overlapping or newer export cannot make them disappear simply by skipping a known message.
8. `build_handover()` puts urgent risks and time cues first, then lists open incident context by city. The export cutoff is explicit. `recover_files()` writes the audit and handover first, then atomically replaces the candidate board file.

### Why these choices matter

- **Channel and exact timestamp.** Two messages may have the same timestamp in different channels. The same message keeps its timestamp after an edit. Using both fields prevents duplicates and keeps replies attached to the right city. A human-readable title can change and people may describe different problems with similar words.
- **Preserve incident IDs.** Agents may already refer to `LH-0438` in conversation. If an older message arrives in a newer export, give a new ID at the end and preserve all previous IDs. The board's ID sequence reflects when the tool first learned about those events.
- **Use the whole overlapping export.** Slack may include roots from before the outage with new replies that happened later. Comparing only the outage interval would risk missing a reply or failing to find its parent.
- **Keep distinct root reports.** Two posts may concern the same apartment. Keep both IDs, flag the relationship, and let an authorized support lead decide whether they represent one guest issue. A guess must never erase the original report.
- **Confirm resolution carefully.** Marco's rule closes any reply containing `resolved`. That would close “Not resolved yet” or “Marked resolved by mistake.” The tool accepts a standalone “Resolved.” or a narrowly defined affirmative sentence, for example “The issue has been resolved.” Uncertain language keeps a review flag. It favors leaving an issue visible until a human confirms it. It is an English heuristic and cannot fully understand context, sarcasm or every language.
- **Handle edits and missing content.** Slack stores original and edited timestamps separately. Only newer edit evidence can overwrite known text. A blank message or unknown author is preserved with a clear placeholder; the remaining events are still processed. A supplied invalid thread parent is skipped and recorded because its intended incident is unknown.
- **Use an independent health check.** A website can load even when the data it displays is stale. A complete successful Slack poll, even one that finds zero messages, is the useful heartbeat.

## Follow one real guest problem from start to finish

**Porto, apartment 2.14, `LH-0446`** is an excellent interview example. Ana reports at 03:40 that water is dripping from the bathroom ceiling onto a bed. The guest moved to the sofa. Lighthouse was already down.

| UTC time | What the source says | How recovery handles it |
| --- | --- | --- |
| 03:40 | Ana reports the leak, Slack timestamp `1796614800.003700`. | New root in `incidents-porto` becomes `LH-0446`. |
| 03:47 | Ana calls Bruno. | Adds a reply to the same incident. |
| 03:52 | Helpdesk alert `#88259` reports water leaking in 2.14. | Separate root `LH-0447`, preserving its identity. |
| 04:15 | Bruno is on site. Water shut off in 3.14 above due to the shower seal. | Adds the update and retains its Slack edit timestamp. |
| 05:10 | Bruno says “Not resolved yet,” ceiling wet and plumber booked for 09:00. | Adds update, keeps the incident open and flags ambiguous resolution wording. |
| 05:15 | Ana says the alert is the same as her above post. | Retains the second incident and flags likely related reports. |
| 06:50 | Ana asks the day team to call guests in both 2.14 and 3.14 before 09:00. | Adds latest reply; handover puts the calls and access near the top. |

In the [dashboard](dashboard/index.html), look up `LH-0446`, expand its four updates, inspect `LH-0447`, then switch to the audit and filter **Needs review**. Follow the source link to [the Porto Slack export](data/slack_export/incidents-porto.json). The handover explicitly connects both IDs and shows Ana's action and Bruno's plumbing context. The leak is still open because there is no definite closing reply.

Other handover examples are the Chiado guest expected at 07:45 who cannot find the key box, the 07:30 Baixa hot-water visit, the 08:00 cleaning, the Porto calls and plumber visit before/at 09:00, the Seville guest asking to change an 08:30 visit to after 10:00, and the Lisbon oven visit offered for 14:00 instead of Tuesday. Check Slack beyond 07:30 before assuming the due actions happened. The headings are operational priorities proposed from reported risk and timing, so the day lead confirms the actual urgency and owners.

## The results to remember

| Check | Expected result |
| --- | --- |
| Old board | 10 incidents |
| Export | 49 records, of which 37 were missed during the outage |
| First run | 10 new roots + 24 updates + 15 skips = 49 records |
| 15 skips | 12 already there, one membership message, one standup reminder, one orphan reply |
| Candidate | 20 incidents = 10 open + 10 resolved |
| Status changes | 7 open incidents become resolved on confirmed replies |
| Outstanding reviews | 4 board messages, also visible on replay |
| Second run, same export | 49 skips = 46 already represented + two noise + one orphan, zero new changes, identical board and handover |
| Independent check | Last successful poll 01:00:02. First error 01:02:02 (`invalid_auth`). Page still loads at 07:30. |

Why do 37 missed messages become only 34 additions? Three of those records are not importable incidents or thread updates (two noise events and one reply whose old parent is missing). All three appear in the audit. The 10 open records are records, and two pairs may concern the same underlying guest problems.

## Demonstrate it in the terminal (five minutes)

From the repository root, enter the Part 2 folder. Run each command separately.

```bash
cd "Part 2 - Lighthouse Catch-Up"
python3 src/lighthouse.py recover --output-dir output/interview
cat output/interview/handover.md
python3 src/lighthouse.py recover --board output/interview/board.json --output-dir output/interview/repeat
cmp output/interview/board.json output/interview/repeat/board.json
cmp output/interview/handover.md output/interview/repeat/handover.md
```

The first recovery creates the three files and prints counts. The second reports 49 skips; `cmp` prints nothing and exits 0 when two files are identical. In `output/interview/repeat/audit.json`, the four outstanding reviews are still present. Point to `LH-0446` in the handover and the separate `LH-0447` ID.

Now go from a healthy poll to the broken one. Run `echo $?` immediately after each command to see the exit code.

```bash
python3 src/lighthouse.py check --as-of 2026-12-07T01:00:03Z
echo $?
python3 src/lighthouse.py check --as-of 2026-12-07T01:02:02Z
echo $?
python3 src/lighthouse.py check --as-of 2026-12-07T07:30:05Z
echo $?
```

Expect `0`, `1`, `1`. The two nonzero results are intentional alerts. They show the failure could have been detected at 01:02 rather than at handover. Use the [technical testing guide](dashboard/interview-guide.md#step-by-step-cli-verification) for all detailed checks, including original and synthetic data, generated source links and all 137 test cases. The new fixture checks run the actual CLI offline from temporary files and verify P0 scenarios before P1.

## Likely interview questions and short answers

| Question | Answer in your own words |
| --- | --- |
| What actually broke? | The Slack app used a credential that was no longer valid after security rotation. Polling stopped at 01:02 while the board web page still loaded. |
| Why can we not restart immediately and finish? | Restart sets the poller's last-seen time to now. First preserve the board and recover the outage; then import, restart and reconcile any additional cutoff-to-restart messages. |
| How do you know an event was already imported? | I look up its channel and exact Slack timestamp in the board's root-and-update index. Only a confirmed newer edit can change the stored text. |
| Why is repeat safety important? | During recovery IT may pull multiple overlapping exports. A safe replay should add only unseen events, preserve existing IDs and leave no duplicate problems. |
| What if a new export contains an earlier resolution? | Reassess the thread and update `resolved_at` to the earlier valid confirmation, recording the before and after values. Preserve a historical closure when its source is absent or not retracted. |
| Why keep related incident IDs? | The two independent posts contain evidence and separate identities. The audit and handover show potential links, and a support lead can decide which actions overlap. |
| How do you handle “No evidence that the problem is resolved”? | It fails the narrow affirmative rule, keeps the open incident open and generates a review flag. |
| What if there is another message after 07:30? | Use a newer overlapping export with its actual `--cutoff`, reconcile it against a fresh board and account for the restart gap. Continue using Slack until verified. |
| Why can't the audit just state counts? | Counts cannot tell us which guests or messages are affected. Every exported record includes a disposition, reason and source identity, and status changes have before/after fields. |
| Why is a zero-message poll valuable? | It proves Lighthouse successfully checked all channels even when nobody posted. Page uptime cannot prove that. |
| What would you do with a missing parent reply? | Keep the source text and raw parent in the audit; recover other events. Find the missing root using an extended export or human review. |
| What are your Python dependencies? | Standard library only, requiring Python 3.10 or later. Optional dashboard refresh uses Node.js; its prebuilt view runs in a browser. |
| Why validate input twice? | The actual importer trusts the entire board file. Validation before recovery protects existing identities, and validation afterward catches a bad candidate before it is written. |
| Can the tool automatically import into live Lighthouse? | It writes a candidate file. The actual replacement import, backup, credential rotation and cutover need controlled operations and staging verification. |
| Who owns it? | The Automation & Business Application Specialist owns the tool and monitoring procedure. IT owns the Slack credentials and Mia owns the support workflow. A named backup should be trained. |
| What would you improve in production? | Durable per-channel cursors and replay, company-managed credentials, independent alert delivery, staging compatibility, explicit resolution workflow, backup/restore drills and privacy controls. |
| What did you use AI for? | Codex helped analyze fixtures, write the code, tests and documentation and execute local checks. Explain only the commands and code you personally reviewed or ran when updating the AI-use note. |

## Practice a live code change

One small change is enough to demonstrate understanding. Work on a disposable branch or copy.

- Open `src/records.py` and look at the confirmation expression. Add a test case for another unambiguous or uncertain phrase in `tests/test_recovery.py`. Run `python3 -m unittest discover -s tests -p test_recovery.py -v`. Make a small intentional change to the matching rule and prove both positive and negative examples pass.
- Or open `src/health.py` and locate the `stale_after_seconds` threshold. Run `python3 -m pytest -q tests/test_better_stays.py -k M05_boundary` to see the tests just before, at and after four minutes. Explain how the CLI option sets the threshold while the five-minute default remains available.
- Refresh the static dashboard after a Python source or output change using the README commands. Run the entire test suite and inspect `git diff` before committing a real change. Keep the original fictional input files intact.

## What still needs personal verification

Read `main()`, `recover()`, `refresh_status()`, `build_handover()` and `check_health()` yourself. Run the walkthrough and acceptance checklist, and explain the final results from your own terminal. Practice one code change. The local tool and fixture checks have been executed by Codex. Gabriel's personal implementation review, live code demonstration and actual Lighthouse staging import, rollback and live alert checks are still pending. Record what you personally verify in the AI-use note.
