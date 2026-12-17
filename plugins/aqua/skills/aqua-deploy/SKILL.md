---
name: aqua-deploy
description: >
  AQUA stage 2: containerization and deployment setup. Decides whether the app
  runs in Docker, where and how it will be hosted, and collects access to the
  hosting accounts so the setup can be done for the user. Use after
  aqua-discover, or when the user wants to change how an AQUA project is
  containerized or deployed.
allowed-tools:
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/aqua-state.py" *)
---

# AQUA stage 2: containerization and deployment

First read `../aqua/references/protocol.md` and `../aqua/references/secrets.md`
(relative to this skill's directory), then `.aqua/state.json`.

**Adapted project** (`adapt` in the state). The deployment already exists
and `deploy` records it. Ask only about what the user wants to change, with
no minimum. If nothing changes, stop. If something does, there is no
`aqua-init` to build it: add the change to the front of `features.queue` as
a large feature, record the decisions, and stop.

With a user who is not technical (`local.technical` is `false`), decide
Docker, the target, building and the rest of sections 1 and 2 yourself from
the recommendation, and say each in one plain line. The 3 questions are then
what only they know: the most they want to pay for hosting a month, the
domain (do they own one, and which), whose account and card pays for the
hosting, and whether they want a test copy to check changes before
customers see them. In section 3 walk them through each sign-up or login
step by step, naming buttons as the service shows them.

## Does this stage apply?

It applies when the project runs somewhere as a service or needs a
reproducible environment: web apps, APIs, workers, bots, scheduled jobs, data
pipelines, anything with a database or other backing service, and projects a
team will run locally.

It usually does not apply to a pure library, a published CLI or a static
document. In that case ask the one thing that still matters (how it is
released: registry, binaries, nothing yet), record it, mark the stage
`skipped: <reason>` and move on.

## 1. Docker or not

Ask whether the user wants the application containerized with Docker. Give
your recommendation for this project and the reason in one line.

**Yes.** Continue with the containerization questions.

**No.** Ask how they will run and deploy it instead, so everything can be
prepared for that path: a platform that builds from the repo (Vercel,
Netlify, Cloudflare, Render, Railway, Fly), a VPS with a process manager,
serverless functions, a managed app service, an existing company platform.
Then ask the follow-up questions for that path.

## 2. Questions (minimum 3, always)

Ask at least 3 questions about containerization and deployment in this stage,
whichever branch was taken. The Docker question above does not count toward
the 3. Pick the ones that are open for this project:

- **Scope of containers**: only the app, or the app plus its backing services
  (database, cache, queue) through Compose for local development?
- **Environments**: local only for now, or also staging and production? Same
  image across all of them?
- **Target**: where does it run in production? Own VPS, a container platform,
  Kubernetes, a PaaS, serverless. Which provider and region?
- **Build and release**: who builds the image or bundle and where is it
  stored (GHCR, Docker Hub, provider registry)? Deploy on push, on tag or by
  hand?
- **Data**: managed database or self-hosted in a container? Backups and
  migrations on deploy?
- **Edge**: domain, TLS, reverse proxy (Caddy, Traefik, Nginx, the platform's
  own)?
- **Config and secrets**: env files, the platform's secret store, a vault?
- **Operations**: logs, health checks, restart policy, basic monitoring,
  expected load, budget ceiling per month.
- **Base image and hardening**: slim or distroless, non-root user, multi-stage
  build, image scanning in CI.

Research before asking where the answer depends on current pricing, limits or
platform support for the proposed stack. If the deployment target makes part
of the proposed stack a poor fit, say so now. Stage 3 finalises the stack.

## 3. Account access

Now ask for access to every hosting and infrastructure service that the
answers above brought in, so the setup can be done instead of described.
Follow `secrets.md` exactly: CLI login first, gitignored env file second,
pasted key last, narrowest scope, nothing echoed.

Make one request that lists, per service: what it is needed for, the scopes
required, and the variable name. Typical ones: host or cloud provider,
container registry, DNS provider, managed database, object storage, email or
SMS provider, error tracking, the git remote. Let the user skip any of them,
and for each skipped one note the manual steps they will need.

Verify each credential with a read-only call and report which services are
connected.

## 4. Record

Do not generate Dockerfiles or pipeline files here. The repo does not exist
yet. Stage 3 creates them from these decisions.

Write `deploy` to the state file: `containerized`, `target` (the kind of
host, such as `vps` or `fly`), `environments`, `secretsFile` and
`secretNames`, never values. Everything more specific (provider account,
region, host names, IPs, domains, registry, budget, access) goes to
`local.deploy.details` through `aqua-state.py` (see `state.md`), and the
answers of this stage go to `local.decisions`. Set `stages.deploy` to `done`
or `skipped`, give a short summary and continue to `aqua-init`.
