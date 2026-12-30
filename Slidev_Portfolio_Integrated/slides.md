---
theme: default
title: 이태호 | AI 엔지니어 포트폴리오
author: 이태호
aspectRatio: 16/9
canvasWidth: 1280
fonts:
  provider: none
drawings:
  enabled: false
transition: none
defaults:
  layout: folio
layout: cover
---

# <em>AI 엔지니어</em> 포트폴리오

---
section: PROFILE
note: 이태호  ·  AI Engineer
---

# 부동산 검색부터 대화형 추천까지, <em>AI 서비스 개발 경험</em>

<ProfileSummary />

---
showProject: true
section: TEAM  /  GOZIP
note: 현재 로컬 DB 기준  ·  매물 23,393건(서울 23,340건 · 경기 53건)  ·  Neo4j 주변 시설 노드 631,069개
---

# GOZIP <em>대화로 집을 찾는 부동산 추천 서비스</em>

<div class="feature">
  <div class="explain">
    <h3>“독산역 근처에 깔끔한 원룸 있을까요?”</h3>
    <p>가격과 면적은 필터로 고를 수 있지만 ‘깔끔한 집’은 매물 설명을 하나씩 읽어야 합니다. GOZIP은 일상적인 표현으로도 원하는 집을 찾고 비교할 수 있도록 만든 서비스입니다.</p>
    <h3>130명에게 물어본 부동산 서비스의 불편</h3>
    <p>설문에서 허위 매물에 대한 우려가 가장 컸고, 새로 원하는 기능으로 매물 비교·추천이 21.4%를 차지했습니다.</p>
    <h3>팀이 만든 기능과 제가 맡은 부분</h3>
    <p>팀은 중개소 신뢰도와 가격 평가, 주변 환경 필터를 개발했습니다. 저는 팀장으로 개발을 이끌며 매물 검색과 추천을 대화로 연결하는 챗봇을 구현했습니다.</p>
  </div>
  <img class="historic" src="/team-ui.png" alt="팀 개발 당시 매물 목록과 중앙대학교 근처 월세를 찾는 대화 화면" />
</div>

<!--
설문 전체 참여자는 130명입니다. 문항별 응답자 수는 확인되지 않아 응답 비율을 인원수로 환산하지 않았습니다.
-->

---
showProject: true
section: TEAM  /  MY ROLE
note: 팀 프로젝트 당시 구성  ·  매물 정보를 미리 가공해 Elasticsearch Index에 저장했습니다.
---

# 팀장으로 개발을 계획하고 챗봇을 웹 서비스에 연결했습니다

<div class="responsibilities">
  <section><h3>기획과 협업</h3><p>주제를 정하고 개발 계획을 세웠습니다. Asana에서 업무를 관리하고 Figma와 GitHub로 화면 설계와 코드를 공유했습니다.</p></section>
  <section><h3>추천 챗봇 구현</h3><p>LangGraph로 대화 흐름을 설계하고, Neo4j와 Elasticsearch에서 찾은 매물을 하나의 추천 목록으로 합쳤습니다.</p></section>
  <section><h3>서비스 통합</h3><p>Next.js 화면과 Django API를 연결하고 별도 RAG 서버와 연동했습니다. Docker 실행 환경을 구성하고 이미지를 빌드했습니다.</p></section>
</div>
<TeamFlow />

---
showProject: true
section: TEAM  /  DATA ENGINEERING
note: 팀 프로젝트의 임베딩 구성  ·  text-embedding-3-large  ·  매물당 3,072차원 벡터 1개
---

# <em>1매물당 1청크</em>로 임베딩했습니다

<p class="lead">한 매물의 특징이 여러 청크로 나뉘지 않도록 검색 문구와 스타일 태그를 하나로 묶어 벡터 하나를 생성했습니다.</p>

<div class="pipeline">
  <div><small>01 &nbsp; 정제</small><b>매물번호 통일</b><span>여러 저장소의 가격과 위치 정보를 매물번호로 연결</span></div>
  <div><small>02 &nbsp; 가공</small><b>요약과 태그 생성</b><span>GPT-5-mini로 매물 설명을 요약하고 정해 둔 어휘로 특징을 분류</span></div>
  <div><small>03 &nbsp; Indexing</small><b>매물 정보 저장</b><span>가격·지역 필드와 검색 문구를 Elasticsearch Index에 저장</span></div>
  <div><small>04 &nbsp; 임베딩</small><b>벡터 추가</b><span>별도 배치에서 매물별 벡터를 생성해 기존 문서에 추가</span></div>
</div>
<div class="choice">
  <h3>Elasticsearch를 선택한 이유</h3>
  <p>지역과 가격으로 후보를 좁힌 뒤, 같은 Index에서 BM25 키워드 검색과 kNN 벡터 검색을 함께 실행할 수 있습니다. 매물 설명에 있는 단어와 의미가 비슷한 표현을 모두 찾을 수 있어 선택했습니다.</p>
</div>

---
showProject: true
section: TEAM  /  HYBRID SEARCH
note: 팀 개발 당시 Neo4j 그래프  ·  매물을 중심으로 교통, 안전, 반려동물, 편의, 문화 시설을 연결했습니다.
---

# ‘독산역 근처’와 ‘깔끔한 원룸’을 어떻게 함께 찾을까?

<div class="feature">
  <img src="/geo.png" alt="매물과 지하철역, 공원, 편의시설 등의 관계를 보여주는 Neo4j 그래프" />
  <div class="explain">
    <h3>위치 조건을 거리로 계산</h3>
    <p>Neo4j에서 매물과 주변 시설을 연결했습니다. 좌표로 계산한 거리를 관계에 저장해 역이나 공원 주변을 찾을 때 재사용했습니다.</p>
    <h3>매물 설명에서 취향 검색</h3>
    <p>Elasticsearch에서 건물 유형을 먼저 걸렀습니다. BM25로 ‘깔끔한’ 같은 표현을 찾고 kNN 벡터 검색으로 ‘깨끗한’처럼 의미가 가까운 설명도 찾았습니다.</p>
    <h3>서로 다른 검색 결과를 하나로</h3>
    <p>거리와 텍스트 유사도는 단위가 달라 점수를 정규화했습니다. 매물번호로 후보를 합친 뒤 추천 순위를 정했습니다.</p>
  </div>
</div>

---
showProject: true
section: TEAM  /  LANGGRAPH
note: 지역이나 거래 유형이 빠져 있으면 챗봇이 먼저 묻습니다. 사용자는 이미 말한 조건을 반복할 필요가 없습니다.
---

# “전세로요”라는 짧은 답에도 앞선 조건을 유지했습니다

<div class="feature">
  <div class="explain">
    <h3>필요한 정보만 다시 묻기</h3>
    <p>“독산역 근처 깔끔한 원룸”에는 거래 유형이 없습니다. LangGraph에 지역·취향·건물 유형을 저장하고 검색을 잠시 멈춰 전세와 월세 중 무엇을 원하는지 묻습니다.</p>
    <h3>이전 조건을 불러와 검색 재개</h3>
    <p>“전세로요”라는 답을 받으면 거래 유형만 채웁니다. 이어서 거리 검색과 취향 검색을 실행해 추천할 매물을 고릅니다.</p>
    <h3>검색 오류를 줄이고 추천 설명을 동시에 작성</h3>
    <p>LLM이 검색문을 잘못 작성하는 경우가 있어, Python에서 정해진 형식에 맞춰 검색문을 만들도록 바꿨습니다. 추천 매물 3개의 설명은 동시에 생성해 대기 시간을 줄였습니다.</p>
  </div>
  <ConditionFlow />
</div>


---
showProject: true
section: INDIVIDUAL  /  SYSTEM ARCHITECTURE
note: OpenAI Structured Outputs로 질문에서 위치·가격·취향을 추출해 각각의 검색 조건으로 사용했습니다.
---

# 개인 개발에서 <em>추천 순위와 근거 검증</em>을 바꿨습니다

<p class="lead">‘깔끔한 집’을 물어도 가격과 거리 위주로 답했습니다. 검색별 순위를 가중 RRF로 합친 뒤 원문에서 취향의 근거를 확인했습니다.</p>

<SystemFlow />

<!--
일반 추천 경로를 요약했습니다. 역이나 공원 조건이 없는 경우 공간 조회를 생략하고, 취향이 없는 조건 검색에는 벡터 검색을 항상 실행하지 않습니다. 매물 하나마다 검색 문구와 스타일 태그를 묶어 임베딩했습니다.
-->

---
showProject: true
section: INDIVIDUAL  /  MULTI-TURN EVALUATION
note: 고정 대본을 반복해 측정한 결과입니다. 실제 사용자 만족도와 매물의 주관적 선호 적합도는 이 두 지표로 판단할 수 없습니다.
---

# 멀티턴 대화의 <em>목표 달성</em>과 <em>조건 유지</em>를 따로 측정했습니다

<p class="lead">대화 대본 200개에 최종 추천 목표를 적고, 총 554턴에 걸쳐 각 시점에 챗봇이 기억해야 할 조건을 기록했습니다.</p>

<div class="turn-review">
  <div>
    <section>
      <h3>TSR · 대화 목표 달성률</h3>
      <small>Task Success Rate</small>
      <p>마지막 턴에 요청 조건이 모두 반영되고, 오류나 추가 질문 없이 필수 조건에 맞는 매물 1~3개의 상세 링크를 제시한 대화의 비율입니다.</p>
    </section>
    <section>
      <h3>JGA · 턴별 누적 조건 일치율</h3>
      <small>Joint Goal Accuracy</small>
      <p>해당 턴까지 사용자가 말한 지역·예산·건물 유형 등 모든 조건이 정답과 일치한 턴의 비율입니다. 조건 하나만 빠져도 해당 턴은 실패입니다.</p>
    </section>
  </div>
  <div>
    <h3>같은 대본으로 비교한 개선 결과</h3>
    <DialogueTable />
  </div>
</div>
<div class="turn-example"><strong>두 지표를 함께 본 이유</strong><span>챗봇이 중간에 월세 상한을 잊었다가 마지막에 바로잡으면, 해당 대화는 TSR에서 성공해도 조건을 놓친 턴은 JGA에서 실패합니다.</span></div>

<!--
수정 전에는 190/200개 대화와 544/554턴을 통과했고, 중간에는 197/200개와 550/554턴을 통과했습니다. 최종 대화 평가 시작 이후 실내 디자인 선호 순위를 한 번 더 조정해 별도의 검색 평가에서 검증했습니다.
-->

---
showProject: true
section: INDIVIDUAL  /  EVALUATION
note: 합성 질문 320개  ·  검색 요청 310개와 범위 판별 10개로 구성했습니다. 개선 전후 비교에는 공통 질문 38개를 사용했습니다.
---

# 직접 만든 정답표로 검색과 답변을 따로 검증했습니다

<p class="lead">매물 23,393건의 가격·거리·원문을 기준으로 검색 정답을 정했습니다. 추천 답변은 같은 매물의 정보로 작성한 기준 답변과 비교했습니다.</p>

<Evaluation />

<!--
RAGAS는 추천된 매물의 DB 정보로 작성한 기준 답변과 실제 답변, 검색 문맥을 비교했습니다. 관련성은 답변에서 복원한 질문 3개와 원래 질문의 평균 의미 유사도입니다. 공통 38건은 개발용이며 단일 변경만의 인과 효과로 해석할 수 없습니다. 전체 310건과 구분합니다. Recall@10의 데이터셋상 평균 최대치는 23.10%입니다.
-->

---
showProject: true
section: INDIVIDUAL  /  GOZIP
dark: true
note: 실제 GOZIP 화면  ·  저장된 동대문구 월세 추천 답변(Q082)에서 질문과 첫 번째 매물을 발췌했습니다.
---

# ‘깔끔한 집’을 추천한 <em>이유까지 보여줍니다</em>

<div class="outcome">
  <div>
    <h3>사용자가 물어본 조건부터</h3>
    <p>가격과 면적을 먼저 비교하던 답변을 바꿨습니다. 이제 각 매물에서 ‘깔끔함’을 뒷받침하는 문장을 찾아 추천 카드에 인용합니다.</p>
    <h3>직접 확인할 정보도 함께</h3>
    <p>등록 당시 설명과 현재 집 상태를 구분해 안내합니다. 사용자는 같은 카드에서 보증금과 월세를 비교하고 상세 페이지를 열 수 있습니다.</p>
  </div>
  <div class="answer-crop"><img src="/gozip.png" alt="동대문구 월세 요청과 ‘최근 신축 원룸으로 깨끗하고 상태 매우 좋습니다’라는 등록 설명을 인용한 회기동 매물" /></div>
</div>

---
section: OTHER PROJECTS
note: 두 프로젝트 모두 LangGraph로 대화 흐름을 제어하고 PostgreSQL과 pgvector로 관련 자료를 검색합니다.
---

# 기타 프로젝트 <em>정신상담과 금융 상품 추천</em>

<OtherProjects />

---
layout: cover
closing: true
---

# 사람들이 매일 겪는 불편을<br><em>AI로 해결하는 엔지니어</em>가<br>되고 싶습니다.

여러 사이트를 오가며 정보를 비교하는 일을 한 번의 대화로 줄이는 것처럼, 사용자의 시간과 수고를 덜어 주는 서비스를 만들겠습니다.

<Identity />
