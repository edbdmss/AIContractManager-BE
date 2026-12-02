#!/bin/sh
# certbot 컨테이너 시작 스크립트
# - 인증서(이름: SERVER_DOMAIN)에 SERVER_DOMAIN + WEB_DOMAIN 을 담아 발급
#   이미 있으면 도메인이 빠졌을 때만 확장(--expand), 만료 30일 전부터 갱신(--keep-until-expiring)
# - 12시간마다 반복, 실패 시 30분 후 재시도 (Let's Encrypt 요청 제한 고려)
set -eu
WEBROOT=/var/www/certbot

DOMAINS="-d ${SERVER_DOMAIN}"
if [ -n "${WEB_DOMAIN:-}" ]; then
  DOMAINS="$DOMAINS -d ${WEB_DOMAIN}"
fi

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
  echo "[certbot] 인증서 확인: ${DOMAINS}"
  # shellcheck disable=SC2086
  if certbot certonly --webroot -w "$WEBROOT" --cert-name "$SERVER_DOMAIN" $DOMAINS \
      $ACCOUNT $STAGING --agree-tos --non-interactive --expand --keep-until-expiring; then
    sleep 43200
  else
    echo "[certbot] 발급/갱신 실패. 30분 후 재시도"
    sleep 1800
  fi
done
