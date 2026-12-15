FROM node:24-alpine
WORKDIR /app
COPY server.js push.js admin-anlegen.js ./
ENV NODE_ENV=production DB=/data/azubi.db SICHERUNG_ORDNER=/data/sicherung
USER node
EXPOSE 8790
CMD ["node", "--disable-warning=ExperimentalWarning", "server.js"]
