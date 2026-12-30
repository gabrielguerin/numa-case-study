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
| 1. Q2 – Lighthouse outage | Important and urgent | **Do now.** Reply to Ana, arrange the 07:45 handover from Slack, back up the board and recover missed updates safely. | Lighthouse missed 37 messages, including a reported water leak, and the day team depends on the board at 08:00. |
| 2. Q1 – Token rotation | Important and urgent | **Do now.** Obtain the rotated token from IT, verify ingestion and check other Slack-dependent integrations. | The `invalid_auth` errors since 01:02 suggest the token rotation is blocking the incident board the day team needs at 08:00. |
| 3. Q3 – WhatsApp routing | Important and urgent | **Do now.** Ask Pedro and Ana to triage the backlog, then test and disable the catch-all rule R03. | R03 overrides the day and night routing rules, leaving 64 guest conversations unanswered before the 08:00 peak. |
| 4. Q6 – Clara's offboarding | Important and urgent | **Escalate.** Ask IT and Mia to revoke Clara's access, reassign R06 and review other leavers' access and automation dependencies. | Clara is still listed as a helpdesk admin and R06 assigns invoices to her despite her closed offboarding ticket. |
| 5. Q8 – Heating tag | Urgent, not important | **Delegate.** Ask Rui to check for duplicates, create the tag and confirm availability by noon. | The noon deadline is explicit, but the tag has a lower immediate operational impact than the live incidents. |
| 6. Q4 – Shift notifications | Important, not urgent | **Plan for later.** Ask Sofia to verify today's roster and schedule repair and ownership transfer of the notifier. | The notifier is bound to a copy of the rota in a former employee's Drive, but today's shifts can be confirmed manually. |
| 7. Q7 – Helpdesk cleanup | Important, not urgent | **Delegate discovery now.** Ask Mia to nominate an agent to propose ticket types and map existing tags to them, with Jonas's input. I will lead the cleanup this week after agreement and dependency review. | Duplicate tags, unsafe rules and inconsistent reporting warrant cleanup, while dependencies such as Tidecast's Expedia inbox require careful planning. |
| 8. Q5 – Incident reporting | Important, not urgent | **Plan for later.** Agree with Mia on how to record who each incident is waiting on, then deliver by next week. | The report improves accountability and identifies blockers, with a deadline of next week. |

Q1 supports Q2's recovery, while Q3's backlog triage and Q6's escalation can run in parallel. Q7 and Q8 join the queue at 07:45 and 08:05 respectively.

# Messages to send before 09:00

## 07:30 – Slack DM to Ana (night shift lead)

Hi Ana, thanks for flagging this. Lighthouse stopped receiving incidents across all three cities at 01:02, following the Slack token rotation, and has missed 37 messages. I'm working with IT to restore ingestion and recover the missing updates.

I've attached an AI-assisted incident handover from Slack, with each open incident, apartment, latest update, contact, next action and deadline. Please review it for the 07:45 handover and ensure the day team calls Porto apartments 2.14 and 3.14 before 09:00 for plumber access. Keep posting updates in the incident channels and use the handover until Lighthouse is verified. I'll confirm the board status by 07:55.

## 07:35 – Slack DM to Pedro (day team lead)

Morning Pedro. I found the routing issue. The temporary catch-all rule R03 sends every WhatsApp conversation to Team Day before the existing day and night rules can run. I'll test both routing windows and correct it.

I've attached an AI-assisted triage sheet of the 64 unanswered chats from Front, with conversation links, waiting times, issue summaries, proposed priorities and assignment status. Please review the priorities and coordinate with Ana to assign the chats to available agents before 08:00, starting with urgent guest issues and then the oldest messages. Update the sheet as chats are assigned or resolved, and flag any staffing gap or escalation. I'll confirm when routing is working.

# AI use and verification

I used ChatGPT (Codex) to challenge my initial classifications against the case brief and tool inventory, refine the prioritization and draft the response. I read the original brief and reviewed the classifications, rationale, priority order and initial message drafts. The proposed message attachments would be prepared from the live systems. The supplied pack includes incident data and the aggregate WhatsApp backlog count.
