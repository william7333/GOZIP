# GOZIP 로컬 실행과 데이터 적재

저장소 루트에서 Docker Compose로 실행한다. 아래 순서는 **새 개발 DB 기준**이다. 기존 DB를 다시 적재하면 일부 매물과 검색 문서가 삭제될 수 있다.

## 1. 환경 설정

`cp -n .env.example .env`로 [환경 파일](../.env.example)을 복사한다. [개발용 Compose](../docker-compose.yml)의 서비스 이름으로 컨테이너 간 통신 주소를 설정한다.

| 설정 | 용도 |
|---|---|
| `POSTGRES_PASSWORD`, `NEO4J_PASSWORD` | Compose 실행에 필수 |
| `DJANGO_SECRET_KEY`, `NEXTAUTH_SECRET` | 인증과 세션 서명. 각각 `openssl rand -hex 32`로 생성 |
| `OPENAI_API_KEY` | 챗봇, 검색 문구 생성, 벡터 임베딩 |
| `OPENAI_MODEL` | 질문 분석, 후속 질문, 매물 전처리에 공통으로 쓰는 Responses API 모델. 기본값은 `gpt-6-luna`이며 임베딩은 `text-embedding-3-large`로 유지한다. |
| `NEXT_PUBLIC_KAKAO_MAP_KEY` | 브라우저 지도용 JavaScript 키 |

기존 매물과 중개사 CSV를 적재할 때는 아래 설정을 생략한다. 새로 수집할 때만 `.env`에 추가한다.

- `ENABLE_CRAWLING=true`는 피터팬 수집과 주소 변환을 실행한다. 주소 변환에는 카카오 REST 키 `KAKAO_API_KEY`가 필요하다.
- `ENABLE_PREPROCESSING=true`는 OpenAI로 검색 문구를 생성한다. 두 옵션은 `scripts/run_all.py`에서만 사용하며 기본값은 `false`다.
- VWorld에서 중개사와 사무소 자료를 다시 받을 때는 `VWORLD_API_KEY`와 `VWORLD_DOMAIN`을 함께 설정한다.

## 2. 데이터 준비

`data/`는 Git에 포함되지 않는다. 기존 자료를 아래 경로에 복원한다. 회원, 찜, 게시글까지 복구하려면 별도 PostgreSQL 백업이 필요하다.

| 루트 기준 경로 | 용도 |
|---|---|
| `data/RDB/land/`, `data/zigbangland/` | 피터팬·직방 매물 JSON. 매물번호, 좌표, 거래 정보, `search_text` 확인 |
| `data/GraphDB_data/` | [시설별 원본 파일](../scripts/03_import/neo4j/facility)과 지하철 승하차 통계 |
| `data/5대+범죄+발생현황_20251224115325.csv` | 안전 점수 |
| `data/brokerInfo/grouped_offices.csv` | 중개사 통계 |
| `data/actual_transaction_price/(총합)시장금리_및_대출금리(24.8~25.10).csv` | 월세 가격 분류 |

## 3. DB 초기화와 매물 적재

[Neo4j 적재기](../scripts/03_import/neo4j/property/property_importer.py)가 PostgreSQL에서 매물번호를 읽으므로 PostgreSQL부터 적재한다.

PostgreSQL과 Elasticsearch는 [공통 건물 유형 규칙](../scripts/03_import/building_types.py)을 사용한다. 피터팬은 파일명, 직방은 매물별 `매물_정보.건물형태`로 구분한다. 건물 유형만 수정하면 임베딩 입력은 바뀌지 않는다.

[공원 적재기](../scripts/03_import/neo4j/facility/culture_importer.py)는 원본 관리번호를 `Park.management_id`로 보관한다. 같은 번호의 서로 다른 공원은 이름과 좌표를 포함한 `Park.id`로 구분한다. 공원이 추가되면 `NEAR_PARK` 관계와 문화·반려동물 온도 점수를 함께 갱신한다.

```bash
docker compose up -d postgres neo4j redis elasticsearch backend
docker compose exec backend python manage.py migrate
docker compose --profile scripts run --rm scripts python scripts/03_import/import_all.py --only postgres
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM land;"'
```

결과가 0이면 매물 파일명과 적재 로그를 확인한다. 매물이 있으면 그래프와 검색 인덱스를 생성한다.

```bash
docker compose --profile scripts run --rm scripts python scripts/03_import/import_all.py --only neo4j
docker compose --profile scripts run --rm scripts python scripts/03_import/import_all.py --only es
curl -s http://localhost:9200/realestate_listings/_count
docker compose up -d frontend
docker compose ps
```

[웹](http://localhost:3000)에서 매물을 조회한다. [Neo4j Browser](http://localhost:7474)에서는 `MATCH (p:Property) RETURN count(p)`로 매물 노드 수를 확인한다.

[로그인 화면](http://localhost:3000/login)에서 이메일과 비밀번호로 가입한다. 외부 인증 키는 필요 없다. 기존 DB도 `migrate`를 실행해야 한다. 소셜 로그인 전용 계정은 계정과 찜 목록이 유지되며, 로컬 관리자가 아래 명령에 실제 계정 이메일을 넣어 비밀번호를 설정하면 된다.

```bash
docker compose exec backend python manage.py changepassword user@example.com
```

## 4. 선택 기능

벡터 검색을 준비할 때는 [매물 임베딩 비용과 검색 개선 계획](embedding-plan.md)에서 증분 처리 방식과 예상 비용을 먼저 확인한다. [검색·챗봇 평가](evaluation.md)에 실험 결과와 재실행 방법을 정리했다.

[통합 적재기](../scripts/03_import/import_all.py)의 기본 실행에는 아래 세 단계가 포함되지 않는다. 필요한 명령만 실행한다.

```bash
# 벡터 검색용 임베딩 생성. OpenAI API 비용이 발생할 수 있다.
docker compose --profile scripts run --rm scripts python scripts/03_import/elasticsearch/import_es_embeddings.py

# 중개사 신뢰도 계산 후 landbroker 갱신
docker compose --profile scripts run --rm scripts python scripts/03_import/import_all.py --only trust

# 월세 가격 분류. 매물번호별로 price_classification_results를 갱신한다.
docker compose --profile scripts run --rm scripts python scripts/03_import/import_all.py --only price
```

[신뢰도](../scripts/03_import/trust)와 [가격 분류](../scripts/03_import/price_model)에는 저장소에 포함된 모델을 사용한다.

### 모델 재학습

재학습은 선택 사항이다. 다음 명령은 결과를 `data/ML/trust/`와 `data/ML/price/`에 저장한다. 기존 추론 모델은 그대로 유지된다.

```bash
docker compose --profile reco run --rm reco python trust_model/pipeline/run_all.py
docker compose --profile reco run --rm reco python price_model/src/run_pipeline.py --skip-prepare --skip-shap
```

- 신뢰도 학습은 `data/brokerInfo/grouped_offices.csv`를 사용한다. 대표자 구분이 누락되면 기존 추론과 같이 공인중개사로 처리한다.
- 월세 학습은 `data/actual_transaction_price/`의 `월세_train(24.08~25.08).csv`와 `월세_test(25.09~25.10).csv`를 사용한다. `--skip-prepare`를 빼면 원본 자료로 CSV를 다시 만든다. SHAP 분석에는 `shap`과 `matplotlib`을 추가로 설치해야 한다.

## 로컬 실행 범위

기본 서비스는 프론트엔드, Django(챗봇 포함), PostgreSQL, Neo4j, Redis, Elasticsearch다. 호스트에 공개하는 포트는 모두 127.0.0.1에 바인딩한다.

- `docker compose --profile scripts run --rm scripts python scripts/03_import/import_all.py`는 PostgreSQL, Neo4j, Elasticsearch 순으로 적재한다.
- `docker compose --profile scripts run --rm scripts`는 기본 적재 후 신뢰도와 가격 분류까지 실행한다. 새 수집과 전처리는 기본적으로 꺼져 있다.
