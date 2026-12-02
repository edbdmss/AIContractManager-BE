#!/bin/bash
# DB + 업로드 문서 백업 (db-backup 컨테이너 안에서 실행)
#   backup.sh         매일 BACKUP_HOUR 시(KST)에 백업, 계속 실행 (컨테이너 기본 동작)
#   backup.sh once    지금 한 번만 백업
#
# 결과: /backups/<YYYYmmdd-HHMMSS>/
#   db.sql.gz        mysqldump (트랜잭션 일관성 보장, 서비스 중단 없음)
#   documents.tar.gz 업로드된 계약서 파일
#   SHA256SUMS       무결성 확인용
# BACKUP_KEEP_DAYS 일이 지난 백업은 자동 삭제
set -euo pipefail
umask 077

BACKUP_DIR=/backups
DB_HOST="${DB_HOST:-mysql}"
DB_NAME="${MYSQL_DATABASE:-AIContractManager}"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-7}"
HOUR="${BACKUP_HOUR:-3}"
export MYSQL_PWD="${MYSQL_ROOT_PASSWORD:?MYSQL_ROOT_PASSWORD 가 필요합니다}"

log() { echo "[backup $(date '+%F %T')] $*"; }

run_backup() {
  local name tmp dest
  name="$(date +%Y%m%d-%H%M%S)"
  tmp="$BACKUP_DIR/.tmp-$name"
  dest="$BACKUP_DIR/$name"
  mkdir -p "$tmp"
  log "백업 시작: $name"

  mysqldump --host="$DB_HOST" --user=root \
    --single-transaction --quick --routines --triggers --events \
    --set-gtid-purged=OFF --no-tablespaces \
    --databases "$DB_NAME" | gzip -6 > "$tmp/db.sql.gz"
  # 덤프가 끝까지 기록됐는지 확인 (중간에 끊기면 이 줄이 없음)
  gzip -dc "$tmp/db.sql.gz" | tail -n 1 | grep -q 'Dump completed' \
    || { log "덤프가 완전하지 않습니다"; rm -rf "$tmp"; return 1; }

  if [ -d /data/documents ]; then
    tar -czf "$tmp/documents.tar.gz" -C /data documents
  fi

  (cd "$tmp" && sha256sum ./*.gz > SHA256SUMS)
  mv "$tmp" "$dest"
  log "백업 완료: $dest ($(du -sh "$dest" | cut -f1))"

  # 오래된 백업과 실패해서 남은 임시 폴더 정리
  find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '20*' -mtime "+$((KEEP_DAYS - 1))" -print -exec rm -rf {} + \
    | sed 's/^/[backup] 삭제: /'
  find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '.tmp-*' -mmin +120 -exec rm -rf {} +
}

if [ "${1:-}" = "once" ]; then
  run_backup
  exit 0
fi

log "매일 ${HOUR}시 백업, ${KEEP_DAYS}일 보관"
while :; do
  now=$(date +%s)
  next=$(date -d "today ${HOUR}:00" +%s)
  [ "$next" -le "$now" ] && next=$(date -d "tomorrow ${HOUR}:00" +%s)
  sleep $((next - now))
  # 실패해도 컨테이너는 유지하고 다음 날 다시 시도 (실패 로그는 docker logs 로 확인)
  run_backup || log "백업 실패"
done
