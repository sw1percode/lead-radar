# Serves the prebuilt dashboard (scripts/deploy.sh runs `pnpm build` first) and proxies /api/* to the API.
# Build context is the repo root; Dockerfile.dockerignore keeps it to the two paths used here.
FROM nginx:1.30.8-alpine
COPY infra/dashboard/nginx.conf /etc/nginx/conf.d/default.conf
COPY dashboard/dist /usr/share/nginx/html
