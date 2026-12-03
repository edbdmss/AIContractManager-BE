#!/bin/bash
# 무중단(Blue-Green) 배포. CD 가 서버의 배포 폴더에서 실행합니다.
#   사용: bash deploy.sh <이미지 태그(커밋 SHA)>
#
# 1) 새 이미지를 먼저 받음 (실패하면 아무것도 바꾸지 않음)
# 2) backend 외 서비스(ai 등) 갱신. 서비스 중인 backend 는 그대로 둠
# 3) 쉬고 있는 색(blue/green)에 새 backend 를 띄우고 /actuator/health 가 200 이 될 때까지 대기
# 4) nginx 가 새 backend 로 보내도록 상태 파일을 바꾸고 reload (연결 끊김 없음)
# 5) 이전 backend 는 처리 중인 요청을 마치고 종료
# 새 backend 가 healthy 가 되지 못하면 nginx 를 바꾸지 않고, ai 도 이전 버전으로 되돌림
set -euo pipefail

NEW_TAG="${1:?이미지 태그를 넘겨 주세요}"
# 셸에 IMAGE_TAG 가 있으면 compose 가 .env 보다 우선하므로 지우고 항상 .env 기준으로 실행
unset IMAGE_TAG

COMPOSE="${COMPOSE:-docker compose -f docker-compose.prod.yml}"
PROJECT="$($COMPOSE config --format json | python3 -c 'import sys,json; print(json.load(sys.stdin)["name"])' 2>/dev/null || echo aicontract-prod)"
STATE=nginx-state
WAIT="${DEPLOY_WAIT:-300}"

log() { echo "[deploy $(date '+%H:%M:%S')] $*"; }

test -f .env || { echo "::error::.env 가 없습니다."; exit 1; }
# 웹 프론트 배포 폴더, DB 백업 폴더, nginx 상태 폴더 (Docker 가 root 소유로 만들지 않도록 미리 생성)
mkdir -p webroot/releases "$STATE"
mkdir -p backups && chmod 700 backups

set_tag() {
  if grep -q '^IMAGE_TAG=' .env; then sed -i "s/^IMAGE_TAG=.*/IMAGE_TAG=$1/" .env; else echo "IMAGE_TAG=$1" >> .env; fi
}
point_nginx() {  # $1 = 컨테이너 호스트 이름 (backend-blue, backend-green, backend)
  printf 'set $backend_upstream http://%s:8080;\n' "$1" > "$STATE/backend.inc.tmp"
  mv -f "$STATE/backend.inc.tmp" "$STATE/backend.inc"
}
reload_nginx() {
  $COMPOSE exec -T nginx sh -c 'sh /etc/nginx/aicontract/select-conf.sh && nginx -t -q && nginx -s reload'
}

PREV_TAG="$(grep '^IMAGE_TAG=' .env | cut -d= -f2- || true)"
ACTIVE="$(cat "$STATE/active" 2>/dev/null || true)"
case "$ACTIVE" in
  blue) NEXT=green ;;
  green) NEXT=blue ;;
  *) ACTIVE=""; NEXT=blue ;;
esac

# Blue-Green 이전의 단일 backend 컨테이너 (처음 전환할 때 한 번만)
LEGACY=""
if [ -z "$ACTIVE" ] && docker ps -a --format '{{.Names}}' | grep -qx "${PROJECT}-backend-1"; then
  LEGACY="${PROJECT}-backend-1"
  # nginx 가 다시 만들어져도 기존 backend 로 계속 보내도록 먼저 지정
  [ -f "$STATE/backend.inc" ] || point_nginx backend
fi
log "현재 ${ACTIVE:-${LEGACY:-없음}} → 새 버전은 backend-$NEXT ($NEW_TAG)"

# 1) 이미지 받기. 실패하면 .env 도 컨테이너도 그대로
IMAGE_TAG="$NEW_TAG" $COMPOSE pull ai "backend-$NEXT"
set_tag "$NEW_TAG"

rollback() {
  echo "::error::배포 실패 ($NEW_TAG): $1"
  $COMPOSE ps || true
  $COMPOSE logs --tail 100 "backend-$NEXT" ai || true
  $COMPOSE rm -sf "backend-$NEXT" || true
  if [ -n "$PREV_TAG" ] && [ "$PREV_TAG" != "$NEW_TAG" ]; then
    log "이전 버전($PREV_TAG)으로 되돌립니다. 서비스 중인 backend 는 바뀌지 않았습니다."
    set_tag "$PREV_TAG"
    $COMPOSE up -d --no-deps --wait --wait-timeout "$WAIT" ai || true
  fi
  exit 1
}

# 2) backend 외 서비스 갱신 (ai 이미지, compose 설정 변경 반영)
SERVICES="$($COMPOSE config --services | grep -v '^backend-' | tr '\n' ' ')"
# shellcheck disable=SC2086
$COMPOSE up -d --wait --wait-timeout "$WAIT" $SERVICES || rollback "backend 외 서비스 기동 실패"

# 3) 쉬고 있는 색에 새 backend 기동, healthy 대기
$COMPOSE rm -sf "backend-$NEXT" >/dev/null 2>&1 || true
$COMPOSE up -d --no-deps --wait --wait-timeout "$WAIT" "backend-$NEXT" || rollback "backend-$NEXT 헬스체크 실패"
log "backend-$NEXT healthy"

# 4) nginx 전환 (reload 는 기존 연결을 끊지 않음)
point_nginx "backend-$NEXT"
if ! reload_nginx; then
  if [ -n "$ACTIVE" ]; then point_nginx "backend-$ACTIVE"; elif [ -n "$LEGACY" ]; then point_nginx backend; fi
  reload_nginx || true
  rollback "nginx 전환 실패"
fi
echo "$NEXT" > "$STATE/active"
log "트래픽 전환 완료 → backend-$NEXT"

# 5) 이전 backend 종료 (graceful shutdown 으로 처리 중인 요청을 마침)
sleep 5
if [ -n "$ACTIVE" ]; then
  $COMPOSE stop -t 30 "backend-$ACTIVE" && $COMPOSE rm -f "backend-$ACTIVE"
elif [ -n "$LEGACY" ]; then
  docker stop -t 30 "$LEGACY" && docker rm "$LEGACY"
fi

$COMPOSE ps
[ "${DEPLOY_PRUNE:-1}" = 1 ] && docker image prune -f >/dev/null
log "배포 완료: $NEW_TAG (backend-$NEXT)"
