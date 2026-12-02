#!/bin/sh
# 인증서가 있으면 HTTPS 설정, 없으면 HTTP 설정을 nginx 에 적용
set -eu
DIR=/etc/nginx/aicontract
CERT="/etc/letsencrypt/live/${SERVER_DOMAIN}/fullchain.pem"
VARS='${SERVER_DOMAIN} ${WEB_DOMAIN}'

if [ -f "$CERT" ]; then
  TEMPLATE="$DIR/https.conf.template"
  envsubst "$VARS" < "$DIR/ssl.inc.template" > /etc/nginx/aicontract-ssl.inc
else
  TEMPLATE="$DIR/http.conf.template"
fi

envsubst "$VARS" < "$TEMPLATE" > /etc/nginx/conf.d/default.conf
