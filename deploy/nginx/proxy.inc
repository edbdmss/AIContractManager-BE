# backend 컨테이너로 전달하는 공통 프록시 설정
# 변수로 지정해 Docker DNS 를 매번 조회 → 컨테이너가 바뀌어도 다시 조회
# 무중단 배포: 활성 backend(blue/green)는 CD 가 쓰는 상태 파일이 정함. 파일이 없으면 blue
set $backend_upstream http://backend-blue:8080;
include /etc/nginx/aicontract-state/backend*.inc;
proxy_pass $backend_upstream;

proxy_http_version 1.1;
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $host;

# AI 분석 요청은 오래 걸릴 수 있음
proxy_connect_timeout 10s;
proxy_send_timeout 300s;
proxy_read_timeout 300s;
