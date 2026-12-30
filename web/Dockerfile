# The website. Build it from the top folder: docker build --file web/Dockerfile .
FROM node:26-trixie-slim@sha256:a74d637856659a6f5bb7e8e815a0c9c0be1901711ae0d0279c1e8a53e8d0c27e AS base

FROM base AS build
ENV NEXT_TELEMETRY_DISABLED=1 BRAINS_STANDALONE=1
WORKDIR /app
COPY package.json package-lock.json .npmrc ./
COPY web/package.json web/
RUN npm ci --workspace web --no-audit --no-fund
COPY web web
# Next.js writes this address into the build. It is a private name and no secret.
ARG BRAINS_API_URL=http://api.railway.internal:8000
RUN cd web && node ../node_modules/next/dist/bin/next build

FROM base
# Without HOSTNAME, it would listen on the container's own name only.
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
WORKDIR /app
COPY --from=build /app/web/.next/standalone ./
COPY --from=build /app/web/.next/static web/.next/static
COPY --from=build /app/web/public web/public
COPY web/start.ts web/
USER node
EXPOSE 3000
CMD ["node", "web/start.ts"]
