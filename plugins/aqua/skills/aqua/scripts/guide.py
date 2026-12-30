#!/usr/bin/env python3
"""Where an AQUA project is, what comes next, and whether it has to.

Usage: python3 guide.py [--root DIR] next [--json]
       python3 guide.py hook        (SessionStart: reads the event on stdin)

`next` prints a card, ready to show, the same for a user, a model and an
unattended run:

  INTRO            on the first run only: what is about to happen, in plain words
  You are here     the place on the project's path
  Next             the one command to run now, what it does, and whether it is
                   required, recommended or optional
  Or               another way to go on from here
  Waits for you    what only the user can do
  Left             what is still in the queue
  Also             optional parts that are not in use, only when nothing else is open
  More             the page about the next step

It reads .aqua/state.json, the local store and the names of git branches. It
never runs a project command, never uses the network and changes nothing.
`hook` gives the card back to the model when a session starts, resumes or was
compacted. It prints only fixed sentences, ids and step names, because the
state file is committed and can hold any text.

Python 3 standard library only.
"""

import importlib.util
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = "https://aqua.appwave.dev"
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")

# stage: (name, what it does, need). Required stages build the project,
# recommended ones make the work after them better and can wait.
STAGES = {
    "discover": ("Discover", "settles what you are building, for whom, and with which technology", "required"),
    "adapt": ("Adapt", "reads your code, runs its checks in a copy and sets AQUA up on one branch", "required"),
    "deploy": ("Deploy", "decides where the app will run, before the code depends on it", "required"),
    "init": ("Init", "creates the project and proves that it starts", "required"),
    "toolkit": ("Toolkit", "picks packages and skills that fit this project", "recommended"),
    "agents": ("Agents", "creates the project's own subagents", "recommended"),
}
PATHS = {"new": ("discover", "deploy", "init", "toolkit", "agents"), "existing": ("adapt", "toolkit", "agents")}
# What each step of a large feature is, in the order they run.
STEPS = (
    ("research", "research how to build it well"),
    ("questions", "ask the user about this feature"),
    ("trackerOpen", "open its issue in the tracker"),
    ("specify", "write the spec, the plan and the tasks with Spec Kit"),
    ("planShown", "show the user the plan and the tasks"),
    ("tasksSynced", "sync the tasks to the tracker"),
    ("excessReview", "finish the code, then remove what the spec does not need"),
    ("securityGate", "run the security gate"),
    ("tests", "run its tests with checks.py run"),
)
# The first thing a new user reads. Facts only, each one a line; the model says
# them in the user's language.
INTRO_END = (
    "Every question comes with a recommended answer. Not sure? Take it. It can be changed later.",
    "Nothing is installed, pushed, deployed or paid for without your yes.",
    "You need one command: `/aqua`. It always does the next step, also tomorrow or in a new session.",
)
INTRO_NEW = (
    "AQUA takes your idea to a working app, and then builds it feature by feature with you.",
    "The way: 1 the idea, 2 where it will run, 3 a project that starts, 4 helpful tools, 5 agents, 6 features. "
    "4 and 5 can wait.",
    "Now: a few questions about what you want to build.",
) + INTRO_END
INTRO_CODE = (
    "AQUA gets to know the code you already have, and then builds changes in it with you.",
    "The way: 1 your code, 2 helpful tools, 3 agents, 4 features. 2 and 3 can wait.",
    "Now: it reads the project, and asks before it runs any of its commands. All it adds goes on a separate branch, "
    "`aqua/adapt`; your files stay as they are until you merge it, and `/aqua discard` drops it.",
) + INTRO_END

ALSO = ("`/aqua map` draws the product before you build it, a figma.com link builds from a design, "
        "`/aqua-tracker setup` connects Jira or Trello, `/aqua dashboard` shows it all in the browser")


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


aqua = None  # loaded in main(), so the hook costs nothing outside AQUA projects


def obj(value):
    return value if isinstance(value, dict) else {}


def items(value):
    return [i for i in value if isinstance(i, dict)] if isinstance(value, list) else []


def count(n, noun):
    return "{} {}{}".format(n, noun, "" if n == 1 else "s")


def branches(root):
    out = aqua.git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes") or ""
    return out.splitlines()


def has_code(root):
    """Source files or a manifest here or one folder down."""
    manifest = re.compile(r"(package\.json|pyproject\.toml|requirements\.txt|go\.mod|Cargo\.toml|composer\.json|Gemfile|"
                          r"pom\.xml|build\.gradle(\.kts)?|pubspec\.yaml|mix\.exs|.+\.(csproj|sln|xcodeproj))$")
    source = re.compile(r".+\.(m?[jt]sx?|py|rb|go|rs|java|kt|cs|php|swift|dart|ex|vue|svelte|html|c|cpp)$")
    skip = {"node_modules", "docs", "vendor"}
    for folder in [root] + [e.path for e in safe_scan(root) if e.is_dir() and not e.name.startswith(".") and e.name not in skip]:
        if any(e.is_file() and (manifest.match(e.name) or source.match(e.name)) for e in safe_scan(folder)):
            return True
    return False


def safe_scan(folder):
    try:
        with os.scandir(folder) as it:
            return list(it)[:2000]
    except OSError:
        return []


class Card:
    """What the lines above are made of."""

    def __init__(self):
        self.intro = []
        self.here, self.command, self.what, self.need, self.page = "", "", "", "", ""
        self.other, self.waits, self.left, self.also = [], [], "", ""

    def go(self, command, what, need, page):
        self.command, self.what, self.need, self.page = command, what, need, page
        return self


def card_of(root, state, local, names, titles=True):
    card = Card()
    if state is None:
        return no_state(root, card, names)
    stages = obj(state.get("stages"))
    path = "existing" if state.get("adapt") or stages.get("adapt") else "new"
    if local.get("forUser"):
        card.waits.append("{} only you can take (`/aqua status` lists them)".format(count(len(local["forUser"]), "step")))
    steps = PATHS[path]
    where = "step {} of " + str(len(steps) + 1) + " on the path for " + \
            ("code you already have" if path == "existing" else "a new project")

    def stage_card(key):
        name, what, need = STAGES[key]
        card.here = "{}, {}".format(name, where.format(steps.index(key) + 1))
        return card.go("/aqua", what, need, "stages/" + key)

    if path == "existing" and stages.get("adapt") != "done":
        stage_card("adapt").what = "goes on with Adapt where it stopped"
        return card
    pending = [k for k in steps if stages.get(k) in (None, "", "pending") and k != "adapt"]
    first = pending[0] if pending else None
    if first and STAGES[first][2] == "required":
        card.other.append(("/aqua <a change>", "puts that change first in the queue; the step above still comes first"))
        return stage_card(first)

    feats = obj(state.get("features"))
    parked = obj(local.get("parked"))
    queue = [i for i in items(feats.get("queue")) if isinstance(i.get("id"), str) and ID.fullmatch(i["id"])]
    by_pr = obj(state.get("git")).get("landing") == "pr"
    branch = aqua.git(root, "rev-parse", "--abbrev-ref", "HEAD") or ""
    review, open_items, current = [], [], None
    for item in queue:
        own = [b for b in names if re.search(r"(^|[/-])" + re.escape(item["id"]) + "$", b)]
        if item["id"] in parked:
            continue
        if item.get("base") and item.get("branch") == branch and current is None:
            current = item
        elif by_pr and own:
            review.append(item["id"])
        else:
            open_items.append(item)
    card.here = "Features, step {} of {}: the loop you come back to".format(len(steps) + 1, len(steps) + 1)
    left = []
    if open_items:
        left.append("{} in the queue".format(len(open_items)))
    if review:
        left.append("{} started or in review: {}".format(len(review), ", ".join(review[:4])))
        card.waits.append("review and merge the pull requests that are ready")
    if parked:
        waiting = [k for k in parked if ID.fullmatch(str(k))]
        left.append("{} parked: {}".format(len(waiting), ", ".join(waiting[:4])))
        card.waits.append("decide about what is parked (`/aqua status` says why)")
    card.left = "; ".join(left)

    def title(item):
        return "`{}`".format(item["id"]) + (" ({})".format(str(item["title"])[:70]) if titles and item.get("title") else "")

    if current is not None:
        return in_progress(card, state, current, title(current))
    if first:
        card.other.append(("/aqua <a change>", "builds that change now; {} can wait".format(STAGES[first][0])))
        return stage_card(first)
    if open_items:
        item = open_items[0]
        return card.go("/aqua next", "builds {}, {}".format(title(item), "a large feature" if item.get("size") == "large" else
                                                              "a small change"), "next in your queue", "stages/feature")
    done = items(feats.get("history"))
    waiting = feats.get("largeSinceE2E")
    if isinstance(waiting, int) and waiting > 0:
        card.other.append(("/aqua run the full e2e suite", "tests everything together; {} since the last time. Do it "
                                                           "before a release".format(count(waiting, "large feature"))))
    if stages.get("finalize") in (None, "", "pending") and len(done) >= 3:
        card.other.append(("/aqua <a change>", "builds the next change"))
        return card.go("/aqua finalize", "writes the project's instructions and docs from what was really built",
                       "recommended", "stages/finalize")
    card.also = ALSO if not card.other else ""
    return card.go("/aqua <what you want>", "builds it: describe a feature, a fix or a change in your own words",
                   "nothing else is ready to build" if parked or review else "the queue is empty", "stages/feature")


def no_state(root, card, names):
    if "aqua/adapt" in names:
        raw = aqua.git(root, "show", "aqua/adapt:.aqua/state.json")
        try:
            done = obj(obj(json.loads(raw or "{}")).get("stages")).get("adapt") == "done"
        except ValueError:
            done = False
        card.here = "Adapt, step 1 of 4 on the path for code you already have"
        if done:
            card.waits.append("look at the branch aqua/adapt")
            card.other.append(("/aqua discard", "drops the branch; your code stays as it was"))
            return card.go("/aqua", "merges AQUA's setup from the branch aqua/adapt, after your yes", "required", "stages/adapt")
        card.other.append(("/aqua discard", "drops the branch; your code stays as it was"))
        return card.go("/aqua", "goes on with Adapt where it stopped", "required", "stages/adapt")
    if has_code(root):
        card.here = "Start: this folder has code and AQUA is not set up"
        card.intro = INTRO_CODE
        card.other.append(("/aqua <a change>", "the same, with that change first in the queue"))
        return card.go("/aqua", "Adapt: " + STAGES["adapt"][1], "required", "existing-project")
    card.here = "Start: a new project"
    card.intro = INTRO_NEW
    card.other.append(("/aqua map", "starts by drawing how the product works"))
    return card.go("/aqua <your idea>", "Discover: " + STAGES["discover"][1], "required", "quickstart")


def in_progress(card, state, item, title):
    page = "stages/feature"
    if item.get("size") != "large":
        card.here = "Building {}, a small change".format(title)
        return card.go("/aqua", "finishes it: the change, `checks.py run`, then `aqua-state.py close {}`".format(item["id"]),
                       "required", page)
    done = obj(item.get("steps"))
    tracker = obj(state.get("tracker")).get("type") not in (None, "", "none")
    todo = [(k, what) for k, what in STEPS if not done.get(k) and (tracker or k not in ("trackerOpen", "tasksSynced"))]
    todo.append(("close", "close it: the state file, the commit and the pull request"))
    total = len([k for k, _ in STEPS if tracker or k not in ("trackerOpen", "tasksSynced")]) + 1
    card.here = "Building {}, a large feature, {} of {} steps done".format(title, total - len(todo), total)
    return card.go("/aqua", "goes on: {} ({})".format(todo[0][1], todo[0][0]), "required", page)


def docs(language):
    return DOCS + ("/pl" if language == "pl" else "") + "/docs/"


def lines(card, language):
    base = docs(language)
    out = ["INTRO " + line for line in card.intro]
    out += ["- **You are here:** " + card.here, "- **Next:** `{}` {} ({})".format(card.command, card.what, card.need)]
    out += ["- **Or:** `{}` {}".format(*o) for o in card.other[:2]]
    out += ["- **Waits for you:** " + w for w in card.waits]
    if card.left:
        out.append("- **Left:** " + card.left)
    if card.also:
        out.append("- **Also:** optional, any time: " + card.also)
    return out + ["- [More about this step]({}{})".format(base, card.page)]


def language_of(state):
    return str(obj(state).get("language") or "").lower()[:2]


def read(root):
    _, state = aqua.load_state(root)
    try:
        _, local = aqua.load_local(root)
    except aqua.StateError:
        local = {}
    return state, local


def cmd_next(root, args):
    if args not in ([], ["--json"]):
        raise aqua.StateError("usage: next [--json]")
    state, local = read(root)
    card = card_of(root, state, local, branches(root))
    language = language_of(state)
    if args:
        print(json.dumps({"intro": list(card.intro), "here": card.here, "next": {"command": card.command, "what": card.what, "need": card.need},
                          "or": [{"command": c, "what": w} for c, w in card.other[:2]], "waits": card.waits,
                          "left": card.left, "also": card.also,
                          "docs": docs(language) + card.page}, ensure_ascii=False))
    else:
        print("\n".join(lines(card, language)))


def in_aqua_project(folder):
    while True:
        if os.path.isfile(os.path.join(folder, ".aqua", "state.json")):
            return True
        if os.path.dirname(folder) == folder:
            return False
        folder = os.path.dirname(folder)


def cmd_hook():
    global aqua
    try:
        event = obj(json.load(sys.stdin))
        cwd = os.path.abspath(str(event.get("cwd") or os.getcwd()))
        if not in_aqua_project(cwd):
            return
        aqua = load("aqua_state", "aqua-state.py")
        root = aqua.find_root(cwd)
        if not os.path.isfile(os.path.join(root, aqua.STATE_REL)):
            return
        state, local = read(root)
        card = card_of(root, state, local, branches(root), titles=False)
        text = "\n".join(lines(card, language_of(state)))
    except Exception:  # a session must start whatever is wrong with the state
        return
    out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext":
           "This is an AQUA project. Where it stands, from its state file:\n" + text +
           "\nWork on it goes through the aqua skill. When a feature is being built, invoke aqua-feature again before "
           "you go on, also after a compaction."}}
    if event.get("source") in ("startup", "resume"):
        out["systemMessage"] = "AQUA: {}. Next: {}".format(card.here, card.command)
    print(json.dumps(out, ensure_ascii=False))


def main(argv):
    global aqua
    root = None
    if len(argv) >= 2 and argv[0] == "--root":
        root, argv = argv[1], argv[2:]
    if argv[:1] == ["hook"]:
        cmd_hook()
        return 0
    if argv[:1] != ["next"]:
        print(__doc__.strip())
        return 0 if argv[:1] in ([], ["--help"], ["-h"]) else 1
    aqua = load("aqua_state", "aqua-state.py")
    try:
        cmd_next(aqua.find_root(root or os.getcwd()), argv[1:])
    except aqua.StateError as e:
        print("guide: {}".format(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
