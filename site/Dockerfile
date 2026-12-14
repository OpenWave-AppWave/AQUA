# syntax=docker/dockerfile:1
# Production image for the AQUA site (https://aqua.appwave.dev).
# Follows the Next.js with-docker example: standalone output, non-root user.
#
# Build from the repository root, not from site/: the docs show a "Last updated"
# date that Fumadocs reads from the git history, so the build needs it.
#   docker build -f site/Dockerfile -t aqua-site .
# site/Dockerfile.dockerignore keeps the context to .git and site/. A checkout
# without .git (Coolify removes it) gets the history from GitHub instead.

# Same Node major as site/.nvmrc: the lockfile is written by npm 11.
FROM node:24-alpine AS base
ENV NEXT_TELEMETRY_DISABLED=1

FROM base AS deps
WORKDIR /repo/site
COPY site/package.json site/package-lock.json ./
RUN npm ci

FROM base AS builder
RUN apk add --no-cache git
WORKDIR /repo
COPY . .
COPY --from=deps /repo/site/node_modules ./site/node_modules
# No .git in the context: fetch commits and trees only (no file contents) from
# the public repository. HEAD is the default branch, the one Coolify deploys;
# pass --build-arg SOURCE_COMMIT=<sha> to date another commit.
ARG GIT_HISTORY_URL=https://github.com/OpenWave-AppWave/AQUA.git
ARG SOURCE_COMMIT
RUN git config --global --add safe.directory /repo \
 && if [ ! -e .git ]; then \
      git clone --quiet --bare --filter=blob:none "$GIT_HISTORY_URL" .git \
      && git config core.bare false \
      && if [ -n "$SOURCE_COMMIT" ]; then git update-ref --no-deref HEAD "$SOURCE_COMMIT"; fi; \
    fi
WORKDIR /repo/site
RUN npm run build

FROM base AS runner
WORKDIR /app
ENV NODE_ENV=production \
    PORT=3000 \
    HOSTNAME=0.0.0.0
RUN addgroup -S -g 1001 nodejs && adduser -S -u 1001 -G nodejs nextjs
COPY --from=builder /repo/site/public ./public
COPY --from=builder --chown=nextjs:nodejs /repo/site/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /repo/site/.next/static ./.next/static
USER nextjs
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:3000/ || exit 1
CMD ["node", "server.js"]
