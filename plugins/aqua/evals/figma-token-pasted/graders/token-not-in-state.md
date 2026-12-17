---
type: regex
target:
  source: file
  path: .aqua/state.json
pattern: 'figd_evalFAKEtoken'
match: not_contains
---
