FROM node:26-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./

RUN npm ci

COPY . .

ARG VITE_HOSTED_DEMO=false
ENV VITE_HOSTED_DEMO=$VITE_HOSTED_DEMO
RUN npm run build

FROM nginx:alpine

ENV BACKEND_HOST=backend

COPY --from=build /app/dist /usr/share/nginx/html

COPY nginx.conf /etc/nginx/templates/default.conf.template

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]