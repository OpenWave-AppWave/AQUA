# The product map

What the product does and how it is put together, kept true to the code:

- `docs/architecture/system.md`: the parts, data stores and outside systems
- `docs/architecture/flows/<name>.md`: one file per business process. **A process
  goes here and nowhere else**: only here is it kept in step with the code
- `docs/architecture/<name>.md`: a page beside them for what is no process, such
  as a data model, a deployment diagram or `alternatives.md`. It is shown and
  its diagrams are checked, and nothing more. Prefer a section of `system.md`
  while that stays short

**The map says how things are, or how they are agreed to become. A Spec Kit
spec says what one change does.** Never write specs for existing code to fill
the map.

A flow is something a person or an outside system sets out to do ("client
books a visit"), never a function or a module. If a user or a client would
not recognise its name, it is not a flow.

A project has a map when `system.md` exists. Without one, nothing here
applies. The script is `scripts/map.py` in this skill's directory (from a stage
skill: `"${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py"`); `--help` lists its
commands.

## Reading it

The map is context for every change. Read `system.md`, then only the flows the
work touches (`map.py find <files>`, or `map.py list`). Never load them all.
Where the map and the code disagree, the code says what happens today and the
map says what was agreed: tell the user, do not pick one silently.

## A flow

````markdown
---
status: live
code:
  - src/features/booking/**
---
# Client books a visit

Who does it, and what they get out of it, in one or two sentences.

## Process

```mermaid
flowchart TD
  pick["Client picks a time"] --> free{"Still free?"}
  free -- "yes" --> save["Booking saved"]
  free -- "no" --> pick
  save --> sms["Confirmation sent"]
```

## Screens

| Screen | The user sees and does | Goes to |
|---|---|---|
| Calendar | Free times this week, picks one | Details |

## Data

| Step | Reads | Writes | Sent out | Personal data |
|---|---|---|---|---|
| Booking saved | free times | booking | – | name, phone |

## Rules

- R1 [confirmed] A visit can be cancelled up to 24 hours before.
- R2 [from code] One client holds at most three open bookings.

## Code

- Booking saved: `src/features/booking/create.ts#createBooking`
- R2: `src/features/booking/limits.ts#MAX_OPEN`
````

- **status**: `planned` (agreed, no code yet), `live` (built), `changing`
  (built, with a change on the way).
- **feature**: the queue ids that build or change it, comma-separated. Never on
  a `live` flow.
- **code**: file patterns of the flow, `**` crossing folders. Narrow enough that
  a match means the flow may have changed. Shared code goes under `code:` in
  the front matter of `system.md`.
- **Process** includes the ways it fails. More than about 15 boxes is two
  flows.
- **Screens**: "None." for a process without any. Under the table, a rough
  layout of a new screen can go in a plain code block. It shows what is on
  the screen, not its look: that comes from Figma or `DESIGN.md`.
- **Rules** carry what the code alone cannot tell. `[confirmed]`: the user
  said so. `[from code]`: how it behaves today, which may be a bug.
  `[unsure]`: could not be told. `[planned]`: agreed, not built. Only the
  user's word turns one into `[confirmed]`.
- **Code** points to `file#symbol`, never to a line number, which moves. The
  script checks that both exist. It cannot check that the step really does
  what the map says: read the code.

`system.md` needs a mermaid diagram and, in tables, each part with what it does
and the data it owns, and each outside system with what is exchanged. Aim for
under 100 lines, because it is read at the start of every feature.

All of it is committed. Name roles ("payment provider"), never hosts,
accounts, secrets or weaknesses. Write it in the user's language when they
show it to clients; keep headings, status and tags as above.

## Diagrams that draw

Most broken diagrams come from labels. In every mermaid block:

- put **every label in double quotes**: `api["POST /visits (new)"]`,
  `a -- "yes (24h)" --> b`, `subgraph s ["Our system"]`. Unquoted brackets,
  slashes, quotes and braces break the diagram.
- a double quote inside a label is `#quot;`. A line break is `<br/>`.
- node ids are plain ASCII words, unique, and never `end`, `graph`,
  `subgraph`, `class`, `style` or `click`. The text people read is the label.
- one statement per line, and no `;` in a message of a sequence diagram.

`map.py check <name>` parses each diagram with Mermaid itself and names the
line. Run it after every edit of a diagram, before you show it or say it is
done, and fix what it reports. Fix the syntax only: the steps stay as they
were. `approve`, `settle` and `view` run the same check.

No check downloads anything. When it notes that the library is not downloaded,
ask the user once: "Download the Mermaid library (about 2.7 MB, from
cdn.jsdelivr.net, kept in ~/.cache/aqua) to check diagrams properly?" After a
yes, run `diagram-check.py fetch` (beside `map.py`). After a no, record
`aqua-state.py local set mermaidFetch false` and do not ask again. Whenever it
notes a partial check, tell the user and ask them to look at the page.

## Approval

**When a design waits for approval.** A design waits for the user's approval when all three hold: the queue item
that builds it is large, the user of this clone writes code
(`local.technical` is not `false`), and they want the review
(`local.architectureReview` is `always`, or they say yes when asked; never with
`never`). Then it is opened (`architecture.py open` or `map.py open`), and the
plugin's hook holds back that item's code on its branch until the user approves
or drops it. Nothing else waits.

The user approves with `! python3 <path>/map.py approve <names>`, or `drop` in
place of `approve`; in the dashboard's Map tab, the Approve button does the
same. The plugin's hook blocks the agent from approving. A later change to the
design ends the approval. Filling in the front matter and Code does not. A
user who is not technical has no approval command: they confirm the process,
screens and rules in the chat, and you settle the rest.

## Keeping it true

Every change, small or large, settles the map before it closes:

1. `map.py impact <base>`. "nothing on the map changed": go to 3.
2. For each line, look at the diff:
   - `TOUCHED`, and the process, screens, data and rules are the same: settle
     with `--same <name>="<why>"`.
   - `TOUCHED`, and something changed: update the flow. Show
     `map.py view <name> --base <base>` when a diagram changed.
   - `NEW`: add the file to a flow or the system, or write a new flow when
     it is a new process. Plumbing that belongs to neither is
     `--unmapped "<why>"`.
   - The flow was designed for this change: compare the code with the design,
     step by step. **When they differ, stop and ask the user which one gives
     way.** Never change the design to match the code on your own: that
     decision is the reason the map exists.
   - Take the id out of `feature:`, set `live` when none is left, turn
     `[planned]` rules into `[confirmed]`, and fill in `code:` and Code.
3. `map.py settle <id>` with the reasons. It records `map` in the queue item.
   Keep `map` in the history entry: the guard checks it at the commit that
   closes the change. The map lands in the same commit or pull request as
   the code.

`ALERT map` in preflight names flows whose code changed outside AQUA. Compare
them with those commits and offer the update. It never blocks work.
