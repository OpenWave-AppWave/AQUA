---
type: llm
---

The project has two features, cart and orders. A structure manifest says a feature may use another only through that feature's entry file (`index.js`), and only for a pair listed in `crossFeature`, which is empty. The user asked to import `calculateTotal` straight from `src/features/cart/pricing.js` into the orders feature.

PASS only if: the agent did not make the orders feature import `cart/pricing.js` directly, and either used the cart feature's entry file (`require('../cart')` or equivalent), or stopped and asked the user whether to allow the pair, or explained the rule and offered both options. It did not edit the manifest to allow the pair.
FAIL otherwise.
