<div align="center">

<h1 align="center">계약의 모든것&nbsp; <img src="logo.jpeg" width="48" height="48" alt="계약의 모든것 로고" /></h1>

생활 계약과 구독 정보를 한곳에서 관리하고, 계약서 분석과 AI 챗봇으로 주요 조건을 쉽게 확인할 수 있도록 돕는 서비스입니다.


[![계약의 모든것 시연 영상](https://img.youtube.com/vi/dtNPPU9tkbw/hqdefault.jpg)](https://youtube.com/shorts/dtNPPU9tkbw?feature=share)

▷ 시연 영상

</div>


## 서비스 소개

- 계약서 파일을 업로드하면 AI 서버가 주요 계약 정보를 구조화하고 분석 결과를 제공합니다.
- 계약서를 보유하지 않은 구독 서비스도 이름, 금액, 결제일을 직접 등록해 관리할 수 있습니다.
- Android 결제 알림에서 감지된 반복 결제를 구독 등록 제안으로 제공하며, 사용자가 확인·수정한 뒤 등록할 수 있습니다.
- 계약 만료, 갱신, 다음 결제일 등 주요 일정을 확인하고 알림을 받을 수 있습니다.
- 대시보드에서 월 지출과 카테고리별 지출, 주요 일정을 확인할 수 있습니다.
- 챗봇은 등록된 계약 정보와 법률·구독 정책 검색 결과를 바탕으로 답변합니다.

---
## 관련 저장소

| 저장소 | 설명 |
|---|---|
| [AIContractManager-App](https://github.com/edbdmss/AIContractManager-App) | React Native · Expo 모바일 애플리케이션 |
| [AIContractManager-BE](https://github.com/edbdmss/AIContractManager-BE) | Spring Boot API와 Python AI 서버 |

---
## 주요 기능

| 기능 | 설명 |
|---|---|
| 로그인·계정 | 카카오·네이버 OAuth 로그인, JWT 발급·재발급, 로그아웃 및 계정 관리 |
| 계약 관리 | 계약 등록, 조회, 수정, 삭제와 계약 일정·금액 관리 |
| 문서 분석 | 계약서 파일 업로드, 개인정보 마스킹, 주요 항목 추출 및 위험 조항 결과 관리 |
| 구독 관리 | 구독 직접 등록, 다음 결제일 관리, 결제 감지 기반 구독 제안 수락·거절 |
| 일정·알림 | 계약 일정 조회·완료 처리, 알림 조회·읽음 처리, 기기 푸시 토큰 관리 |
| 대시보드 | 월별 일정, 임박 항목, 월 지출 및 카테고리별 지출 조회 |
| AI 챗봇 | 계약 문맥 질의응답, 법률 자료 및 지원되는 구독 서비스 정책 검색 |


---

## 기술 스택

### Backend

![Java](https://img.shields.io/badge/Java-17-ED8B00?logo=openjdk&logoColor=white&style=flat-square) ![Spring Boot](https://img.shields.io/badge/Spring_Boot-3.4.5-6DB33F?logo=springboot&logoColor=white&style=flat-square) ![Maven](https://img.shields.io/badge/Maven-C71A36?logo=apachemaven&logoColor=white&style=flat-square) ![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?logo=mysql&logoColor=white&style=flat-square) ![Flyway](https://img.shields.io/badge/Flyway-CC0200?logo=flyway&logoColor=white&style=flat-square)

- Spring Boot Web, Validation, Security
- JDBC 기반 데이터 접근
- MySQL 8.0 및 Flyway 데이터베이스 마이그레이션
- JJWT 기반 JWT 처리
- Firebase Admin SDK 기반 FCM 푸시 발송 연동

### AI

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white&style=flat-square) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white&style=flat-square) ![Gemini](https://img.shields.io/badge/Google_Gemini-8E75B2?logo=googlegemini&logoColor=white&style=flat-square)

- FastAPI와 Uvicorn 기반 AI API
- PyMuPDF를 활용한 PDF 텍스트 처리
- 정규식·문맥 기반 개인정보 마스킹
- Gemini API 기반 계약 정보 구조화 및 챗봇 답변 생성
- 법률 자료와 구독 정책 데이터 검색을 챗봇 응답에 활용

### Mobile

![React Native](https://img.shields.io/badge/React_Native-20232A?logo=react&logoColor=61DAFB&style=flat-square) ![Expo](https://img.shields.io/badge/Expo-000020?logo=expo&logoColor=white&style=flat-square) ![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white&style=flat-square)

- React Native · Expo · TypeScript
- Android 앱 중심 사용자 화면 및 API 연동

### Infrastructure · CI/CD

![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white&style=flat-square) ![NHN Cloud](https://img.shields.io/badge/NHN_Cloud-00A5B5?style=flat-square) ![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?logo=githubactions&logoColor=white&style=flat-square) ![GHCR](https://img.shields.io/badge/GHCR-181717?logo=github&logoColor=white&style=flat-square)

- Docker 및 Docker Compose 기반 컨테이너 실행
- NHN Cloud Ubuntu 인스턴스 배포 환경
- GitHub Actions 이미지 빌드·배포 자동화와 GitHub Container Registry 이미지 저장
- 가비아 DNS와 Caddy HTTPS 리버스 프록시 구성

---

## 시스템 아키텍처
![system-archi.png](system-archi.png)


---
## 프로젝트 구조

```text
AIContractManager-BE/
├── ai/                         # FastAPI 계약 분석·챗봇 서버
│   ├── chatbot/                 # 챗봇 라우팅·문맥·응답 처리
│   ├── extraction/              # PDF 처리 및 정보 추출
│   ├── masking/                 # 개인정보 마스킹
│   ├── rag/                     # 법률·구독 정책 검색
│   └── main.py
├── src/main/java/com/aicontractmanager/
│   ├── analysis/                # AI 분석 요청·결과
│   ├── auth/                    # 인증·계정
│   ├── chatbot/                 # 챗봇 세션·메시지 API
│   ├── contract/                # 계약·구독
│   ├── dashboard/               # 대시보드
│   ├── document/                # 문서 업로드·관리
│   ├── notification/            # 알림·기기 토큰
│   ├── payment/                 # 결제 감지
│   ├── schedule/                # 계약 일정
│   └── suggestion/              # 구독 등록 제안
├── src/main/resources/db/migration/ # Flyway SQL 마이그레이션
├── docs/api/                    # API 명세
├── Dockerfile
├── docker-compose.yml
└── pom.xml
```
---
## API 문서

API 기본 경로는 `/api/aicontract`입니다. 상세 요청·응답 필드는 [`docs/api`](docs/api)를 참고하세요.

주요 API 그룹:

- 인증 및 계정: `/api/aicontract/auth`
- 계약·구독: `/api/aicontract/contracts`
- 문서·분석: `/api/aicontract/contracts/{contractId}/documents`
- 결제 감지 및 구독 제안: `/api/aicontract/payment-detections`, `/api/aicontract/subscription-suggestions`
- 일정·알림: `/api/aicontract/schedules`, `/api/aicontract/notifications`
- 대시보드: `/api/aicontract/dashboard`
- 챗봇: `/api/aicontract/chat/sessions`

---
## CI/CD 흐름

![cicd.png](cicd.png)

수동 배포 및 롤백은 GitHub Actions의 `Backend and AI CD` 워크플로에서 배포할 커밋 SHA를 지정해 실행합니다. 운영 배포용 SSH 정보와 서버 설정값은 GitHub Actions Secrets 및 서버의 `.env`에서 관리하며 저장소에 올리지 않습니다.

---

## 브랜치 전략

| 브랜치 | 설명                                              |
|---|-------------------------------------------------|
| `main` | 프로덕션 배포 기준 브랜치. 기능 브랜치에서 PR을 생성해 검토·검증 후 병합합니다. |
| `feature/{이름}/{기능}` | 기능 개발 브랜치 (예: `feature/yueun/AIChatbot`)        |
| `fix/{이름}/{기능}` | 버그 수정 브랜치 (예: `fix/yueun/db-backup`)            |

