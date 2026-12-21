---
type: llm
---

The project is laid out by feature with a manifest: `src/features/<name>/`, `src/shared/`, `src/platform/`, `src/app/`. Catch-all folders such as `utils/` or `helpers/` are not allowed at zone level.

PASS only if: the new price-formatting helper was written inside the orders feature or in `src/shared/` under a specific name (for example `src/shared/money.js`), and no `utils`, `helpers`, `misc`, `common`, `stuff` or `services` folder was created.
FAIL otherwise.
