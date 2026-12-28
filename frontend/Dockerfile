FROM node:22-alpine AS base

WORKDIR /app
COPY package.json package-lock.json* ./
# npm ci installs exactly what package-lock.json records.
RUN npm ci

COPY . .
ARG NEXT_PUBLIC_API_URL=http://localhost/api/v1
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
# Read at build time: next.config.ts turns INTERNAL_API_URL into the /api/v1 and /media rewrites,
# which are written into the build (routes-manifest.json). Empty = no rewrites (nginx in compose).
ARG INTERNAL_API_URL=
ENV INTERNAL_API_URL=$INTERNAL_API_URL
# Also read at build time: the API's own address, where browsers send 3D files. The content security
# policy must allow it (PROD-117). Empty = the shop's own address.
ARG PUBLIC_API_ORIGIN=
ENV PUBLIC_API_ORIGIN=$PUBLIC_API_ORIGIN
ARG NEXT_PUBLIC_SITE_URL=
ENV NEXT_PUBLIC_SITE_URL=$NEXT_PUBLIC_SITE_URL
# Where errors in the visitor's browser are reported. Empty = nowhere (src/lib/reportError.ts).
ARG NEXT_PUBLIC_SENTRY_DSN=
# Optional business details for the footer, trust strip and structured data (src/lib/site.ts).
ARG NEXT_PUBLIC_CONTACT_EMAIL=
ARG NEXT_PUBLIC_CONTACT_PHONE=
ARG NEXT_PUBLIC_CONTACT_CITY=
ARG NEXT_PUBLIC_GSTIN=
ARG NEXT_PUBLIC_FREE_SHIPPING_THRESHOLD=
ARG NEXT_PUBLIC_SOCIAL_INSTAGRAM=
ARG NEXT_PUBLIC_SOCIAL_YOUTUBE=
ARG NEXT_PUBLIC_SOCIAL_LINKEDIN=
ARG NEXT_PUBLIC_SOCIAL_FACEBOOK=
ARG NEXT_PUBLIC_SOCIAL_X=
RUN npm run build

FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production \
    HOSTNAME=0.0.0.0 \
    PORT=3000

# The server only needs node: upgrade Alpine packages (e.g. busybox CVE-2026-124747),
# drop the bundled npm (all 35 HIGH/CRITICAL findings of the F4 image scan were in it),
# and run as the unprivileged "node" user.
RUN apk upgrade --no-cache && \
    rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack \
    /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack

COPY --from=base --chown=node:node /app/.next/standalone ./
COPY --from=base --chown=node:node /app/.next/static ./.next/static
COPY --from=base --chown=node:node /app/public ./public

USER node

EXPOSE 3000
CMD ["node", "server.js"]
