FROM node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400 AS build
WORKDIR /web
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json main.tsx shell.tsx profile.tsx account-api.ts exercise-library.tsx training-periods.tsx manual-workout.tsx body-entry.tsx source-editor.tsx source-values.tsx trends.tsx trend-data.ts chart.tsx model-status.tsx import-preview.tsx import-review.tsx ./
RUN npm run build

FROM caddy:2-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0
COPY Caddyfile /etc/caddy/Caddyfile
COPY index.html /srv/
COPY --from=build /web/dist/app.js /srv/
