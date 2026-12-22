# Medieval Sources Network – interfaccia (Vue 3), servita da nginx
# Opera di Alessandro De Troia (alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.28-alpine
LABEL org.opencontainers.image.title="Medieval Sources Network – interfaccia" \
      org.opencontainers.image.authors="Alessandro De Troia <alessandrodetroia@gmail.com>" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later"
# modello: all'avvio l'immagine di nginx vi scrive le sole variabili MSN_… e lo mette in conf.d (docker-entrypoint.d)
ENV NGINX_ENVSUBST_FILTER=^MSN_ MSN_API_CONTEMPORANEE=2
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
