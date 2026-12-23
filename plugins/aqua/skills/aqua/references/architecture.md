# Architecture review

An optional step of a large feature: the user sees the possible designs as
diagrams, picks one, corrects it in plain words and approves it. Only then is
the plan written. It keeps a developer in charge of the shape of the system.

The script is `scripts/architecture.py` in this skill's directory (from a
stage skill: `"${CLAUDE_SKILL_DIR}/../aqua/scripts/architecture.py"`).

## When it runs

- **Never for a user who is not technical** (`local.technical` is `false`).
  Do not offer or mention it. Decide the design yourself and say it in one
  plain line. The script refuses to open a review for them.
- Never for a small change.
- Otherwise `local.architectureReview` decides: `always` runs it, `never`
  does not, `ask` or absent means ask with the other questions of the
  feature. Offer: yes, not this time, always, never. Recommend yes when the
  feature adds a service, a data store, an integration or a dependency
  between features, and "not this time" when it fits an existing pattern.
  Save only `always` or `never`
  (`aqua-state.py local set architectureReview '"always"'`).

**When a design waits for approval.** A design waits for the user's approval when all three hold: the queue item
that builds it is large, the user of this clone writes code
(`local.technical` is not `false`), and they want the review
(`local.architectureReview` is `always`, or they say yes when asked; never with
`never`). Then it is opened (`architecture.py open` or `map.py open`), and the
plugin's hook holds back that item's code on its branch until the user approves
or drops it. Nothing else waits.

A review the user did not want is not a skipped step. Leave it out of the
summary.

## The steps

It runs after `speckit-checklist` and before `speckit-plan`.

1. **Open.** `architecture.py open <id> <spec folder>`. From here on the
   plugin's hook holds back the feature's code until the user approves.
2. **Alternatives.** Ask the `architect` agent for them, or work them out
   yourself when there is none, from the spec and the code. Write
   `alternatives.md` in the spec folder. Two or three designs that really
   differ. When only one is sensible, write that one and say why. Never
   invent a weak option to fill the list.
3. **Show.** Run `architecture.py view <id>`. It parses every diagram with
   Mermaid; when it prints `PROBLEM`, fix the syntax and run it again before
   the user sees it. When it notes a partial check, see `map.md` ("Diagrams
   that draw") for the one question about downloading the library. Write diagrams as `map.md` ("Diagrams that draw") says:
   every label in double quotes. Then open the page it prints in the
   user's browser (`open`, `xdg-open` or `start`). When that is not
   possible, give the path. The page is read-only, and its diagrams need a
   network connection for the pinned Mermaid library; nothing about the
   project is sent. Then ask which design they want, your recommendation
   first. A mix ("B, without the queue") is an answer.
4. **Write the choice.** `architecture.md` in the spec folder holds the chosen
   design. In `alternatives.md`, mark every option chosen or rejected, with
   the user's reason.
5. **Correct.** For each change the user asks for, edit `architecture.md`, say
   in one or two lines what changed in the design ("removed the queue;
   `orders` now calls `payments` directly") and what follows from it, and run
   `view` again. When a request breaks a requirement or the structure rules,
   say so before you change anything. Repeat until they are happy.
6. **Approve.** Give the user the full command to run themselves, with the
   script's absolute path: `! python3 <path>/architecture.py approve <id>`
   (outside Claude Code, the same without `!`, in the project's folder). A
   "looks good" in the chat is not the approval, and the plugin's hook blocks
   the agent from approving. `drop` in place of `approve` goes on without the review.
7. **Structure.** A dependency between two features in the approved design that
   `crossFeature` lacks goes into the manifest the way `structure.md` says:
   the user allows that edit themselves.

The approval covers the file as it was. Any later edit to `architecture.md`
ends it and the plugin's hook holds the code back again. So when the plan or the code
turns out to need another design, stop, change `architecture.md`, say what
changed and why, and ask for a new approval. Never write the plan or code
around the approved design.

A feature continued in another clone has no approval there. When
its spec folder holds `architecture.md` and the queue item has no
`architectureApproved`, open the review in that clone too.

## With a product map

In a project with a map (`map.md`), `architecture.md` describes only this
change: what it adds to or changes in `system.md` and the flows it touches. A
feature built from flows the user already approved needs no review of its own
unless the plan needs a structure the map does not show. The rule above covers
the map's designs and `architecture.md` alike.

## The files

Both are committed, so what the security stack says about findings and what
`state.md` says about hosts and access holds here: name roles ("payment
provider", "customer database"), never addresses, accounts or weaknesses.

`alternatives.md`, one `## ` section per option:

````markdown
# Alternatives: <feature>

<What drives the choice, in two or three sentences.>

## A: <short name>

```mermaid
flowchart LR
  checkout["Checkout"] --> payments["Payments"]
  payments --> provider["Payment provider"]
```

- **Good at:** ...
- **Costs:** ...
- **Main risk:** ...
- **Pick it when:** ...
- **Decision:** open | chosen | rejected: <reason>
````

`architecture.md`:

- `# Architecture: <feature>` and what it does, in a few sentences
- one mermaid flowchart: the parts, data stores and outside systems, with a
  label on each arrow whose meaning is not plain. Mark what is new with
  `:::new` and `classDef new stroke-width:3px`. Split it when it grows past
  about 15 boxes.
- a sequence diagram only when the order of calls is the hard part
- **Parts:** a table of each part, what it does and the data it owns
- **Dependencies:** which part may use which
- **Decisions:** each with its reason and the requirement behind it
- **Left out:** what was considered and dropped on purpose
