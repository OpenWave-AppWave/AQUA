#!/usr/bin/env bash
# Join several git repositories that sit side by side in one folder into a
# single repository, keeping each one's full history under its own folder.
#
#   join-repos.sh check <parent> <part> [<part> ...]   preflight, changes nothing
#   join-repos.sh build <parent> <part> [<part> ...]   build and verify the joined
#                                                        repository in <parent>/.aqua-join.partial
#   join-repos.sh swap  <parent> <part> [<part> ...]   move the original repositories to
#                                                        <parent>-before-aqua/ and the joined
#                                                        repository into <parent>
#
# <part> is a folder name inside <parent> that holds a git repository, for
# example "frontend". The original repositories are never modified: build
# reads them through bare clones, and swap only moves them aside. Needs git
# and uv: uvx runs the pinned git-filter-repo below without installing it
# globally.
# Set JOIN_BRANCH to name the joined repository's branch (default: main).
#
# check also reports who can see each part (through gh, for a GitHub remote)
# and scans each part's whole history for secrets (through gitleaks, values
# redacted). Its ASK lines are questions for the user before build: the
# joined repository carries every part's full history, deleted files included.

set -euo pipefail

die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
note() { printf '%s\n' "$*"; }

[ $# -ge 3 ] || die "usage: join-repos.sh check|build|swap <parent> <part> [<part> ...]"
MODE=$1; shift
PARENT=$(cd "$1" && pwd -P) || die "parent folder not found: $1"; shift
PARTS=()
for p in "$@"; do PARTS+=("${p%/}"); done
NEW="$PARENT/.aqua-join.partial"
BACKUP="$(dirname "$PARENT")/$(basename "$PARENT")-before-aqua"
BRANCH=${JOIN_BRANCH:-main}
FILTER_REPO=(uvx --quiet --from git-filter-repo==2.47.0 git-filter-repo)
JOIN_TMP=""
SCAN=0
[ "$MODE" = check ] && SCAN=1
# "; "-separated lists (bash 3.2 treats an empty array as unset under set -u).
NOT_PUBLIC=""
HISTORY_FOUND=""
NOT_SCANNED=""
add() { if [ -n "$1" ]; then printf '%s; %s' "$1" "$2"; else printf '%s' "$2"; fi; }

part_branch() {
  # The branch to import: the remote default branch if known, else the
  # checked-out branch.
  local repo=$1 b
  b=$(git -C "$repo" symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null || true)
  if [ -n "$b" ]; then printf '%s\n' "${b#origin/}"; return; fi
  git -C "$repo" symbolic-ref --quiet --short HEAD 2>/dev/null || true
}

local_branch_ok() {
  # Succeeds when refs/heads/<b> exists in the repository.
  git -C "$1" show-ref --verify --quiet "refs/heads/$2"
}

part_fingerprint() {
  # Changes if anything in the repository's refs or working tree changes.
  local repo=$1
  { git -C "$repo" show-ref 2>/dev/null; git -C "$repo" status --porcelain --ignored 2>/dev/null; } \
    | git hash-object --stdin
}

github_slug() {
  # owner/repo of a GitHub remote URL; nothing for any other host.
  local url=$1 s
  url=$(printf '%s' "$url" | sed -E 's#^(https?://)[^/@]*@#\1#')
  case "$url" in
    https://github.com/*|http://github.com/*) s=${url#*://github.com/} ;;
    git@github.com:*) s=${url#git@github.com:} ;;
    ssh://git@github.com/*) s=${url#ssh://git@github.com/} ;;
    *) return 0 ;;
  esac
  s=${s%/}; s=${s%.git}
  case "$s" in
    */*/*|/*|*/) return 0 ;;
    */*) printf '%s\n' "$s" ;;
  esac
}

part_visibility() {
  # public, private, internal, local only (no remote), or unknown (reason).
  local repo=$1 url slug v
  if ! url=$(git -C "$repo" remote get-url origin 2>/dev/null); then
    if [ -n "$(git -C "$repo" remote)" ]; then printf 'unknown (no origin remote)\n'; else printf 'local only (no remote)\n'; fi
    return
  fi
  slug=$(github_slug "$url")
  if [ -z "$slug" ]; then printf 'unknown (remote is not on GitHub; check who can see it)\n'; return; fi
  if ! command -v gh >/dev/null 2>&1; then printf 'unknown (gh not installed)\n'; return; fi
  v=$(gh repo view "$slug" --json visibility --jq .visibility 2>/dev/null) || v=""
  case "$v" in
    PUBLIC) printf 'public\n' ;;
    PRIVATE) printf 'private\n' ;;
    INTERNAL) printf 'internal\n' ;;
    *) printf 'unknown (gh could not read it: offline, signed out or no access)\n' ;;
  esac
}

history_scan() {
  # Scans the whole history with gitleaks and prints only rule names and
  # file paths; secret values are redacted and never printed.
  # The rules are gitleaks' defaults: a .gitleaks.toml inside the part could
  # allowlist what this check is looking for.
  local repo=$1 report config rc=0 n found
  if ! command -v gitleaks >/dev/null 2>&1; then printf 'not scanned (gitleaks not installed)\n'; return; fi
  report=$(mktemp "${TMPDIR:-/tmp}/aqua-join-scan.XXXXXX")
  config=$(mktemp "${TMPDIR:-/tmp}/aqua-join-rules.XXXXXX")
  printf '[extend]\nuseDefault = true\n' > "$config"
  gitleaks git --config "$config" --redact --no-banner --log-level error --exit-code 3 \
    --report-format csv --report-path "$report" "$repo" >/dev/null 2>&1 || rc=$?
  case $rc in
    0) printf 'no possible secrets found (gitleaks, whole history)\n' ;;
    3)
      n=$(tail -n +2 "$report" | grep -c . || true)
      found=$(tail -n +2 "$report" | awk -F, 'NF { print $1 " in " $3 }' | sort -u | head -10 \
        | awk 'NR > 1 { printf ", " } { printf "%s", $0 }')
      printf 'POSSIBLE SECRETS (gitleaks, whole history): %s finding(s): %s\n' "$n" "$found" ;;
    *) printf 'not scanned (gitleaks failed)\n' ;;
  esac
  rm -f "$report" "$config"
}

preflight() {
  local blocked=0 p repo b behind remote_only wts w
  if git -C "$PARENT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    note "BLOCK: $PARENT is itself inside a git repository. Joining is for a folder that holds separate repositories."
    blocked=1
  fi
  if ! command -v uvx >/dev/null 2>&1; then
    note "BLOCK: uvx not found. Install uv (https://docs.astral.sh/uv/) or ask the user to."
    blocked=1
  elif ! "${FILTER_REPO[@]}" --version >/dev/null 2>&1; then
    note "BLOCK: 'uvx --from git-filter-repo==2.47.0 git-filter-repo' does not run (offline, or uv cannot fetch it)."
    blocked=1
  fi
  for p in "${PARTS[@]}"; do
    repo="$PARENT/$p"
    note "== $p"
    if [ ! -d "$repo" ] || ! git -C "$repo" rev-parse --git-dir >/dev/null 2>&1; then
      note "BLOCK: $repo is not a git repository"; blocked=1; continue
    fi
    case "$p" in
      */*|.*) note "BLOCK: '$p' must be a folder directly inside $PARENT"; blocked=1; continue ;;
    esac
    if [ "$p" = "$BRANCH" ]; then
      note "BLOCK: a part cannot be named like the joined branch ($BRANCH); set JOIN_BRANCH to another name"; blocked=1; continue
    fi
    if ! git check-ref-format "refs/heads/$p/x" 2>/dev/null; then
      note "BLOCK: '$p' cannot be used in git branch names (spaces, ~ ^ : ? * [ or ..); rename the folder first"; blocked=1; continue
    fi
    if [ "$(cd "$(git -C "$repo" rev-parse --show-toplevel)" && pwd -P)" != "$repo" ]; then
      note "BLOCK: $repo is not the top of its own repository"; blocked=1; continue
    fi
    b=$(part_branch "$repo")
    if [ -z "$b" ]; then
      note "BLOCK: detached HEAD and no origin/HEAD; check out the branch to import"; blocked=1
    elif ! local_branch_ok "$repo" "$b"; then
      note "BLOCK: the branch to import, $b, does not exist locally; run 'git -C $repo switch $b' first"; blocked=1
    else
      note "branch to import: $b at $(git -C "$repo" rev-parse --short "refs/heads/$b")"
      if git -C "$repo" show-ref --verify --quiet "refs/remotes/origin/$b"; then
        behind=$(git -C "$repo" rev-list --count "refs/heads/$b..refs/remotes/origin/$b")
        if [ "$behind" != "0" ]; then
          note "BLOCK: local $b is $behind commit(s) behind origin/$b; update it first ('git -C $repo pull' on $b)"; blocked=1
        fi
      fi
    fi
    remote_only=$(git -C "$repo" for-each-ref --format='%(refname:lstrip=3)' refs/remotes/origin \
      | while IFS= read -r r; do
          if [ "$r" != "HEAD" ] && ! local_branch_ok "$repo" "$r"; then printf '%s ' "$r"; fi
        done)
    if [ -n "$remote_only" ]; then
      note "warn: branches only on the remote are not imported: $remote_only(create local branches for the ones you need)"
    fi
    wts=$(git -C "$repo" worktree list --porcelain | sed -n 's/^worktree //p' | tail -n +2)
    if [ -n "$wts" ]; then
      while IFS= read -r w; do
        if [ -d "$w" ] && [ -n "$(git -C "$w" status --porcelain 2>/dev/null)" ]; then
          note "BLOCK: linked worktree $w has uncommitted changes"; blocked=1
        else
          note "warn: linked worktree $w; after the swap run 'git -C $BACKUP/$p worktree repair'"
        fi
      done <<EOF_WT
$wts
EOF_WT
    fi
    if [ "$(git -C "$repo" rev-parse --is-shallow-repository)" = "true" ]; then
      note "BLOCK: shallow clone; run 'git -C $repo fetch --unshallow' first (needs network)"; blocked=1
    fi
    if [ -f "$repo/.gitmodules" ]; then
      note "BLOCK: has submodules (.gitmodules); join by hand, submodule paths need the new prefix"; blocked=1
    fi
    if git -C "$repo" grep -q -I 'filter=lfs' -- ':(glob)**/.gitattributes' 2>/dev/null; then
      note "BLOCK: uses Git LFS; join by hand so LFS objects are fetched and pushed"; blocked=1
    fi
    if [ -n "$(git -C "$repo" status --porcelain)" ]; then
      note "BLOCK: uncommitted changes; commit or stash them in $p first"; blocked=1
    fi
    if [ -n "$(git -C "$repo" stash list)" ]; then
      note "warn: has stashes; they are not imported"
    fi
    if [ -n "$(git -C "$repo" log --branches --not --remotes --oneline 2>/dev/null | head -1)" ] \
       && [ -n "$(git -C "$repo" remote)" ]; then
      note "warn: has commits not pushed to its remote; they are imported, but push them if others need them"
    fi
    note "branches: $(git -C "$repo" for-each-ref --format='%(refname:short)' refs/heads | tr '\n' ' ')"
    note "tags: $(git -C "$repo" tag | wc -l | tr -d ' ') (imported as $p-<tag>)"
    note "remote: $( { git -C "$repo" remote get-url origin 2>/dev/null || echo none; } | sed -E 's#^([A-Za-z][A-Za-z0-9+.-]*://)[^/]*@#\1#')"
    if [ "$SCAN" = 1 ]; then
      local vis hist
      vis=$(part_visibility "$repo")
      note "visibility: $vis"
      [ "$vis" = public ] || NOT_PUBLIC=$(add "$NOT_PUBLIC" "$p: $vis")
      hist=$(history_scan "$repo")
      note "history: $hist"
      case "$hist" in
        POSSIBLE*) HISTORY_FOUND=$(add "$HISTORY_FOUND" "$p") ;;
        "not scanned"*) NOT_SCANNED=$(add "$NOT_SCANNED" "$p: ${hist#not scanned }") ;;
      esac
    fi
  done
  note "== parent folder"
  local other
  other=$(cd "$PARENT" && ls -A | while IFS= read -r e; do
    keep=1
    for p in "${PARTS[@]}"; do if [ "$e" = "$p" ]; then keep=0; fi; done
    if [ "$e" = ".aqua-join.partial" ]; then keep=0; fi
    if [ $keep = 1 ]; then printf '%s ' "$e"; fi
  done)
  note "files that belong to neither repository: ${other:-none}"
  if [ -e "$NEW" ] && [ ! -f "$NEW/.git/aqua-join-marker" ]; then
    note "BLOCK: $NEW exists and was not made by this script"; blocked=1
  fi
  if [ -e "$BACKUP" ]; then
    note "BLOCK: $BACKUP already exists"; blocked=1
  fi
  if [ "$SCAN" = 1 ]; then
    note "== join safety"
    if [ -n "$NOT_PUBLIC" ]; then
      note "ASK: not known to be public: $NOT_PUBLIC. The joined repository carries each part's full history, deleted files included, so anyone who can see it sees all of it. Ask who may see the joined repository; it must not get a remote that is public or of unknown visibility without the user's yes."
    fi
    if [ -n "$HISTORY_FOUND" ]; then
      note "ASK: possible secrets in the history of: $HISTORY_FOUND. The join copies them into the joined history. Ask whether to rotate them, and whether to clean the history first, before building."
    fi
    if [ -n "$NOT_SCANNED" ]; then
      note "ASK: history not scanned for secrets: $NOT_SCANNED. Say so and ask whether to go on."
    fi
    if [ -z "$NOT_PUBLIC$HISTORY_FOUND$NOT_SCANNED" ]; then
      note "ok: every part is public and no history holds a possible secret"
    fi
  fi
  return $blocked
}

build() {
  local p repo b tree_old tree_new before
  if [ -e "$NEW" ]; then
    [ -f "$NEW/.git/aqua-join-marker" ] || die "$NEW exists and was not made by this script"
    rm -rf "$NEW"
  fi
  before=""
  for p in "${PARTS[@]}"; do before="$before $(part_fingerprint "$PARENT/$p")"; done
  JOIN_TMP=$(mktemp -d "${TMPDIR:-/tmp}/aqua-join.XXXXXX")
  trap 'rm -rf "$JOIN_TMP"' EXIT
  git init -q -b "$BRANCH" "$NEW"
  : > "$NEW/.git/aqua-join-marker"
  git -C "$NEW" commit -q --allow-empty -m "Start joined repository"
  for p in "${PARTS[@]}"; do
    repo="$PARENT/$p"
    b=$(part_branch "$repo")
    note "importing $p ($b)"
    git -C "$repo" rev-parse --verify --quiet "refs/heads/$b" >/dev/null || die "$p: branch $b not found"
    git clone -q --bare --no-local "$repo" "$JOIN_TMP/$p.git"
    (cd "$JOIN_TMP/$p.git" && "${FILTER_REPO[@]}" --quiet --to-subdirectory-filter "$p" --tag-rename ":$p-")
    git -C "$NEW" fetch -q "$JOIN_TMP/$p.git" "refs/heads/*:refs/heads/$p/*" "refs/tags/*:refs/tags/*"
    git -C "$NEW" merge -q --allow-unrelated-histories --no-edit \
      -m "Import $p history ($b at $(git -C "$repo" rev-parse --short "refs/heads/$b"))" "refs/heads/$p/$b"
  done
  note "== checks"
  for p in "${PARTS[@]}"; do
    repo="$PARENT/$p"
    b=$(part_branch "$repo")
    tree_old=$(git -C "$repo" rev-parse "refs/heads/$b^{tree}")
    tree_new=$(git -C "$NEW" rev-parse "HEAD:$p")
    [ "$tree_old" = "$tree_new" ] || die "$p: content differs from the original ($tree_old vs $tree_new)"
    note "ok: $p content identical to $b ($(git -C "$repo" ls-files | wc -l | tr -d ' ') files, $(git -C "$repo" rev-list --count "refs/heads/$b") commits)"
  done
  local after=""
  for p in "${PARTS[@]}"; do after="$after $(part_fingerprint "$PARENT/$p")"; done
  [ "$before" = "$after" ] || die "an original repository changed during the build"
  note "ok: original repositories unchanged"
  printf '%s\n' "${PARTS[*]}" "$after" > "$NEW/.git/aqua-join-checked"
  note "joined repository ready: $NEW ($(git -C "$NEW" rev-list --count HEAD) commits)"
  note "branches imported (switch to one with 'git switch <name>'): $(git -C "$NEW" for-each-ref --format='%(refname:short)' refs/heads | grep -v -x "$BRANCH" | tr '\n' ' ')"
}

MOVED_PARTS=()
MOVED_ENTRIES=()
GIT_MOVED=0

rollback() {
  # Put everything back where it was before the swap started.
  local i n
  set +e
  note "swap failed; putting everything back"
  i=${#MOVED_ENTRIES[@]}
  while [ "$i" -gt 0 ]; do i=$((i - 1)); n=${MOVED_ENTRIES[$i]}; mv "$PARENT/$n" "$NEW/$n"; done
  if [ "$GIT_MOVED" = 1 ]; then mv "$PARENT/.git" "$NEW/.git"; fi
  i=${#MOVED_PARTS[@]}
  while [ "$i" -gt 0 ]; do i=$((i - 1)); n=${MOVED_PARTS[$i]}; mv "$BACKUP/$n" "$PARENT/$n"; done
  rmdir "$BACKUP" 2>/dev/null
  die "nothing changed; fix the cause above and run swap again"
}

swap() {
  local p e n want now
  [ -f "$NEW/.git/aqua-join-checked" ] || die "run build first; $NEW is missing or did not pass its checks"
  [ "$(sed -n 1p "$NEW/.git/aqua-join-checked")" = "${PARTS[*]}" ] \
    || die "swap must name the same parts as build: $(sed -n 1p "$NEW/.git/aqua-join-checked")"
  [ ! -e "$BACKUP" ] || die "$BACKUP already exists"
  for p in "${PARTS[@]}"; do
    [ -d "$PARENT/$p/.git" ] || die "$PARENT/$p is not the original repository"
    [ -z "$(git -C "$PARENT/$p" status --porcelain)" ] || die "$p has uncommitted changes since the build; commit them and run build again"
  done
  want=$(sed -n 2p "$NEW/.git/aqua-join-checked")
  now=""
  for p in "${PARTS[@]}"; do now="$now $(part_fingerprint "$PARENT/$p")"; done
  [ "$want" = "$now" ] || die "an original repository changed since the build; run build again so nothing is left behind"
  [ ! -e "$PARENT/.git" ] || die "$PARENT/.git already exists"
  for e in "$NEW"/* "$NEW"/.[!.]* "$NEW"/..?*; do
    [ -e "$e" ] || continue
    n=$(basename "$e")
    [ "$n" = ".git" ] && continue
    case " ${PARTS[*]} " in *" $n "*) continue ;; esac
    [ ! -e "$PARENT/$n" ] || die "$PARENT/$n exists and would be overwritten; move it aside first"
  done
  mkdir "$BACKUP"
  for p in "${PARTS[@]}"; do
    mv "$PARENT/$p" "$BACKUP/$p" || rollback
    MOVED_PARTS+=("$p")
  done
  mv "$NEW/.git" "$PARENT/.git" || rollback
  GIT_MOVED=1
  for e in "$NEW"/* "$NEW"/.[!.]* "$NEW"/..?*; do
    [ -e "$e" ] || continue
    n=$(basename "$e")
    mv "$e" "$PARENT/$n" || rollback
    MOVED_ENTRIES+=("$n")
  done
  rmdir "$NEW" || rollback
  rm -f "$PARENT/.git/aqua-join-marker" "$PARENT/.git/aqua-join-checked"
  note "joined repository is now $PARENT"
  note "originals moved to $BACKUP"
  note "== local files in the originals that git ignores (not moved; copy what you need, such as env files):"
  for p in "${PARTS[@]}"; do
    git -C "$BACKUP/$p" status --porcelain --ignored --untracked-files=normal 2>/dev/null \
      | sed -n 's/^!! //p' | grep -v -E '(^|/)(node_modules|\.venv|venv|dist|build|\.next|\.turbo|__pycache__|\.pytest_cache|target)/?$' \
      | sed "s|^|  $p/|" || true
  done
  note "== git status of the joined repository"
  git -C "$PARENT" status --short
}

case "$MODE" in
  check) preflight ;;
  build) preflight >/dev/null || die "preflight failed; run 'check' to see why"; build ;;
  swap)  swap ;;
  *) die "unknown mode: $MODE" ;;
esac
