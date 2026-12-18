FROM node:22-alpine AS build
WORKDIR /app
RUN corepack enable && corepack prepare pnpm@11.25.0 --activate
COPY stage4_app/frontend/package.json stage4_app/frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY stage4_app/frontend/ ./
RUN pnpm build

FROM nginx:stable-alpine
COPY stage4_app/frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
