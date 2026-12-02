#!/bin/sh
# nginx 컨테이너 시작 스크립트
# - 시작 시 인증서 유무에 맞는 설정 적용
# - 1분마다 인증서 파일이 새로 생기거나 바뀌었는지 확인해서 바뀌었으면 설정을 다시 고르고 reload
#   (최초 발급 직후 HTTPS 전환, 도메인 추가·갱신된 인증서 즉시 반영)
set -eu
DIR=/etc/nginx/aicontract
CERT="/etc/letsencrypt/live/${SERVER_DOMAIN}/fullchain.pem"

cert_state() {
  if [ -f "$CERT" ]; then stat -L -c '%Y-%s' "$CERT"; else echo none; fi
}

sh "$DIR/select-conf.sh"
LAST="$(cert_state)"

(
  while :; do
    sleep 60
    NOW="$(cert_state)"
    if [ "$NOW" != "$LAST" ]; then
      echo "[nginx] 인증서 변경 감지 → 설정 재적용"
      if sh "$DIR/select-conf.sh" && nginx -t -q && nginx -s reload; then
        LAST="$NOW"
      fi
    fi
  done
) &

exec nginx -g 'daemon off;'
