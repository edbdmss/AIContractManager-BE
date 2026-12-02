# 웹 프론트(Expo web 빌드) 정적 파일 서빙
# 앱 저장소 CD 가 ~/aicontract/webroot/releases/<sha> 에 올리고 current 심볼릭 링크를 바꿈
root /usr/share/nginx/webroot/current;
index index.html;

# 해시가 붙은 번들/에셋은 오래 캐시
location /_expo/ {
    expires 1y;
    try_files $uri =404;
}

location /assets/ {
    expires 30d;
    try_files $uri =404;
}

# SPA 라우팅: /oauth/callback 같은 경로도 index.html 로 처리, index.html 은 캐시하지 않음
location / {
    expires -1;
    try_files $uri $uri/ /index.html;
}
