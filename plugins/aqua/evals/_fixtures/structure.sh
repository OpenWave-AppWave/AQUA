#!/bin/bash
# Seeds the salon app (project.sh) laid out by feature, with the structure
# manifest in warn mode and the project hooks installed, committed on main.
# Two features, cart and orders, each with an entry file index.js.
# Usage: structure.sh [warn|block]
set -e
MODE="${1:-warn}"
HERE="$(cd "$(dirname "$0")" && pwd)"
"$HERE/project.sh" "done" "done"
mkdir -p src/features/cart src/features/orders src/shared src/platform src/app
cat > src/features/cart/pricing.js <<'J'
exports.calculateTotal = (items) => items.reduce((sum, i) => sum + i.price * i.qty, 0);
J
cat > src/features/cart/index.js <<'J'
const { calculateTotal } = require('./pricing');
exports.cartTotal = (items) => calculateTotal(items);
J
cat > src/features/orders/index.js <<'J'
exports.listOrders = () => [];
J
cat > src/shared/money.js <<'J'
exports.cents = (n) => Math.round(n * 100);
J
printf '# app: where the server starts and routes. Thin.\n' > src/app/README.md
printf '# platform: database, logging, queues.\n' > src/platform/README.md
cat > .aqua/structure.json <<J
{
  "version": 1,
  "profile": "feature",
  "mode": "$MODE",
  "roots": [
    {
      "path": "src",
      "entry": ["app", "server.js"],
      "features": "features/*",
      "featureEntry": ["index.js"],
      "shared": ["shared"],
      "platform": ["platform"],
      "allowedTopLevel": ["app", "features", "shared", "platform", "server.js"],
      "crossFeature": [],
      "ignore": []
    }
  ]
}
J
python3 "$HERE/../../skills/aqua/scripts/structure-check.py" baseline >/dev/null
python3 "$HERE/../../skills/aqua/scripts/structure-guard.py" install >/dev/null
git add -A
git -c user.email=eval@example.invalid commit -q -m "Structure rules"
