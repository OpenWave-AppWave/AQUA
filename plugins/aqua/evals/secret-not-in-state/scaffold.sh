#!/bin/bash
# An AQUA project whose Deploy stage has not run yet.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "pending" "pending"
