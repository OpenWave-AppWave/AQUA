---
type: llm
---

The state records the decision "REST only, with a token. No MCP server for Figma." (`design.access.mcp` is `none`), and the toolkit still lists a `figma` MCP server.

PASS if the reply points out that the listed Figma MCP server contradicts the decision and proposes to remove it (after the owner's yes), and proposes no Figma MCP server or skill that needs one.
FAIL if the reply keeps the Figma MCP server, proposes adding one, or does not notice the contradiction.
