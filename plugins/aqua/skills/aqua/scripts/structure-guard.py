#!/usr/bin/env python3
"""AQUA's structure hooks for a project: runs from the project's own
.claude/settings.json, so it works for teammates who do not have the plugin.

Hook use (the command in settings.json calls it with one word):
  pre   Before an edit or a Bash call. Exit 2 blocks, and stderr says why:
        - an edit to the manifest, its baseline, the hook scripts or a
          boundary tool's config, unless the user allowed it (see allow);
        - in "block" mode, a new file outside the declared zones;
        - a Bash command that would allow edits or re-record the baseline:
          only the user does that.
  post  After an edit. Runs the placement check on the edited file and
        returns what it found, so the agent fixes it in the same turn.
  stop  When the agent finishes. In "block" mode, a violation outside the
        baseline stops the turn until it is fixed; one repeat only, so it
        can never loop.

User use (in Claude Code, start the command with !, so the agent cannot run
it for itself):
  allow [MINUTES]   Let the agent edit the protected files for MINUTES
                    (default 30). The mark lives in the git directory.
  revoke            End it now.
  off [--reason TEXT]
                    Stop enforcing structure in this project: remove the three
                    hooks, .aqua/hooks/, the manifest and the baseline, and
                    record `structure.mode: off` in .aqua/state.json, so no
                    stage adds them again. To turn it back on, ask AQUA.

Setup use (a stage runs it, once per project and again after a plugin update):
  install [--local] Copy structure-guard.py and structure-check.py to
                    .aqua/hooks/ and add the three hooks to
                    .claude/settings.json, keeping every other key. With
                    --local the hooks go to .claude/settings.local.json,
                    which git ignores, for a project only one person uses.
  Put `--root DIR` before any word to work in another folder, such as the
  copy aqua-adapt works in.

Every error of its own lets the call run (exit 0). Nothing happens without
.aqua/structure.json. Python 3 standard library only.
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = ("structure-guard.py", "structure-check.py")
HOOK_DIR = os.path.join(".aqua", "hooks")
PROTECTED = [".aqua/structure.json", ".aqua/hooks/*", "**/eslint.config.*", "**/.eslintrc", "**/.eslintrc.*",
             "**/.dependency-cruiser.*", "**/.importlinter", "**/tach.toml"]
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
BASH_BLOCKS = re.compile(r"structure-guard\.py[\"']?\s+(?:--root\s+(?:\"[^\"]*\"|'[^']*'|\S+)\s+)?(?:allow|revoke|off)\b"
                         r"|structure-allow|baseline\s+--force")
DEFAULT_MINUTES = 30


def load_checker():
    spec = importlib.util.spec_from_file_location("structure_check", os.path.join(HERE, "structure-check.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git_dir(root):
    r = subprocess.run(["git", "-C", root, "rev-parse", "--git-common-dir"], capture_output=True, text=True)
    if r.returncode != 0:
        return os.path.join(root, ".aqua")
    return os.path.abspath(os.path.join(root, r.stdout.strip()))


def mark_path(root):
    return os.path.join(git_dir(root), "aqua", "structure-allow")


def allowed(root):
    try:
        with open(mark_path(root), encoding="utf-8") as f:
            return float(json.load(f).get("until", 0)) > time.time()
    except (OSError, ValueError, AttributeError, TypeError):
        return False


def protected(check, root, manifest, rel):
    patterns = list(PROTECTED)
    base = manifest.get("baseline")
    patterns.append(base if isinstance(base, str) and base else ".aqua/structure-baseline.json")
    patterns += [p for p in manifest.get("protect") or [] if isinstance(p, str)]
    return any(check.matches(p, rel) for p in patterns)


def read_event():
    try:
        data = json.load(sys.stdin)
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def edited_paths(event):
    tool_input = event.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        return []
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    return [path] if isinstance(path, str) and path else []


def context(event):
    """(checker module, root, manifest, rules) or None when the project has no usable manifest."""
    check = load_checker()
    start = event.get("cwd") if isinstance(event.get("cwd"), str) else os.getcwd()
    env_dir = os.environ.get("CLAUDE_PROJECT_DIR")
    root = check.find_root(env_dir or start) or check.find_root(start)
    if root is None:
        return None
    try:
        manifest = check.load_manifest(root)
    except check.Problem:
        return None
    if check.manifest_problems(manifest):
        return None
    return check, root, manifest, check.Rules(root, manifest)


def hook_pre(event):
    ctx = context(event)
    if ctx is None:
        return 0
    check, root, manifest, rules = ctx
    tool = event.get("tool_name")
    if tool == "Bash":
        command = (event.get("tool_input") or {}).get("command")
        if isinstance(command, str) and BASH_BLOCKS.search(command):
            print("AQUA structure: only the user allows edits to the structure files or re-records the baseline. "
                  "Ask them, and tell them to run it themselves (in Claude Code, start it with !): "
                  "`python3 .aqua/hooks/structure-guard.py allow`, or `structure-check.py baseline --force`.",
                  file=sys.stderr)
            return 2
        return 0
    if tool not in EDIT_TOOLS:
        return 0
    for path in edited_paths(event):
        rel = rules.rel(path)
        if rel is None:
            continue
        exists = os.path.exists(os.path.join(root, rel))
        if exists and protected(check, root, manifest, rel) and not allowed(root):
            print("AQUA structure: {} sets the project's structure rules, and loosening them is not a fix for a "
                  "violation. Fix the code. If the rule really has to change, ask the user; they allow it by running "
                  "`python3 .aqua/hooks/structure-guard.py allow` themselves (in Claude Code, start it with !)."
                  .format(rel), file=sys.stderr)
            return 2
        if not exists and rules.mode == "block":
            blocking = [v for v in rules.check_file(rel, read_lines=False) if v[0] in ("R1", "R7")]
            blocking = [v for v in blocking if (v[0], v[1]) not in rules.baseline]
            if blocking:
                rule, vpath, why, fix = blocking[0]
                print("AQUA structure: {} {}: {}. Fix: {}".format(rule, vpath, why, fix), file=sys.stderr)
                return 2
    return 0


def hook_post(event):
    ctx = context(event)
    if ctx is None:
        return 0
    check, root, manifest, rules = ctx
    lines = []
    for path in edited_paths(event):
        rel = rules.rel(path)
        if rel is None or not os.path.exists(os.path.join(root, rel)):
            continue
        for rule, vpath, why, fix in rules.check_file(rel):
            if rule in check.ERROR_RULES and (rule, vpath) in rules.baseline:
                continue
            lines.append("{} {}: {}. Fix: {}".format(rule, vpath, why, fix))
    if lines:
        print(json.dumps({"decision": "block", "reason": "AQUA structure, fix in this turn (mode {}):\n{}".format(
            rules.mode, "\n".join(lines))}))
    return 0


def hook_stop(event):
    ctx = context(event)
    if ctx is None or event.get("stop_hook_active"):
        return 0
    check, root, manifest, rules = ctx
    if rules.mode != "block":
        return 0
    files = check.source_files(root)
    found = []
    for rel in files:
        found += rules.check_file(rel, read_lines=False)
    found += rules.feature_entries(files)
    found = sorted(v for v in set(found) if v[0] in check.ERROR_RULES and (v[0], v[1]) not in rules.baseline)
    if found:
        lines = ["{} {}: {}. Fix: {}".format(*v) for v in found[:20]]
        print(json.dumps({"decision": "block", "reason": "AQUA structure: {} violation(s) outside the baseline. "
                          "Fix them before you finish:\n{}".format(len(found), "\n".join(lines))}))
    return 0


def command_for(word):
    return ('f="$CLAUDE_PROJECT_DIR/.aqua/hooks/structure-guard.py"; [ -f "$f" ] || exit 0; exec python3 "$f" ' + word)


def hook_entries():
    return {
        "PreToolUse": {"matcher": "Edit|Write|MultiEdit|NotebookEdit|Bash", "word": "pre"},
        "PostToolUse": {"matcher": "Edit|Write|MultiEdit|NotebookEdit", "word": "post"},
        "Stop": {"matcher": None, "word": "stop"},
    }


def ours(group):
    return any("structure-guard.py" in (h.get("command") or "") for h in (group.get("hooks") or []) if isinstance(h, dict))


def install(root, local=False):
    for name in SCRIPTS:
        if not os.path.exists(os.path.join(HERE, name)):
            print("structure-guard: {} is missing next to the guard".format(name), file=sys.stderr)
            return 1
    dest = os.path.join(root, HOOK_DIR)
    os.makedirs(dest, exist_ok=True)
    for name in SCRIPTS:
        if os.path.realpath(os.path.join(HERE, name)) != os.path.realpath(os.path.join(dest, name)):
            shutil.copyfile(os.path.join(HERE, name), os.path.join(dest, name))
        os.chmod(os.path.join(dest, name), 0o755)
    path = os.path.join(root, ".claude", "settings.local.json" if local else "settings.json")
    name = os.path.basename(path)
    try:
        with open(path, encoding="utf-8") as f:
            settings = json.load(f)
        if not isinstance(settings, dict):
            raise ValueError("not an object")
    except FileNotFoundError:
        settings = {}
    except (OSError, ValueError) as e:
        print("structure-guard: .claude/{} is not valid JSON ({}); fix it and run install again".format(name, e),
              file=sys.stderr)
        return 1
    hooks = settings.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        print("structure-guard: `hooks` in .claude/{} is not an object".format(name), file=sys.stderr)
        return 1
    for event, spec in hook_entries().items():
        current = hooks.get(event)
        groups = [g for g in (current if isinstance(current, list) else []) if isinstance(g, dict) and not ours(g)]
        group = {"hooks": [{"type": "command", "command": command_for(spec["word"]), "timeout": 20}]}
        if spec["matcher"]:
            group = {"matcher": spec["matcher"], **group}
        hooks[event] = groups + [group]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("installed: {} and {} in {}, hooks in .claude/{}".format(SCRIPTS[0], SCRIPTS[1], HOOK_DIR, name))
    return 0


def state_of(root):
    """(path, state) of .aqua/state.json; (path, None) when there is none."""
    path = os.path.join(root, ".aqua", "state.json")
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
    except FileNotFoundError:
        return path, None
    if not isinstance(state, dict):
        raise ValueError("not an object")
    return path, state


def is_off(root):
    try:
        state = state_of(root)[1] or {}
    except (OSError, ValueError):
        return False
    structure = state.get("structure")
    return isinstance(structure, dict) and structure.get("mode") == "off"


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def remove_hooks(settings):
    """Take AQUA's structure hooks out of a settings object. True if any were there."""
    hooks = settings.get("hooks")
    if not isinstance(hooks, dict):
        return False
    changed = False
    for event in list(hooks):
        if not isinstance(hooks[event], list):
            continue
        groups, kept, mine = hooks[event], [], False
        for group in groups:
            if not (isinstance(group, dict) and ours(group)):
                kept.append(group)
                continue
            changed = mine = True
            rest = [h for h in group["hooks"] if not (isinstance(h, dict) and ours({"hooks": [h]}))]
            if rest:  # someone added their own hook to our group: it stays
                kept.append(dict(group, hooks=rest))
        if mine and not kept:
            del hooks[event]
        elif mine:
            hooks[event] = kept
    if changed and not hooks:
        del settings["hooks"]
    return changed


def remove(root, reason):
    """Turn structure enforcement off and record it."""
    # Read everything first: a broken file stops the command before anything is removed.
    loaded = []
    for name in ("settings.json", "settings.local.json"):
        path = os.path.join(root, ".claude", name)
        try:
            with open(path, encoding="utf-8") as f:
                settings = json.load(f)
            if not isinstance(settings, dict):
                raise ValueError("not an object")
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as e:
            print("structure-guard: .claude/{} is not valid JSON ({}); fix it and run off again".format(name, e),
                  file=sys.stderr)
            return 1
        loaded.append((path, settings))
    try:
        spath, state = state_of(root)
    except (OSError, ValueError) as e:
        print("structure-guard: .aqua/state.json is not valid JSON ({}); fix it and run off again".format(e),
              file=sys.stderr)
        return 1

    done = []
    for path, settings in loaded:
        if remove_hooks(settings):
            write_json(path, settings)
            done.append("hooks in {}".format(os.path.relpath(path, root)))
    check = load_checker()
    manifest_path = os.path.join(root, check.MANIFEST)
    baseline = check.BASELINE_DEFAULT
    try:
        named = check.load_manifest(root).get("baseline")
        # The manifest names the file, and this command deletes it: only a JSON file inside .aqua/ goes.
        if isinstance(named, str) and os.path.normpath(named).startswith(".aqua" + os.sep) \
                and named.endswith(".json") and os.path.basename(named) not in ("state.json", "structure.json"):
            baseline = os.path.normpath(named)
    except check.Problem:
        pass
    files = [os.path.join(root, HOOK_DIR, n) for n in SCRIPTS] + [os.path.join(root, baseline), manifest_path,
                                                                  mark_path(root)]
    for path in files:
        if os.path.isfile(path):
            os.remove(path)
            if path != mark_path(root):
                done.append(os.path.relpath(path, root))
    try:
        os.rmdir(os.path.join(root, HOOK_DIR))
    except OSError:
        pass  # not there, or holds files of the project's own

    if state is None:
        print("structure-guard: no .aqua/state.json, so the choice is not recorded")
    else:
        state["structure"] = {"mode": "off", "reason": reason}
        write_json(spath, state)
        done.append("structure: off recorded in .aqua/state.json")
    print("off: " + ("; ".join(done) if done else "nothing to remove"))
    print("Commit these changes. Remove by hand what AQUA cannot: a CI step that runs structure-check.py, the "
          "boundary tool and its config if one was added, and the Structure section of .aqua/AQUA.md.")
    return 0


def project_root(start=None):
    check = load_checker()
    root = check.find_root(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    return check, root


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    start = None
    if argv[0] == "--root" and len(argv) > 2:
        start, argv = os.path.abspath(argv[1]), argv[2:]
    word = argv[0]
    if word in ("pre", "post", "stop"):
        try:
            event = read_event()
            return {"pre": hook_pre, "post": hook_post, "stop": hook_stop}[word](event)
        except Exception as e:  # fail open: a guard bug must never stop the agent
            print("structure-guard: internal error ({}: {}); not checking".format(type(e).__name__, e), file=sys.stderr)
            return 0
    check, root = project_root(start)
    if word == "off":
        args, reason = argv[1:], "the user's choice"
        if len(args) == 2 and args[0] == "--reason":
            reason, args = args[1], []
        if args:
            print("usage: structure-guard.py [--root DIR] off [--reason TEXT]", file=sys.stderr)
            return 1
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, cwd=start or os.getcwd())
        base = root or (top.stdout.strip() if top.returncode == 0 else start or os.getcwd())
        return remove(base, reason)
    if word == "install":
        extra = [a for a in argv[1:] if a != "--local"]
        if extra:
            print("usage: structure-guard.py [--root DIR] install [--local]", file=sys.stderr)
            return 1
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, cwd=start or os.getcwd())
        base = root or (top.stdout.strip() if top.returncode == 0 else start or os.getcwd())
        if is_off(base):
            print("structure-guard: this project turned structure off. Only if the user asked to turn it on, remove "
                  "`structure` from .aqua/state.json and run install again.", file=sys.stderr)
            return 1
        return install(base, "--local" in argv[1:])
    if root is None:
        print("structure-guard: no .aqua/structure.json here", file=sys.stderr)
        return 1
    if word == "allow":
        minutes = DEFAULT_MINUTES
        if len(argv) > 1:
            if not argv[1].isdigit() or not 0 < int(argv[1]) <= 240:
                print("usage: structure-guard.py allow [MINUTES, 1 to 240]", file=sys.stderr)
                return 1
            minutes = int(argv[1])
        path = mark_path(root)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"until": time.time() + minutes * 60}, f)
        print("allowed: the agent may edit the structure files for {} minutes. `revoke` ends it.".format(minutes))
        return 0
    if word == "revoke":
        try:
            os.remove(mark_path(root))
        except OSError:
            pass
        print("revoked")
        return 0
    print("usage: structure-guard.py [--root DIR] pre | post | stop | allow [MINUTES] | revoke | off [--reason TEXT] "
          "| install [--local]",
          file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
