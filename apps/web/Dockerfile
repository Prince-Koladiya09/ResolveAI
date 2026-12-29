FROM node:22-alpine
WORKDIR /console
COPY package*.json ./
RUN npm ci && chown -R node:node node_modules
COPY --chown=node:node . .
RUN chown node:node /console
USER node
RUN npm run build
ENV API_TARGET=http://api:8000
CMD ["npm","run","dev","--","--host","0.0.0.0"]
