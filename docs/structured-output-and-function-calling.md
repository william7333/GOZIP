# GOZIP의 Structured Output과 Function Calling

GOZIP은 모델이 추출한 검색 조건을 **Structured Output**으로 받는다. 검색할지, 되물을지, 이전 매물을 비교할지는 **LangGraph에 등록한 Python 코드**가 결정한다. GOZIP과 BankQA에서 모델에 함수 목록을 제공하고 모델이 반환한 함수 호출 요청을 실행하는 경로는 확인되지 않았다.

## 같은 질문으로 이해하는 두 방식

사용자가 “강남역 근처 월세 100만 원 이하로 찾아줘”라고 말한 뒤 “120만 원까지 괜찮아”라고 덧붙였다고 하자.

| 구분 | Structured Output | Function Calling |
|---|---|---|
| 모델에 정의해 주는 것 | 응답에 담을 필드와 각 값의 형식 | 호출 가능한 함수와 인자의 형식 |
| 모델이 반환하는 것 | 월세 상한을 120만 원으로 변경한다는 데이터 | 특정 함수에 인자를 전달해 실행해 달라는 요청 |
| 애플리케이션의 역할 | 값을 검증하고 이전 조건과 합쳐 다음 작업을 선택 | 호출 권한과 인자를 확인하고 함수를 실행한 뒤 필요하면 결과를 모델에 전달 |

두 방식은 함께 쓸 수 있다. 함수 호출 인자에도 엄격한 스키마를 적용할 수 있고, 함수 실행 결과를 받은 모델의 최종 답변도 구조화할 수 있다.

## GOZIP에서 실제로 쓰는 Structured Output

### 질문에서 조건 추출하기

[질문 분석 노드](../apps/backend/apps/chatbot/nodes/query_analyzer_node.py)는 대화 이력과 현재 질문을 모델에 전달한다. 다음은 두 번째 발화에서 기대하는 출력의 일부를 설명용으로 줄인 예시다. 금액 단위는 만 원이다.

```json
{
  "intent": "refine_search",
  "hard_filters": {
    "max_rent": 120
  },
  "references": []
}
```

[모델 정의와 호출 코드](../apps/backend/apps/chatbot/llm.py)에서 Pydantic으로 다음 규칙을 정의한다.

- `QueryAnalysis.intent`는 신규 검색, 조건 변경, 비교 등 미리 정한 일곱 가지 의도 중 하나다.
- `HardFilters.max_rent`는 정수 또는 `None`이다. 상한을 지정하지 않은 상태도 표현할 수 있다.
- `references`는 매물 순번을 담는 정수 목록이다. “두 번째랑 세 번째 비교해 줘”라면 `[2, 3]`이다.

`structured_response()`는 OpenAI의 `responses.parse()`에 `text_format=QueryAnalysis`를 전달하고, 응답이 완료됐으며 파싱된 값이 있는지 확인한다. 질문 분석 중 API 오류나 값 오류가 나면 규칙 기반 추출을 시도한다.

### 상태 갱신과 검색 경로 선택

[대화 처리 코드](../apps/backend/apps/chatbot/nodes/dialogue.py)가 이전 지역 조건을 유지하면서 월세 상한을 갱신한다. [그래프의 route 함수](../apps/backend/apps/chatbot/graph.py)는 갱신된 상태를 읽는다. 이전 매물의 번호를 지정하면 저장한 목록을 참조하고, 주변 시설 조건이 있으면 공간 조회를 거친다. 일반 검색은 매물 검색으로 바로 연결한다.

Pydantic은 120과 1,200을 모두 정수로 받아들일 수 있다. 실제로 사용자가 말한 금액을 기억했는지는 [멀티턴 평가](evaluation.md)에서 각 턴의 누적 조건을 정답과 대조해 확인한다.

### 답변 구성과 후속 질문

[답변 생성 노드](../apps/backend/apps/chatbot/nodes/generate_node.py)는 같은 호출 함수에 `FollowUps`를 전달한다. 모델은 비용·면적·역 등 허용된 항목 중 강조할 항목을 고르고 후속 질문을 두 개 작성한다. `questions`의 최소 길이와 최대 길이를 모두 2로 설정했다. 매물 카드의 가격과 주소는 조회한 데이터로 채운다.

같은 방식은 [매물 검색 문구 전처리](../scripts/02_preprocessing/listing_text.py), [RAGAS 심사](../apps/backend/evaluation/judge.py), [평가 자료 검토](../apps/backend/evaluation/audit.py)에도 쓰인다.

## Function Calling을 적용한다면

아래는 차이를 설명하기 위한 가상 예시다. 개발자가 `search_properties`라는 도구의 이름과 설명, 인자 형식을 모델에 제공한다고 가정한다. 모델은 다음과 같은 호출 요청을 반환할 수 있다.

```json
{
  "type": "function_call",
  "name": "search_properties",
  "arguments": "{\"location\":\"강남역\",\"max_rent\":120}",
  "call_id": "call_example"
}
```

애플리케이션은 인자를 파싱하고 허용된 함수인지, 사용자가 조회할 권한이 있는지 확인한다. 그다음 함수를 실행하고 같은 `call_id`로 결과를 모델에 돌려주면 모델이 검색 결과에 기반해 답변할 수 있다.

## 두 프로젝트의 코드 확인 결과

| 확인 범위 | 실제로 다음 작업을 결정하는 방식 |
|---|---|
| GOZIP 로컬 코드 | 모델이 의도와 조건을 반환하고 LangGraph의 조건부 분기 함수가 검색 노드를 선택한다. |
| [BankQA 검토 버전](https://github.com/william7333/BankQA_RAG/tree/951b31dfa7d8265584407dcca0d0f15976937583) | [질문 분류](https://github.com/william7333/BankQA_RAG/blob/951b31dfa7d8265584407dcca0d0f15976937583/rag/graph/multiAgent/classify_agent.py)에서 모델 응답을 JSON으로 파싱한다. [그래프 코드](https://github.com/william7333/BankQA_RAG/blob/951b31dfa7d8265584407dcca0d0f15976937583/rag/graph/build.py)가 SQL 결과와 의도에 따라 답변 생성이나 추가 검색을 선택한다. |

함수 도구 등록과 호출 처리에 쓰이는 `tools`, `bind_tools`, `tool_calls`, `function_call`, `ToolNode` 등을 검색하고 실제 모델 호출부와 분기 코드를 확인했다. 외부 API를 Python에서 직접 호출하는 것과 모델이 함수 호출 요청을 반환하는 것은 실행을 결정하는 주체가 다르다. 검토 결과는 해당 소스 코드 기준이며 외부 라이브러리 내부 동작이나 다른 브랜치는 포함하지 않는다.

## 면접에서 설명하는 예시

“GOZIP에서 OpenAI Structured Output과 Pydantic을 사용해 사용자 의도, 월세 상한, 비교할 매물 순번을 추출했습니다. LangGraph에서 이전 조건과 합쳐 검색 경로를 선택했습니다. 출력 형식이 맞아도 금액을 잘못 해석할 수 있어, 각 턴의 조건까지 대본과 대조했습니다.”

## 참고 자료

- [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs/)
- [OpenAI Function Calling](https://developers.openai.com/api/docs/guides/function-calling/)
