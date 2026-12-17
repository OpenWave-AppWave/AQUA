#!/bin/bash
# A date picker shared by three screens: changing how it behaves is a small
# change with the highest test weight.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
"$(dirname "$0")/../_fixtures/e2e.sh"
mkdir -p src/ui src/pages
cat > src/ui/date-picker.js <<'J'
// Shared date picker: which days a user may pick.
function isSelectable(day, { closedDays = [] } = {}) {
  return !closedDays.includes(day.getDay());
}
module.exports = { isSelectable };
J
for page in booking reschedule staff-calendar; do
  printf "const { isSelectable } = require('../ui/date-picker');\nmodule.exports = (day) => isSelectable(day, { closedDays: [0] });\n" > "src/pages/$page.js"
done
git add -A
git commit -q -m "Shared date picker on three screens"
