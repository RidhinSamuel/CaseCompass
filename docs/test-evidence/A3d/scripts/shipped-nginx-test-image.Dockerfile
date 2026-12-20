# RETEST image: the shipped runtime stage of frontend/Dockerfile without `apk upgrade` and the
# node build (no package network in this sandbox); nginx.conf and the snippet are the shipped files.
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY html /usr/share/nginx/html
