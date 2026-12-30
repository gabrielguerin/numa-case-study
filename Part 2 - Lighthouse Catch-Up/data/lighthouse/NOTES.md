# Lighthouse: notes

Marco Rossi, last touched August 2026. Sorry, never got round to proper docs.

## How it works

- Polls #incidents-lisbon, #incidents-porto and #incidents-seville every 2 minutes through the
  Slack app (conversations.history, oldest = last ts it has seen).
- When it starts, "last seen" is set to now. It does not look back.
- Every top-level message in those channels is a new incident. The id is `LH-` plus the next
  number, in the order the incidents were reported.
- Posts from the Helpdesk incident alert bot (helpdesk rule R09) are incidents too.
- Join and leave messages and the Standup reminder bot are ignored.
- Replies in a thread are updates on that incident.
- A reply that contains "resolved" sets status to resolved, and resolved_at to the time of the reply.
- Resolved incidents drop off the board after 7 days.

## Export and import

- `lighthouse export > board.json` dumps the board (that is the file format in this folder).
- `lighthouse import board.json` REPLACES the whole board with the file. There is no undo.
- Import does not check anything: not the ids, not the order, not duplicates.
- Import reads only the `incidents` list. The other top-level fields are ignored.
- After an import, the next id continues from the highest id on the board.
- Fields it doesn't know are kept and shown in the incident's detail view.
- Stop the poller before an import and start it after.

## To do

- alerting (uptime check only tells you the page loads)
- move off my account
