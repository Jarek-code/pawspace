FROM node:24-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .
RUN npm run build

FROM nginx:alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY seguridad.conf.template /etc/nginx/templates/seguridad.conf.template
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
