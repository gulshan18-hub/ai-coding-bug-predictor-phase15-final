# Multi-stage: build the static bundle with Node, serve it with nginx —
# the built image doesn't carry the whole node_modules tree.
FROM node:20-alpine AS build
WORKDIR /app
# Default keeps the same-origin relative path (correct for Docker Compose
# and local dev); override at build time for platforms like Render where
# frontend and backend don't share an origin — see api.ts.
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
