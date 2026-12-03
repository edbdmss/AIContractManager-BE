"""컨테이너 이벤트 감시 + 자동 복구 (watcher 컨테이너에서 실행).

Docker 이벤트를 실시간으로 받아서
  - 컨테이너가 죽으면(비정상 종료, OOM, 수동 중지) 즉시 Slack 알림
  - 헬스체크가 unhealthy 가 되면 자동 재시작(자동 복구) 후 Slack 알림
  - 다시 정상이 되면 복구 알림
배포 때처럼 컨테이너가 교체(삭제 후 재생성)되는 경우는 알리지 않습니다.

환경 변수
  SLACK_WEBHOOK_URL   비어 있으면 알림 없이 로그만 남김
  COMPOSE_PROJECT     감시할 compose 프로젝트 (기본 aicontract-prod)
  HEAL_MAX            컨테이너별 자동 재시작 최대 횟수 (HEAL_WINDOW 초 안에서, 기본 3)
  HEAL_WINDOW         자동 재시작 횟수를 세는 구간 (기본 1800초)
  DECIDE_DELAY        종료 후 판정까지 기다리는 시간 (기본 8초, 재생성·자동 재시작 여부 확인용)
표준 라이브러리만 사용합니다.
"""

from __future__ import annotations

import http.client
import json
import os
import socket
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

SOCK = "/var/run/docker.sock"
PROJECT = os.environ.get("COMPOSE_PROJECT", "aicontract-prod")
WEBHOOK = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
HEAL_MAX = int(os.environ.get("HEAL_MAX", "3"))
HEAL_WINDOW = int(os.environ.get("HEAL_WINDOW", "1800"))
DECIDE_DELAY = float(os.environ.get("DECIDE_DELAY", "8"))
KST = timezone(timedelta(hours=9))
SELF = {"watcher"}

# 컨테이너 id → 최근 kill 신호 시각 (사람이나 compose 가 멈춘 것인지 구분)
kills: dict[str, float] = {}
# 서비스 → 최근 자동 재시작 시각 목록
heals: dict[str, list[float]] = {}
# unhealthy 로 알린 서비스 (healthy 로 돌아오면 복구 알림)
unhealthy: set[str] = set()
# 컨테이너 id → OOM 시각, 자동 복구로 재시작한 시각 (그 재시작은 따로 알리지 않음)
oom_seen: dict[str, float] = {}
healed_at: dict[str, float] = {}
lock = threading.Lock()


def log(msg: str) -> None:
    print(f"[watcher {datetime.now(KST):%m-%d %H:%M:%S}] {msg}", flush=True)


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, timeout: float | None = 30):
        super().__init__("localhost", timeout=timeout)

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(SOCK)


def docker(method: str, path: str) -> tuple[int, dict | None]:
    conn = UnixConnection()
    try:
        conn.request(method, path)
        res = conn.getresponse()
        body = res.read()
        data = json.loads(body) if body and res.status < 300 else None
        return res.status, data
    finally:
        conn.close()


def slack(text: str) -> None:
    log(text.replace("\n", " | "))
    if not WEBHOOK:
        return
    req = urllib.request.Request(
        WEBHOOK, data=json.dumps({"text": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10):
            pass
    except Exception as e:  # 알림 실패로 감시가 멈추면 안 됨
        log(f"Slack 전송 실패: {type(e).__name__}")


def stamp() -> str:
    return datetime.now(KST).strftime("%m/%d %H:%M:%S")


def service_of(attrs: dict) -> str:
    return attrs.get("com.docker.compose.service") or attrs.get("name", "?")


# ---------------------------------------------------------------- 종료 판정

def decide_die(cid: str, svc: str, exit_code: str, oom: bool) -> None:
    """종료 몇 초 뒤 상태를 보고 배포·수동 중지·장애를 구분."""
    time.sleep(DECIDE_DELAY)
    status, info = docker("GET", f"/containers/{cid}/json")
    if status == 404:
        log(f"{svc}: 컨테이너가 교체됨 (배포 또는 재생성), 알림 생략")
        return
    with lock:
        manual = time.time() - kills.pop(cid, 0) < DECIDE_DELAY + 30
        by_heal = time.time() - healed_at.get(cid, 0) < DECIDE_DELAY + 60
    if by_heal:
        log(f"{svc}: 자동 복구 재시작에 따른 종료, 알림 생략")
        return
    state = (info or {}).get("State", {})
    running = state.get("Running", False)
    restarts = (info or {}).get("RestartCount", 0)

    if oom:
        reason = "메모리 부족(OOM)으로 종료"
    elif manual:
        reason = "수동으로 중지됨 (docker stop/kill)"
    else:
        reason = f"비정상 종료 (exit {exit_code})"

    if running:
        slack(f"*[yuuni.cloud] 컨테이너 재시작*  {stamp()}\n"
              f"• `{svc}` {reason} → Docker 가 자동으로 다시 실행함 (재시작 {restarts}회)")
    elif manual:
        slack(f"*[yuuni.cloud] 컨테이너 중지*  {stamp()}\n"
              f"• `{svc}` {reason}. 의도한 작업이 아니면 확인이 필요해요\n"
              f"• 다시 실행: `docker compose -f docker-compose.prod.yml start {svc}`")
    else:
        slack(f"*[yuuni.cloud] 장애: 컨테이너 종료*  {stamp()}\n"
              f"• `{svc}` {reason}, 아직 다시 실행되지 않음\n"
              f"• 로그 확인: `docker compose -f docker-compose.prod.yml logs --tail 100 {svc}`")


# ---------------------------------------------------------------- 자동 복구

def heal(cid: str, svc: str) -> None:
    now = time.time()
    with lock:
        recent = [t for t in heals.get(svc, []) if now - t < HEAL_WINDOW]
        if len(recent) >= HEAL_MAX:
            heals[svc] = recent
            allowed = False
        else:
            recent.append(now)
            heals[svc] = recent
            allowed = True
    if not allowed:
        slack(f"*[yuuni.cloud] 자동 복구 중단*  {stamp()}\n"
              f"• `{svc}` 컨테이너가 {HEAL_WINDOW // 60}분 안에 {HEAL_MAX}번 재시작해도 계속 unhealthy예요. "
              f"반복 재시작을 멈췄으니 직접 확인해 주세요\n"
              f"• 로그 확인: `docker compose -f docker-compose.prod.yml logs --tail 100 {svc}`")
        return
    with lock:
        healed_at[cid] = time.time()
    status, _ = docker("POST", f"/containers/{cid}/restart?t=20")
    ok = status in (204, 304)
    slack(f"*[yuuni.cloud] 자동 복구 시도*  {stamp()}\n"
          f"• `{svc}` 헬스체크 실패(unhealthy) → 자동 재시작 "
          f"{'완료' if ok else f'실패 (HTTP {status})'} ({len(recent)}/{HEAL_MAX}회)")


# ---------------------------------------------------------------- 이벤트 처리

def handle(ev: dict) -> None:
    action = ev.get("Action", "")
    actor = ev.get("Actor", {})
    attrs = actor.get("Attributes", {})
    cid = actor.get("ID", "")
    svc = service_of(attrs)
    if svc in SELF:
        return

    if action == "kill":
        with lock:
            kills[cid] = time.time()
    elif action == "oom":
        with lock:
            oom_seen[cid] = time.time()
    elif action == "die":
        with lock:
            oom = time.time() - oom_seen.pop(cid, 0) < 10
        threading.Thread(target=decide_die, daemon=True,
                         args=(cid, svc, attrs.get("exitCode", "?"), oom)).start()
    elif action.startswith("health_status"):
        health = action.split(":", 1)[1].strip()
        if health == "unhealthy":
            with lock:
                unhealthy.add(svc)
            threading.Thread(target=heal, args=(cid, svc), daemon=True).start()
        elif health == "healthy":
            with lock:
                was = svc in unhealthy
                unhealthy.discard(svc)
            if was:
                slack(f"*[yuuni.cloud] 정상 복구*  {stamp()}\n• `{svc}` 헬스체크 정상(healthy)")



def stream() -> None:
    filters = json.dumps({
        "type": ["container"],
        "label": [f"com.docker.compose.project={PROJECT}"],
        "event": ["kill", "die", "oom", "health_status"],
    })
    conn = UnixConnection(timeout=None)
    conn.request("GET", "/events?filters=" + urllib.parse.quote(filters))
    res = conn.getresponse()
    if res.status != 200:
        raise RuntimeError(f"/events HTTP {res.status}")
    log(f"감시 시작: 프로젝트 {PROJECT}, 자동 복구 {HEAL_WINDOW // 60}분에 최대 {HEAL_MAX}회")
    while True:
        line = res.readline()
        if not line:
            raise RuntimeError("이벤트 스트림 종료")
        line = line.strip()
        if not line:
            continue
        try:
            handle(json.loads(line))
        except Exception as e:  # 이벤트 하나 때문에 감시가 멈추지 않게
            log(f"이벤트 처리 오류: {type(e).__name__}: {e}")


def main() -> None:
    if not WEBHOOK:
        log("SLACK_WEBHOOK_URL 이 없어 알림 없이 로그만 남깁니다.")
    while True:
        try:
            stream()
        except Exception as e:
            log(f"Docker 이벤트 연결 끊김 ({type(e).__name__}: {e}), 5초 후 재연결")
            time.sleep(5)


if __name__ == "__main__":
    main()
