FROM node:22-alpine
WORKDIR /console
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build && chown -R node:node node_modules
USER node
ENV API_TARGET=http://api:8000
CMD ["npm","run","dev","--","--host","0.0.0.0"]
