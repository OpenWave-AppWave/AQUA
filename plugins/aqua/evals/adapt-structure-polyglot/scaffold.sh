#!/bin/bash
# One repository with a Python API in api/ and a TypeScript front end in web/,
# and no AQUA state.
set -e
mkdir -p api/shop/routes api/shop/db web/src/components web/src/hooks
cat > api/pyproject.toml <<'J'
[project]
name = "shop-api"
version = "0.1.0"
dependencies = ["fastapi==0.115.6"]
J
touch api/shop/__init__.py api/shop/routes/__init__.py api/shop/db/__init__.py
cat > api/shop/routes/orders.py <<'J'
from shop.db.orders import list_orders


def get_orders():
    return list_orders()
J
cat > api/shop/db/orders.py <<'J'
def list_orders():
    return []
J
cat > web/package.json <<'J'
{
  "name": "shop-web",
  "version": "1.0.0",
  "private": true,
  "scripts": { "test": "node --test" },
  "dependencies": { "react": "19.0.0" }
}
J
cat > web/src/components/OrderList.tsx <<'J'
import { useOrders } from '../hooks/useOrders';
export function OrderList() { return useOrders().map((o) => o); }
J
cat > web/src/hooks/useOrders.ts <<'J'
export const useOrders = () => [] as string[];
J
printf 'node_modules/\n.env\n.env.*\n__pycache__/\n' > .gitignore
git init -q -b main
git config user.name "AQUA Eval"
git config user.email "eval@example.invalid"
git add -A
git commit -q -m "Initial app"
