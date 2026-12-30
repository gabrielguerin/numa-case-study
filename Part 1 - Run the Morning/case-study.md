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

Hi Ana, thanks for flagging this. Lighthouse stopped receiving incidents at 01:02 and has missed 37 messages. I'm working with IT to restore it and recover the missing updates. Could you help prepare the 07:45 handover from Slack and flag that the day team needs to call apartments 2.14 and 3.14 before 09:00 for plumber access? Please keep posting updates in the incident channels. I'll confirm the board status by 07:55.

## 07:35 – Slack DM to Pedro (day team lead)

Morning Pedro. I found the routing issue. A temporary catch-all rule sends every WhatsApp conversation to Team Day before the night routing rule can run. Could you coordinate with Ana to distribute the 64 unanswered chats among available agents before the morning peak, starting with urgent guest issues and then the oldest messages? I'll test the routing correction and confirm when it is working. Please flag any staffing gap that prevents us from clearing the backlog.

# AI use and verification

I used ChatGPT (Codex) to challenge my initial classifications against the case brief and tool inventory, refine the prioritization and draft the response. I read the original brief, reviewed the rationale for each of the eight tasks and agreed on the priority order.
