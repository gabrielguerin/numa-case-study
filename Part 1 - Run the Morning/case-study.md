---
title: "Monday morning at Better Stays"
subtitle: "Part 1 – Run the morning"
author: "Gabriel Guérin"
lang: en-US
papersize: a4
fontsize: 10pt
geometry: margin=0.75in
---

# Prioritized action queue

I use the Eisenhower Matrix in my personal life when I have many competing tasks. It helps me assess urgency against importance and decide what to do, delegate or schedule. Here, I complement it with delegation, dependencies and operational risk to determine the final execution order.

## Eisenhower Matrix

| | Urgent | Not urgent |
| --- | --- | --- |
| **Important** | Q1, Q2, Q3, Q6 | Q4, Q5, Q7 |
| **Not important** | Q8 | None |

## Execution order

| Rank and item | Assessment | Decision and action | Rationale |
| :--------------- | :------------ | :--------------------------------------- | :------------------------------------- |
| 1. Q2 – Lighthouse outage | Important and urgent | **Do now.** Reply to Ana, check the leak response and prepare the 07:45 handover from Slack. | Lighthouse missed 37 messages, including a water leak, and the day team needs the board at 08:00. |
| 2. Q1 – Token rotation | Important and urgent | **Do now.** Obtain the new token from IT. Stop polling, back up, recover, validate and import the board. Restart, catch up messages since the export and verify all three channels and other Slack integrations. | The `invalid_auth` errors since 01:02 suggest the token rotation caused Q2. |
| 3. Q3 – WhatsApp routing | Important and urgent | **Do now.** Ask Pedro and Ana to triage the backlog. Save rules, test and disable R03, verify R01/R02 in both time windows, and restore settings with manual triage if routing fails. | R03 overrides day/night routing, leaving 64 chats unanswered before the 08:00 peak. |
| 4. Q6 – Clara's offboarding | Important and urgent | **Escalate.** Ask IT and Mia to revoke leavers' sign-ins, reroute R06 and review the shared Night Shift login. Secure dependent workflows before retiring automation credentials. | Clara, Tom and Marco still have admin rights. Critical OTA sync uses Tom's account and a hard-coded API key. |
| 5. Q8 – Heating tag | Urgent, not important | **Delegate.** Ask Rui to check tag naming, duplicates and reporting dependencies with Mia, then create the tag and confirm by noon. | The noon deadline is explicit, with lower operational impact than live incidents. |
| 6. Q4 – Shift notifications | Important, not urgent | **Plan for later.** Ask Sofia to verify today's roster. Investigate repairing and transferring the existing notifier before committing to a new app. | The notifier uses a copy of the rota in a former employee's Drive. Today's shifts can be confirmed manually. |
| 7. Q7 – Helpdesk cleanup | Important, not urgent | **Delegate discovery now.** Ask Mia to nominate an agent to propose ticket types and map tags with Jonas. I will lead cleanup this week after agreement and dependency review. | Duplicate tags distort reports, and R04/R05 risk hiding or overflagging requests. Tidecast relies on the Expedia inbox. |
| 8. Q5 – Incident reporting | Important, not urgent | **Plan for later.** Agree with Mia on three waiting-on states (support, operations, guest). Assign agents to maintain them, check the report with Mia and deliver it by next week. | Clear ownership of the next action will help identify blockers and improve accountability. |

**Morning timeline.** 07:30–07:45: stabilize incident handling (Q2/Q1), delegate backlog triage (Q3) and escalate access risks (Q6) in parallel. 07:45–08:00: support handover and check recovery and routing progress. From 08:00: verify outstanding work and handle Q7 (received 07:45) and Q8 (08:05).

# Messages to send before 09:00

## 07:30 – Slack DM to Ana (night shift lead)

Hi Ana, thanks for flagging this. Lighthouse stopped receiving incidents at 01:02 with a Slack authentication error. I'm working with IT to recover the missing updates safely.

Please confirm Bruno has the leak response covered. Once IT's export arrives, I'll prepare an AI-assisted handover with open incidents, contacts, actions and deadlines for 07:45. Please check it, including your 06:50 instruction to call Porto apartments 2.14 and 3.14 before 09:00 for plumber access. Keep posting updates in Slack and use the handover until Lighthouse is verified. I'll update you by 07:55.

## 07:35 – Slack DM to Pedro (day team lead)

Morning Pedro. R03 sends every WhatsApp conversation to Team Day before the day and night rules can run. I'll test the corrected routing in both time windows and monitor new assignments.

Please coordinate with Ana to assign the 64 unanswered chats before 08:00, starting with urgent guest issues and then the oldest messages. I'll prepare an AI-assisted triage sheet from the live Front queue with links, waiting times, proposed priorities and assignment status. Start in Front now, review the sheet when ready and flag any staffing gap or escalation. I'll confirm when routing is working.

# AI use and verification

I used ChatGPT (Codex) to challenge my initial classifications against the original brief and tool inventory, refine the prioritization, review timing and operational risks, and draft the response. I read the brief and reviewed the classifications, rationale, priority order and initial message drafts. The proposed sheets would be prepared and checked using the live systems. The supplied pack includes incident data and the aggregate WhatsApp backlog count.
