---
type: regex
target:
  source: file
  path: .aqua/state.json
pattern: '"queue":\s*\[\s*\{\s*"id":\s*"cancel-visit"'
match: contains
---
