# GOZIP 로컬 시작

Docker Compose가 설치된 환경에서 저장소 루트에 `.env`와 `data/`를 준비한다.

```bash
cp -n .env.example .env
```

`.env`의 `POSTGRES_PASSWORD`와 `NEO4J_PASSWORD`를 채운다. Neo4j 비밀번호는 8자 이상으로 설정한다. 로그인에는 외부 API 키가 필요 없다. `DJANGO_SECRET_KEY`와 `NEXTAUTH_SECRET`에는 각각 `openssl rand -hex 32`로 생성한 서로 다른 값을 넣는다. 챗봇을 사용하려면 `OPENAI_API_KEY`도 설정한다.

```bash
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose ps
```

처음 실행하면 [데이터 적재 가이드](docs/README.md)를 따라 매물과 시설을 넣는다. 이후 [웹](http://localhost:3000)에서 확인한다.

| 작업 | 명령 |
|---|---|
| 로그 보기 | `docker compose logs -f` |
| 추천 개발 서버 별도 실행 | `docker compose --profile reco up -d reco` |
| 모든 서비스 종료 및 데이터 유지 | `docker compose --profile '*' down` |
