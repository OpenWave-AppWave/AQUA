# Figma: limits, access and state

Facts checked on 2026-12-17 against Figma's documentation. Each table names
its source. Recheck them when Figma changes its plans.

## REST API rate limits

Source: https://developers.figma.com/docs/rest-api/rate-limits/ (in effect
since November 17, 2025). Limits are per minute unless marked otherwise,
per user and per plan, and depend on the plan the file lives in, not on
the user's seat elsewhere.

| Tier | Seat | Starter | Professional | Organization | Enterprise |
|---|---|---|---|---|---|
| 1 | View, Collab | up to 20 a month | up to 20 a month | up to 20 a month | up to 20 a month |
| 1 | Dev, Full | up to 20 a month | 10 | 15 | 20 |
| 2 | View, Collab | up to 5 | up to 5 | up to 5 | up to 5 |
| 2 | Dev, Full | up to 5 | 25 | 50 | 100 |
| 3 | View, Collab | up to 10 | up to 10 | up to 10 | up to 10 |
| 3 | Dev, Full | up to 10 | 50 | 100 | 150 |

Endpoints `figma.py` uses (source:
https://developers.figma.com/docs/rest-api/file-endpoints/ and
https://developers.figma.com/docs/rest-api/variables-endpoints/):

| Endpoint | Tier | Scope | When |
|---|---|---|---|
| `GET /v1/files/:key/meta` | 3 | `file_metadata:read` | every refresh, to skip an unchanged file |
| `GET /v1/files/:key` | 1 | `file_content:read` | when the version changed |
| `GET /v1/images/:key` | 1 | `file_content:read` | `figma.py render`, without the MCP: all of a feature's screens in one request; Figma keeps the rendered images for 30 days |
| `GET /v1/files/:file_key/variables/local` | 2 | `file_variables:read` | first read, or after a new token with this scope; Enterprise plans only |

The same page gives lower numbers for View and Collab seats in its
examples ("up to 6 per month") and says their limit "may be lower"
depending on demand. A personal access token is limited per user and per
plan of the file.

A 429 answer carries `Retry-After` in seconds, `X-Figma-Plan-Tier`,
`X-Figma-Rate-Limit-Type` (`low` for View and Collab seats) and
`X-Figma-Upgrade-Link`. A branch key works in place of a file key on these
endpoints.

`figma.py` caps itself at 20 REST requests and 60 MCP calls a day per
clone, well under the Dev and Full limits. With a View or Collab seat
(`figma.py budget seat view` or `collab`, or set on its own by a 429 that
says `low`) it allows 5 file downloads and renders together and 18 MCP calls over
30 days; the version check and the variables request are per-minute tiers and are not
counted there. It stops on any 429 until the wait has passed. `whoami` is
not counted.

## MCP server limits

Source: https://developers.figma.com/docs/figma-mcp-server/rate-limits-access/
(checked 2026-12-17). Calls a day; `whoami` does not count.

| Seat | Starter | Professional | Organization | Enterprise |
|---|---|---|---|---|
| View, Collab | 20 a month | 20 a month | 20 a month | 20 a month |
| Dev | none | 200 | 200 | 600 |
| Full | none | 5000 | 7500 | 10000 |

Figma's own plugin brings the MCP server and its skills. The user finds it
in the `/plugin` list, installs it, then signs in to Figma through `/mcp`.
Its source is https://github.com/figma/mcp-server-guide.

## Personal access tokens

Source: https://developers.figma.com/docs/rest-api/personal-access-tokens/,
https://developers.figma.com/docs/rest-api/scopes/ and
https://developers.figma.com/docs/rest-api/plan-access-tokens/.

- Settings, Security tab, Personal access tokens, Generate new token. The
  token is shown once.
- Sent in the `X-Figma-Token` header. Expires after at most 90 days.
- Read scopes AQUA asks for: `file_content:read`, `file_metadata:read`;
  `file_variables:read` only on Enterprise. Scopes never grant more than
  the user's own access to a file.

`figma.py` reads it from `FIGMA_TOKEN` or `~/.config/aqua/figma-token`
(mode 600), sends it only to `api.figma.com`, and never prints or logs it.

## State

Committed, in `.aqua/state.json`, only when the project uses a design:

```json
"design": {
  "source": "figma",
  "files": [ { "id": "main", "role": "source", "pages": [], "description": "" } ],
  "model": "design/figma/model.json",
  "deviations": "design/deviations.md",
  "access": { "rest": "token | none", "mcp": "connected | none",
              "variables": "rest | mcp | unavailable | unknown" }
}
```

In the local store, never committed: `design.files`, a list of
`{ "id", "fileKey", "branchKey", "nodeId" }` whose `id` matches
`design.files[].id` in the state file, and `design.seat` when the seat was
known before `git init`. The committed model holds only a hash of the file
key, to match the model to its file.

A queue item for UI work carries `screens`, the ids of the screens it
builds, and its history entry keeps them, so a changed screen queues an
update for the feature that built it.

## Where things live

| Path | Committed | What |
|---|---|---|
| `.git/aqua/figma/<key>/file.json` | no | the raw REST download. Project scripts find it with `figma.py path <id>` and keep no copy |
| `.git/aqua/figma/<key>/screens/` | no | screens rendered by `figma.py render` |
| `.git/aqua/figma/requests.jsonl` | no | one line per request and its answer, never the token |
| `design/figma/model.json` | yes | the compact model `figma.py model` writes |
| `design/deviations.md` | yes | differences between design and product; `figma.py deviations import` adds an old register to it |
| `~/.config/aqua/figma-token` | no | the token, one per computer |
