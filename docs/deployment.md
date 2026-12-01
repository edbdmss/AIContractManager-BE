# 배포 (CD) 가이드

## 흐름

1. `main` 에 push/merge → **CI** (`.github/workflows/ci.yml`) 가 테스트 후 `ghcr.io/edbdmss/aicontractmanager-{backend,ai}:<커밋SHA>` 이미지를 푸시
2. CI 성공 → **CD** (`.github/workflows/cd.yml`) 가 자동 실행
   - `deploy/docker-compose.prod.yml` 을 서버의 배포 디렉터리(기본 `~/aicontract`)로 복사
   - SSH 로 접속해 `.env` 의 `IMAGE_TAG` 를 새 SHA 로 바꾸고 `docker compose pull && up -d --wait`
   - 헬스체크 실패 시 이전 `IMAGE_TAG` 로 자동 롤백 후 워크플로우 실패 처리
3. 수동 배포/롤백: Actions → *Backend and AI CD* → **Run workflow** 에 배포할 커밋 SHA 입력

> `workflow_run` 트리거는 기본 브랜치(main)에 있는 워크플로우 파일만 동작하므로, `cd.yml` 이 main 에 머지된 뒤부터 자동 배포됩니다.

## GitHub 설정 (Settings → Secrets and variables → Actions)

| 종류 | 이름 | 값 |
|---|---|---|
| Secret | `SSH_HOST` | NHN Cloud 인스턴스 Floating IP (또는 `yuuni.cloud`) |
| Secret | `SSH_USER` | 인스턴스 로그인 사용자 (예: `ubuntu`) |
| Secret | `SSH_KEY` | 접속용 개인키 전체 내용 (`-----BEGIN ... KEY-----` 포함) |
| Secret | `SSH_FINGERPRINT` | 서버 호스트키 지문 (`SHA256:...`) — 중간자 공격 방지, 필수 |
| Secret | `SSH_PORT` | (선택) 기본 22 |
| Variable | `DEPLOY_DIR` | (선택) 기본 `aicontract` (홈 기준 상대경로 또는 절대경로) |

`SSH_FINGERPRINT` 는 **서버에 직접 접속한 상태에서** 확인합니다 (네트워크 너머로 keyscan 한 값은 신뢰하지 않음).

```bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub | cut -d ' ' -f2
```

### 수동 승인 / 브랜치 보호

- Settings → Environments → `production` → **Required reviewers** 를 지정하면 CD 가 승인 전까지 대기합니다. (public 저장소는 무료, private 은 유료 플랜 필요) 시크릿을 이 Environment 에 넣으면 승인된 배포에서만 시크릿이 노출됩니다.
- Settings → Branches(또는 Rulesets) 에서 main 직접 푸시 금지 + PR 리뷰 필수를 설정하세요.

### CD 워크플로우 보안 장치

- 서드파티 액션(`appleboy/*`)은 커밋 SHA 로 고정
- SSH 호스트키 지문 검증
- 자동 배포는 이 저장소 main 의 push CI 성공 건만, 수동 배포는 main 에서만 실행
- `image_tag` 는 40자리 SHA 만 허용하고, main 에 포함된 커밋인지 검사

GHCR 이미지 pull 은 워크플로우의 `GITHUB_TOKEN` 을 일회성으로 사용하므로 별도 PAT 가 필요 없습니다.

## 서버 최초 1회 준비

```bash
# Docker + compose plugin 설치 (Ubuntu)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER   # 재로그인 필요

mkdir -p ~/aicontract && cd ~/aicontract
# 저장소의 deploy/.env.prod.example 내용을 .env 로 만들고 값 채우기
vi .env
chmod 600 .env
```

GitHub Actions 전용 SSH 키를 따로 만드는 것을 권장합니다.

```bash
ssh-keygen -t ed25519 -f gha_deploy -N ""     # 로컬에서 생성
# gha_deploy.pub 내용을 서버 ~/.ssh/authorized_keys 에 추가
# gha_deploy(개인키) 내용을 GitHub Secret SSH_KEY 에 등록
```

## NHN Cloud 보안 그룹 (인바운드)

| 포트 | 소스 | 용도 |
|---|---|---|
| 22 | 0.0.0.0/0 | GitHub Actions SSH 배포 (러너 IP 가 고정이 아님) |
| 8080 (또는 `BACKEND_PORT`) | 0.0.0.0/0 | 백엔드 API |
| 80 / 443 | 0.0.0.0/0 | 추후 Nginx + HTTPS 적용 시 |

MySQL(3307)·AI(8000) 은 외부로 열지 않습니다.

22번을 전체 공개하므로 서버 SSH 를 반드시 강화하세요 (`/etc/ssh/sshd_config`):

```text
PasswordAuthentication no
PermitRootLogin no
```

```bash
sudo systemctl restart ssh
sudo apt install -y fail2ban
```

배포 계정은 docker 그룹(=root 와 동급)이므로 키는 GitHub Secret 에만 보관하고 다른 용도로 쓰지 마세요. 22번을 닫고 싶다면 서버에 self-hosted runner 를 두는 방식으로 바꿀 수 있습니다. 아웃바운드는 기본(전체 허용) 이면 GHCR 이미지 pull 이 가능합니다.

## 가비아 도메인

가비아 DNS 관리에서 `yuuni.cloud` 의 A 레코드(`@`, 필요하면 `api`)를 인스턴스 Floating IP 로 지정합니다.

## 이후 할 일

- HTTPS: Nginx 리버스 프록시 + Let's Encrypt(certbot) 컨테이너를 compose 에 추가하고 `BACKEND_PORT` 는 내부로만 노출
- RDS 등 외부 DB 로 옮길 때: `.env` 에 `DB_URL`, `DB_USERNAME`, `DB_PASSWORD` 를 설정하고 compose 의 `mysql` 서비스/의존성 제거
