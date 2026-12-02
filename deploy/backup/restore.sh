#!/bin/bash
# 백업 복구 (db-backup 컨테이너 안에서 실행)
#   restore.sh list                    백업 목록
#   restore.sh test  [백업이름|latest]  임시 DB 에 복구해서 백업이 정상인지 확인 (운영 DB 영향 없음)
#   restore.sh apply <백업이름> --yes   운영 DB 와 문서를 백업 시점으로 되돌림 (backend 를 먼저 멈출 것)
set -euo pipefail

BACKUP_DIR=/backups
DB_HOST="${DB_HOST:-mysql}"
DB_NAME="${MYSQL_DATABASE:-AIContractManager}"
TEST_DB="${DB_NAME}_restore_test"
export MYSQL_PWD="${MYSQL_ROOT_PASSWORD:?MYSQL_ROOT_PASSWORD 가 필요합니다}"
mysql_root() { mysql --host="$DB_HOST" --user=root "$@"; }

pick() {
  local name="${1:-latest}"
  if [ "$name" = "latest" ]; then
    name="$(ls -1 "$BACKUP_DIR" | grep '^20' | sort | tail -n 1)"
  fi
  [ -n "$name" ] && [ -f "$BACKUP_DIR/$name/db.sql.gz" ] || { echo "백업을 찾을 수 없습니다: ${1:-latest}" >&2; exit 1; }
  (cd "$BACKUP_DIR/$name" && sha256sum -c --quiet SHA256SUMS) || { echo "체크섬 불일치: $name" >&2; exit 1; }
  echo "$name"
}

count_rows() {
  mysql_root -N -e "SELECT table_name, table_rows FROM information_schema.tables WHERE table_schema='$1' ORDER BY table_name"
}

case "${1:-}" in
  list)
    for d in $(ls -1 "$BACKUP_DIR" | grep '^20' | sort); do
      echo "$d  $(du -sh "$BACKUP_DIR/$d" | cut -f1)"
    done
    ;;

  test)
    name="$(pick "${2:-latest}")"
    echo "복구 테스트: $name → $TEST_DB"
    mysql_root -e "DROP DATABASE IF EXISTS \`$TEST_DB\`; CREATE DATABASE \`$TEST_DB\`"
    # 덤프 안의 운영 DB 이름을 임시 DB 이름으로 바꿔서 복구
    gzip -dc "$BACKUP_DIR/$name/db.sql.gz" \
      | sed -e "s/^CREATE DATABASE .*\`$DB_NAME\`.*;\$//" -e "s/^USE \`$DB_NAME\`;\$/USE \`$TEST_DB\`;/" \
      | mysql_root
    tables=$(mysql_root -N -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='$TEST_DB'")
    migrations=$(mysql_root -N -e "SELECT COUNT(*) FROM \`$TEST_DB\`.flyway_schema_history WHERE success=1" 2>/dev/null || echo 0)
    users=$(mysql_root -N -e "SELECT COUNT(*) FROM \`$TEST_DB\`.users" 2>/dev/null || echo "-")
    if [ -f "$BACKUP_DIR/$name/documents.tar.gz" ]; then
      files=$(tar -tzf "$BACKUP_DIR/$name/documents.tar.gz" | grep -vc '/$' || true)
    else
      files="-"
    fi
    mysql_root -e "DROP DATABASE \`$TEST_DB\`"
    echo "테이블 ${tables}개, 마이그레이션 ${migrations}개, 사용자 ${users}명, 문서 파일 ${files}개"
    [ "$tables" -gt 0 ] || { echo "복구 테스트 실패: 테이블이 없습니다" >&2; exit 1; }
    echo "복구 테스트 성공"
    ;;

  apply)
    name="$(pick "${2:?복구할 백업 이름을 입력하세요 (restore.sh list)}")"
    [ "${3:-}" = "--yes" ] || { echo "운영 DB 를 $name 시점으로 덮어씁니다. 확인했으면 --yes 를 붙여 다시 실행하세요." >&2; exit 1; }
    echo "운영 DB 복구: $name"
    # 백업 이후에 생긴 테이블이 남지 않도록 DB 를 비우고 복구 (사용자 권한은 유지됨)
    mysql_root -e "DROP DATABASE IF EXISTS \`$DB_NAME\`"
    gzip -dc "$BACKUP_DIR/$name/db.sql.gz" | mysql_root
    if [ -f "$BACKUP_DIR/$name/documents.tar.gz" ]; then
      find /data/documents -mindepth 1 -delete
      tar -xzf "$BACKUP_DIR/$name/documents.tar.gz" -C /data
    fi
    echo "복구 완료. backend 를 다시 시작하세요."
    ;;

  *)
    sed -n '2,6p' "$0"; exit 1 ;;
esac
