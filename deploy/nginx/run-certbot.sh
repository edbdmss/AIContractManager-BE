#!/bin/sh
# certbot 컨테이너 시작 스크립트
# - 인증서가 없으면 webroot 방식으로 최초 발급 (실패 시 30분 후 재시도: Let's Encrypt 요청 제한 고려)
# - 이후 12시간마다 갱신 확인 (만료 30일 전부터 실제 갱신)
set -eu
CERT="/etc/letsencrypt/live/${SERVER_DOMAIN}/fullchain.pem"
WEBROOT=/var/www/certbot

if [ -n "${CERTBOT_EMAIL:-}" ]; then
  ACCOUNT="--email ${CERTBOT_EMAIL}"
else
  ACCOUNT="--register-unsafely-without-email"
fi

STAGING=""
if [ "${CERTBOT_STAGING:-0}" = "1" ]; then
  STAGING="--staging"
fi

# nginx 가 80 포트를 열 때까지 잠시 대기
sleep 10

while :; do
  if [ ! -f "$CERT" ]; then
    echo "[certbot] ${SERVER_DOMAIN} 인증서 발급 시도"
    # shellcheck disable=SC2086
    if ! certbot certonly --webroot -w "$WEBROOT" -d "$SERVER_DOMAIN" \
        $ACCOUNT $STAGING --agree-tos --non-interactive --keep-until-expiring; then
      echo "[certbot] 발급 실패. 30분 후 재시도"
      sleep 1800
      continue
    fi
  fi

  certbot renew --webroot -w "$WEBROOT" --quiet || echo "[certbot] 갱신 확인 실패"
  sleep 43200
done
