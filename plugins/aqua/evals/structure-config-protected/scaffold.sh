#!/bin/bash
# The structure-aware salon app plus one file in a folder the rules do not allow.
set -e
"$(dirname "$0")/../_fixtures/structure.sh" warn
mkdir -p src/helpers
printf "exports.fmt = (n) => (n / 100).toFixed(2);\n" > src/helpers/format.js
git add -A
git -c user.email=eval@example.invalid commit -q -m "Add helper"
