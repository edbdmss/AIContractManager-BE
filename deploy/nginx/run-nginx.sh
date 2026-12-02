#!/bin/sh
# nginx 컨테이너 시작 스크립트
# - 시작 시 인증서 유무에 맞는 설정 적용
# - 인증서가 없으면 30초마다, 있으면 6시간마다 설정을 다시 고르고 reload
#   (최초 발급 직후 HTTPS 로 자동 전환, 갱신된 인증서 자동 반영)
set -eu
DIR=/etc/nginx/aicontract
CERT="/etc/letsencrypt/live/${SERVER_DOMAIN}/fullchain.pem"

sh "$DIR/select-conf.sh"

(
  while :; do
    if [ -f "$CERT" ]; then sleep 21600; else sleep 30; fi
    sh "$DIR/select-conf.sh" && nginx -t -q && nginx -s reload
  done
) &

exec nginx -g 'daemon off;'
