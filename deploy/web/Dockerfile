# wm-cs Web 静态站镜像（M4-T4.4）：管理后台 + Widget 演示 + /api 反代（SSE 不缓冲）
# 构建（仓库根目录）：docker build -f deploy/web/Dockerfile -t wmcs/web:0.1.0 .
FROM node:22-bookworm-slim AS console
WORKDIR /src
COPY web-console/package.json web-console/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web-console/ ./
RUN npm run build

FROM node:22-bookworm-slim AS widget
WORKDIR /src
COPY web-widget/package.json web-widget/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web-widget/ ./
RUN npm run build

FROM nginx:1.27-alpine
# 官方镜像的 envsubst：/etc/nginx/templates/*.template → /etc/nginx/conf.d/*.conf
# 默认值适配 Docker compose（内嵌 DNS + 服务名）；K8s 里覆盖为 kube-dns 与 Service 地址
ENV NGINX_RESOLVER=127.0.0.11 \
    CS_UPSTREAM=http://cs-server:8080
COPY --from=console /src/dist /usr/share/nginx/html
COPY --from=widget /src/dist/widget.js /usr/share/nginx/html/widget/widget.js
COPY deploy/web/demo.html /usr/share/nginx/html/demo/index.html
COPY deploy/web/default.conf.template /etc/nginx/templates/default.conf.template
EXPOSE 80
