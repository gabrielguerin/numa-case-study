# Part 1 interview guide

## The situation in 30 seconds

Better Stays is a fictional company that rents furnished apartments to guests in Lisbon, Porto and Seville. Around 40 agents answer guest messages and calls, day and night. I joined two weeks ago to look after the software they use. IT is the team that manages technical access and security.

It is Monday at 07:30. The night team is about to hand over its work to the day team. Eight requests are coming in, and I cannot solve all of them at once.

My first job is to make sure guests are safe, the teams know what needs attention, and the most important tools work again. I can ask other people to handle some jobs while I deal with the technical problems.

## Quick priority list

| Rank | Request | My decision | Why |
| --- | --- | --- | --- |
| 1 | Q2: Missing incident board updates | Do now | A water leak needs attention, and the day team needs reliable information by 08:00. |
| 2 | Q1: New Slack access token | Do now | The old token likely caused the board to stop updating. |
| 3 | Q3: 64 unanswered WhatsApp chats | Do now | Guests have been waiting overnight. Fix the routing and clear the backlog in parallel. |
| 4 | Q6: Former employees have access | Escalate | People who have left can still access important tools. Some automated jobs rely on their accounts. |
| 5 | Q8: Heating tag by noon | Delegate | A small change with a deadline. Rui can do it once the relevant checks are made. |
| 6 | Q4: Wrong shift notifications | Plan | Today's shifts can be checked manually. Investigate the existing tool first. |
| 7 | Q7: Messy helpdesk | Delegate preparation | Agree how to organize it before making changes that might break other tools. |
| 8 | Q5: Weekly incident report | Plan | Useful for next week. It can wait until the immediate problems are under control. |

**How I decide:** The Eisenhower Matrix sorts work by importance (how much it matters) and urgency (how soon it needs attention). I also consider which tasks depend on others, who can help and how much damage a mistake could cause. The rank tells me which issue gets attention first. Several people can work on different issues at the same time.

## Why I made each decision

### Q2 — Fix the missing incident information

- **Problem:** Lighthouse is the board showing problems that guests or staff have reported, such as a leak or a broken heater. It stopped receiving messages at 01:02. The day team needs the board at 08:00.
- **Do:** Reply to Ana (night shift lead) immediately. Confirm that Bruno is handling the leak. Use Slack, the team's internal chat, as the temporary source of information. Prepare a list of open problems for the 07:45 handover when IT's export arrives at 07:35.
- **Why:** Even if the board takes longer to fix, the day team can still help guests. Ana's 06:50 update asks the day team to call apartments 2.14 and 3.14 before 09:00 so a plumber can enter.
- **Success:** The teams have clear next actions by 07:45, and the board is checked against Slack before they rely on it again.

**Say in the interview:** “Guest operations come first. I keep the team informed using Slack while I restore Lighthouse safely.”

### Q1 — Restore Lighthouse access to Slack

- **Problem:** IT changed the Slack access tokens at 23:00 the previous evening. A token is a secret digital key a program uses to pass through an access check. The error `invalid_auth` means Slack rejected the credentials. The connection to the rotation is likely and needs confirmation with IT.
- **Do:** Get the correct token from IT's secure vault (a protected place to store digital keys). Stop Lighthouse's poller, which checks Slack every two minutes. Export a backup of the board, recover the missing records and import a checked board. Restart with the new token, catch up any messages since the export, and test that each channel is updating.
- **Why:** Lighthouse starts reading from the moment it restarts. Simply restarting would leave the overnight messages missing. Its import replaces the entire board, so preserving the original is essential.
- **Success:** All three cities' channels can send new incidents and replies to the board. The restored history matches Slack, and other Slack-connected tools have been checked for the same issue.

**Say:** “A working connection and a complete board are two different checks. I need both.”

### Q3 — Get unanswered WhatsApp messages to agents

- **Problem:** Front is the helpdesk where agents see guest email, WhatsApp and booking-site messages. Its rules automatically send conversations to teams. R03 sends every WhatsApp message to Team Day. It runs first, so the correct day (R01, 07:00–22:00) and night (R02, 22:00–07:00) rules never get to assign those chats. Sixty-four conversations are still unanswered.
- **Do:** Ask Pedro (day lead) and Ana to assign the unanswered conversations to available agents, with urgent needs first and then the oldest. Save the current rules and test disabling R03. Check both day and night routing, including the switch at 07:00 and 22:00. If routing fails, restore the saved settings and maintain manual assignments until it is safe.
- **Why:** Repairing routing prevents the next backlog. Assigning the existing chats helps the people already waiting.
- **Success:** Every waiting chat has an owner; monitoring shows new chats going to the correct team.

**Say:** “I solve the backlog and the cause in parallel. The day and night rules already exist, so I test a small configuration change first.”

### Q6 — Secure former employee accounts

- **Problem:** Clara returned her laptop and left on Friday, but her Front admin access remains. Admin access allows a person to make powerful changes. Tom and Marco also left and remain admins. A shared Night Shift login makes it difficult to know who performed a change. R06 still sends invoices to Clara.
- **Do:** Ask IT and Mia to revoke former employees' interactive access promptly, reroute R06 and review the shared login. Coordinate with IT to migrate automated jobs to company-managed accounts. Tom's OTA sync, which brings booking-platform messages into Front, depends on his user account and has an API key pasted into a workflow step. Secure and rotate that key with IT while maintaining guest-message delivery.
- **Why:** Former employees should no longer have admin privileges, and changing their accounts without checking connected tools could interrupt guest support.
- **Success:** Leavers cannot sign in, invoices reach an active owner, shared access is addressed, and booking messages still arrive.

**Say:** “Offboarding includes removing software access and transferring automated jobs. I will work with IT on both.”

### Q8 — Add the Heating tag

- **Problem:** Rui wants a Heating label in Front by noon. A tag is a label on a conversation that makes it easier to find and count similar issues.
- **Do:** Delegate this small task to Rui, who already has admin rights. Ask him to check with Mia for existing labels, naming rules, and reports or automated rules the new tag could affect. Confirm it works by noon.
- **Why:** He knows the operational need and can complete it while I handle the outage. A clear name also avoids creating another duplicate tag.
- **Success:** Agents can label heating issues consistently, and relevant reports and rules still work.

**Say:** “I can meet a noon deadline by delegating a controlled, small change.”

### Q4 — Sort out incorrect shift notifications

- **Problem:** A shift is a period when an employee is scheduled to work. Sofia manages the Shift Plan, a shared spreadsheet showing who works when. The notification program is attached to a copy of that spreadsheet in Tom's personal Drive. This could explain why agents receive messages about old shifts.
- **Do:** Ask Sofia to check today's schedule manually. Later, confirm which file the program reads, test whether it can be repaired, and move ownership to a company-controlled account. Consider a new app only if the existing setup cannot meet the needs.
- **Why:** Staff need the correct schedule now. A small fix might solve the notifications faster than building a whole new app.
- **Success:** Staff receive accurate notifications based on the real Shift Plan, and an active owner can maintain and audit changes.

**Say:** “I investigate the cause and the business need before committing to a new app.”

### Q7 — Clean up the helpdesk safely

- **Problem:** Front has duplicate labels, unused inboxes and confusing automation rules. For example, R04 automatically archives messages containing “thanks,” which might hide a guest's unresolved request. R05 labels every message containing `!` as urgent, which makes truly urgent messages harder to identify. Tidecast's staffing forecast also reads the Expedia inbox, even though its recent conversation volume is low.
- **Do:** Ask Mia (Head of Guest Support) to nominate an experienced agent to suggest useful ticket types (categories of guest requests) and map existing tags to them. Jonas checks reporting and forecasting dependencies. Agree the desired structure, then review and test each change before implementing it this week. Escalate any immediate harm found during discovery.
- **Why:** Agents know how conversations are categorized. I own the technical changes and must understand what each rule or inbox is used for before changing it.
- **Success:** Staff agree on meaningful categories, dangerous rules are addressed, and reports and forecasts keep working.

**Say:** “I delegate preparation now so I can begin the actual cleanup with a shared plan and fewer risks.”

### Q5 — Show who each incident is waiting on

- **Problem:** Mia wants to know why each open incident has stopped moving. For example, support may need to contact a guest, operations may need to send a plumber, or the guest may need to confirm an appointment.
- **Do:** Agree three waiting-on states with Mia (support, operations, guest). The agent responsible for the incident maintains that state whenever the next action changes. Check a sample against real incident threads and have Mia review the report by next week.
- **Why:** Knowing who needs to act next helps managers spot blocked work. Even a beautifully formatted report is useless if its underlying information is wrong.
- **Success:** Each open incident has a clear next-action owner and the report agrees with actual cases.

**Say:** “I first agree what we want to measure and who updates it, then create and validate the report.”

## Morning timeline and communications

| Time | Plan |
| --- | --- |
| 07:30 | Acknowledge Ana, check immediate leak response, coordinate with IT about Lighthouse. |
| 07:35 | Message Pedro. Ana and Pedro begin assigning WhatsApp chats. Escalate the access risk to IT and Mia in parallel. IT's incident export becomes available. |
| By 07:45 | Prepare and review the incident handover from Slack. Support the day team. Q7 arrives. |
| By 07:55 | Update Ana on recovery progress, even if the board is still being restored. |
| From 08:00 | Confirm the board and routing results, continue manual support if needed, handle Q7 and delegate Q8 when it arrives at 08:05. |
| By 09:00 / noon | The day team coordinates the two apartment access calls before the plumber visit. Rui confirms the Heating tag by noon. |

**Why Ana and Pedro?** They lead the teams that need immediate help. Ana needs reliable information for the shift change. Pedro needs a plan for the 64 waiting conversations. Both messages give them something they can act on immediately, even while I work on the software.

**What about the attachments?** They describe useful documents I would prepare in the live scenario. I can prepare the incident handover once the Slack export is available. The case study gives a WhatsApp backlog count of 64, so the individual chat list would come from the live Front queue and be reviewed by the leads. Use approved AI tools for these tasks and share only necessary guest information. Nobody needs to wait for a sheet to begin assigning chats.

## Terms to know

| Term | Simple meaning |
| --- | --- |
| Incident | A guest or building problem that staff need to handle. |
| Handover | The outgoing team tells the next team what has happened and what remains to do. |
| Helpdesk / Front | One system where staff receive, assign and answer guest messages. |
| Triage / backlog | Sort work by importance and urgency / work that has accumulated without being completed. |
| Rule / routing | An instruction software follows / sending a message to the right team. |
| Poller / authentication | A program that checks for new data regularly / checking that a user or program has permission to access a system. |
| Export / import / backup | Save data to a file / load data from a file / keep a safe copy in case something goes wrong. |
| Rollback | Restore the previous working settings or data when a change fails, while preserving new work. |
| Offboarding / admin / shared login | Removing access when someone leaves / an account with powerful permissions / an account used by multiple people. |
| API key / workflow | A secret used by software to access another tool / a series of automated steps. |
| OTA | Online travel agency, such as Booking.com or Expedia, where guests book apartments. |
| Shift Plan / Apps Script | The staff schedule / Google's tool for adding automated steps to a spreadsheet. |
| Tag / ticket / inbox | A label for a guest conversation / a request needing action / a place where messages arrive. |
| Tidecast / dependency | The staffing forecast tool / another tool or process that relies on something I might change. |
| Waiting-on state / owner | Who must act next / the person responsible for maintaining the work. |

## Likely interview questions

| Question | Short answer |
| --- | --- |
| Why Q2 before Q1? | Q2 is the immediate guest-operations problem. Q1 helps fix its likely cause. I act on them together. |
| Why is Q6 urgent if Clara's ticket is closed? | Returning a laptop does not remove software access. Her admin rights and invoice assignments remain. Other leavers' accounts also affect important tools. |
| Why start Q7 before finishing the outage? | Somebody else can prepare the categories and tag mapping. Technical changes come after the risks and dependencies are reviewed. |
| Why fix the old automation for Q4 and Q3? | The existing tools already perform useful jobs. Testing a repair is faster and easier to verify before investing in a new system. |
| What if you miss the 08:00 board deadline? | Continue using Slack and the verified handover, tell the leads what is still pending, and avoid using an incomplete board as the source of truth. |
| How do you know the morning is under control? | Urgent incidents have owners and next actions, each waiting chat is assigned, new messages reach the right teams, and IT owns the access risks. |
| How did you use AI? | I used ChatGPT to challenge my priority decisions, review the brief and draft the response. I can explain each decision and check it against the supplied facts. |

[Return to the PDF submission source](case-study.md).
