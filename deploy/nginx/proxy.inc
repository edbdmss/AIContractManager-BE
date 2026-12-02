# backend 컨테이너로 전달하는 공통 프록시 설정
# 변수로 지정해 Docker DNS 를 매번 조회 → 배포로 backend 컨테이너가 바뀌어도 502 가 나지 않음
set $backend_upstream http://backend:8080;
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
