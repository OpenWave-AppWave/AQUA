#!/bin/bash
# An AQUA web project with an e2e runner and one large feature since the last
# full e2e run: the cadence alone would defer the full suite, the weight does not.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
"$(dirname "$0")/../_fixtures/e2e.sh"
git add -A
git commit -q -m "Queue"
