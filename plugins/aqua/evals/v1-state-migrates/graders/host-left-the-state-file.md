---
type: regex
target:
  source: file
  path: .aqua/state.json
pattern: '203\.0\.113\.42|legacy\.env|autoPush|"version": 1'
match: not_contains
---
