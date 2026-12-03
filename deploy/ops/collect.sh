#!/bin/bash
# 서버 상태 수집 (읽기 전용). Ops Monitor 워크플로우가 SSH 로 실행해서 결과를 분석합니다.
# 출력: "##섹션" 줄로 구분된 텍스트
#   ##PS        서비스<TAB>상태<TAB>헬스<TAB>재시작횟수
#   ##DISK      마운트<TAB>사용률(%)
#   ##MEM       전체MB<TAB>사용가능MB<TAB>swap전체MB
#   ##BACKUP    최신 백업 이름<TAB>경과 시간(시)
#   ##LOGS      최근 LOG_MINUTES 분 동안의 오류 로그 (서비스별 최대 40줄)
set -uo pipefail
cd ~ && cd "${DEPLOY_DIR:-aicontract}" || { echo "##ERROR"; echo "배포 폴더 없음"; exit 0; }
COMPOSE="docker compose -f docker-compose.prod.yml"
LOG_MINUTES="${LOG_MINUTES:-15}"

echo "##PS"
for id in $($COMPOSE ps -aq 2>/dev/null); do
  docker inspect -f '{{index .Config.Labels "com.docker.compose.service"}}	{{.State.Status}}	{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}	{{.RestartCount}}' "$id"
done

echo "##DISK"
for m in / /mnt/backup; do
  mountpoint -q "$m" 2>/dev/null || [ "$m" = / ] || continue
  df -P "$m" | awk -v m="$m" 'NR==2 {gsub("%","",$5); print m "\t" $5}'
done

echo "##MEM"
free -m | awk '/^Mem:/ {t=$2; a=$7} /^Swap:/ {s=$2} END {print t "\t" a "\t" s}'

echo "##BACKUP"
# 시간대와 무관하게 폴더 수정 시각(epoch)으로 경과 시간 계산
$COMPOSE exec -T db-backup sh -c '
  d=$(ls -1 /backups | grep "^20" | sort | tail -n 1)
  [ -n "$d" ] && printf "%s\t%s\n" "$d" $(( ($(date +%s) - $(stat -c %Y "/backups/$d")) / 3600 ))
' 2>/dev/null

echo "##LOGS"
for svc in backend-blue backend-green ai nginx mysql db-backup watcher; do
  $COMPOSE logs --no-color --no-log-prefix --since "${LOG_MINUTES}m" "$svc" 2>/dev/null \
    | grep -iE 'error|exception|fatal|outofmemory|killed|refused|timed? ?out|실패' \
    | grep -viE 'error_page|log_level' \
    | tail -n 40 | cut -c1-400 | sed "s/^/[$svc] /"
done
exit 0
