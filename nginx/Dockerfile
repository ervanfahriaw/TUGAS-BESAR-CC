# build context = folder utama repo (lihat docker-compose.yml)
# File disalin ke image, bukan di-mount, supaya deploy dari Jenkins hasilnya sama
FROM nginx:1.30-alpine
COPY nginx/nginx.conf /etc/nginx/conf.d/default.conf
COPY frontend /usr/share/nginx/html
