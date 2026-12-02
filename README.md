# AIContractManager-BE
AI 기반 생활 계약 수명주기 관리 서비스 

## Docker 개발 환경

Spring Boot, Python AI, MySQL을 함께 실행하는 방법은 [Docker 개발 가이드](docs/docker-development.md)를 참고하세요.


## 하이라이트 분석 원문 조회

- `GET /api/aicontract/contracts/{contractId}/highlighted-document`: 삭제되지 않은 문서의 최신 완료 분석 정보를 조회합니다. 연결 가능한 분석 원문이 없으면 204를 반환합니다.
- 응답의 `downloadPath`는 API 기본 경로(`/api/aicontract`) 아래의 인증된 PDF 경로입니다. 문서·분석·계약 소유자를 확인한 뒤 AI 서버의 PDF를 전달합니다.
- 원문은 개인정보 마스킹 후 위험조항 표시가 적용된 분석용 PDF입니다. 검토 대상이 없으면 표시 없이 반환됩니다.
- AI 결과의 `analysisId`와 Spring 분석 ID는 다릅니다. 기존 결과에 AI 식별자가 없거나 결과 파일이 삭제된 경우 PDF 조회가 불가능하며 재분석이 필요합니다.
- Docker Compose의 `ai-analysis-outputs` 볼륨은 분석 결과를 컨테이너 재생성 후에도 보관합니다. **기존 볼륨 없는 AI 컨테이너를 전환할 때는 먼저 `/app/analysis_outputs`를 백업하고 새 볼륨으로 복사해야 합니다.** `down -v`는 저장된 결과도 삭제합니다.
