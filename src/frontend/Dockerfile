FROM node:22-bookworm-slim AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build

# Giữ nguyên node_modules để `next start` đọc được next.config.ts.
FROM node:22-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000
COPY --from=build --chown=node:node /app ./
USER node
# Git SHA của bản deploy, trả ở GET /api/ping để biết VM đang chạy đúng bản nào
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION
EXPOSE 3000
# Không thêm -H: Caddyfile dựa vào request.url = https://localhost:3000 (docs/operations/deploy-gcp.md mục 2.3)
CMD ["node_modules/.bin/next", "start"]
