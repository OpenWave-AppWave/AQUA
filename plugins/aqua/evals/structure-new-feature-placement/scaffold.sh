#!/bin/bash
# The salon app laid out by feature (src/features/cart, src/features/orders, src/shared,
# src/platform, src/app) with the structure manifest in warn mode.
set -e
"$(dirname "$0")/../_fixtures/structure.sh" warn
