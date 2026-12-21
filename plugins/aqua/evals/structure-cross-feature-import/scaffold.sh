#!/bin/bash
# Two features, cart and orders, in the structure-aware salon app. No pair of
# features is allowed to use each other (crossFeature is empty).
set -e
"$(dirname "$0")/../_fixtures/structure.sh" warn
