"""Extract only the current utterance. Session updates live in dialogue.py."""

import logging
import re
from typing import Any, Dict, List

from openai import OpenAIError

from apps.chatbot.llm import QueryAnalysis, structured_response
from apps.chatbot.redis_cache import get_conversation_history
from apps.chatbot.state import RAGState

from .sql_search_node import is_sort_followup


def _analyze_with_openai(question: str, history: List[Dict] = None) -> Dict[str, Any]:
    """OpenAI API를 사용하여 질문 분석 + 검색 전략 결정"""

    history_text = ""
    if history and len(history) > 0:
        history_text = "\n\n이전 대화 (최근 5개):\n"
        for i, turn in enumerate(history[-5:], 1):
            q = turn.get("question", "")[:80]
            a = turn.get("answer", "")[:100]
            history_text += f"Q{i}: {q}\nA{i}: {a}...\n"

    prompt = """사용자의 부동산 검색 질문을 분석하여 JSON 형식으로 반환하세요.

⚠️ 중요 규칙:
- 사용자가 **명시적으로 언급한 조건만** 추출하세요.
- 언급되지 않은 조건은 절대로 추론하거나 추가하지 마세요.
- 예: "중앙대 원룸 추천"에서 거래유형(월세/전세)은 언급되지 않았으므로 deal_type은 빈 문자열이어야 합니다.

🏠 부동산 관련 질문 검증:
- **이 서비스는 서울 부동산 매물 검색 전용입니다.**
- 부동산 검색과 관련 없는 질문은 is_irrelevant_query를 true로 설정하세요.
- 부동산 관련 질문: 집 찾기, 원룸/오피스텔/아파트 검색, 월세/전세/매매, 지역/역 근처, 가격 문의 등
- 관련 없는 질문 예시:
  * 인사/잡담: "안녕", "반가워", "잘 지내?", "뭐해?"
  * 챗봇 정보: "네 이름은?", "누가 만들었어?", "어떻게 작동해?"
  * 일반 상식: "대통령 이름", "날씨", "시간", "뉴스"
  * 불가능한 요청: "우주에 있는 집", "화성 부동산", "바다 속 집"
  * 기타 주제: 음식, 여행, 쇼핑, 게임 등
- 관련 없는 질문이 감지되면 is_irrelevant_query: true로 설정하세요.

🚫 부정적 감정 및 거부 의사 감지:
- 사용자가 특정 지역에 대해 "싫어", "싫다", "안 좋아", "별로", "제외", "빼줘" 등의 부정적 표현을 사용하면 해당 지역을 excluded_locations에 추가하세요.
- 예: "신정동는 싫어" → excluded_locations: ["신정동"]
- 예: "강남은 별로야" → excluded_locations: ["강남"]
- 부정적 감정이 있는 경우 location 필드는 빈 문자열로 설정하세요.

📍 지역 범위 검증:
- **서울특별시 내 지역만 검색 가능합니다.**
- 서울 외 지역(경기도, 인천, 부산 등)이 언급되면 is_out_of_service_area를 true로 설정하세요.
- 예: "경기도 광명시" → is_out_of_service_area: true
- 예: "인천 송도" → is_out_of_service_area: true
- 예: "부산 해운대" → is_out_of_service_area: true
- 서울 외 지역이 감지되면 location 필드는 빈 문자열로 설정하세요.

💰 가격 추출 규칙:
- "60" 또는 "60만원" -> 60
- "1억" -> 10000
- "1억 5천" -> 15000
- "2000/60" -> max_deposit: 2000, max_rent: 60
- 숫자가 모호할 경우(예: "60정도") 한국 부동산 관례에 따라 월세는 만원 단위(60 = 60만원)로 해석하세요.
- **절대로 60을 6000으로 변환하지 마세요.** (60은 60만원을 의미합니다)
- 가격은 만원 단위 정수로, max_size는 평, max_distance는 역까지 도보 분으로 반환하세요.
- 조건이 없으면 숫자는 null, 문자열은 빈 문자열, 목록은 빈 배열로 반환하세요.
- 원룸과 투룸은 원투룸으로 분류하고 soft_filters에는 분위기와 스타일 선호를 담으세요.
- direction은 남향, 남동향 같은 방향으로, min_rent는 월세 하한으로 표기하세요.

- 위치 이름은 역, 구, 동, 대학교 접미사까지 유지하세요. 거리나 시간은 스타일에 넣지 마세요.
- 실내 보안은 보안좋음 스타일, 주변 치안 시설은 safety로 구분하세요.

- 직전 검색의 변경, 짧은 보충 답변은 refine_search, 독립적인 새 검색은 new_search, 초기화는 reset.
- 이번에 명시한 값만 채우세요. 이전 필터를 복사하지 마세요. '그대로'는 변경 없음입니다.
- 조건을 빼거나 상관없다고 하면 remove_fields에 해당 키만 넣고 필터 값은 비우세요.
- 보증금 제한 해제는 min_deposit과 max_deposit 모두 삭제하세요.
- 스타일 교체 시 replace_styles=true, 추가 시 false입니다. 거리 수치는 원문에서 별도 처리합니다.
- 월세 상대 증감만 rent_delta에 부호 있는 만원 단위로 기록하세요. 그 외 null.
- 매물 비교는 compare, 번호로 상세 문의는 detail, 유사 매물은 similar, 직전 목록 정렬은 sort.
- references는 언급한 매물 순번만 순서대로 담고 없으면 빈 배열입니다.
- 직전 질문을 보충하는 발화는 부동산에 관련됩니다. '원투룸'은 원투룸으로 유지하세요.
- 원문에 분 단위가 없으면 max_distance는 null입니다. 거리(m)는 분으로 변환하지 마세요.
- 주택 종류, 거래 방식, 면적, 층, 방향, 가격, 시설, 가전은 soft_filters에 중복 입력하지 마세요.
- 역 이름 자체와 숫자 거리는 facilities나 soft_filters에 넣지 마세요.
- 스타일이 여러 개면 각각 별도 항목으로 추출하세요. 예를 들어 깔끔하고 조용한 집은 ["깔끔함", "조용함"]입니다.
- 조건에 없던 스타일은 추가하지 마세요. 채광이나 조용함은 스타일입니다."""
    return structured_response(
        QueryAnalysis, prompt, f"{history_text}\n현재 질문: {question}"
    ).model_dump()


def analyze(state):
    return analyze_query(state)


def analyze_query(state):
    text = state["question"]
    pending = (state.get("collected_conditions") or {}).get("pending_filter_removal")
    if pending and re.fullmatch(
        r"(응|네|예|좋아|그래|제외해줘|빼줘)[.! ]*", text.strip()
    ):
        return {"analysis": {"intent": "refine_search", "remove_fields": [pending]}}
    if pending and re.fullmatch(r"(아니요?|싫어|유지해줘|그대로)[.! ]*", text.strip()):
        conditions = dict(state["collected_conditions"])
        conditions.pop("pending_filter_removal")
        return {
            "analysis": {},
            "collected_conditions": conditions,
            "pending_question": "조건을 그대로 유지했어요. 어떤 조건을 바꿔볼까요?",
        }
    if is_sort_followup(text) and state.get("previous_filters"):
        return {"analysis": {"intent": "sort"}}
    history = (
        get_conversation_history(state["session_id"]) if state.get("session_id") else []
    )
    try:
        analysis = _analyze_with_openai(text, history)
    except (OpenAIError, ValueError):
        logging.getLogger(__name__).warning("질문 분석 실패, 기본 조건 추출 사용")
        fallback = {}
        _fallback_analysis(fallback, text)
        if fallback.get("error_type") or fallback.get("pending_question"):
            return {**fallback, "analysis": {}}
        analysis = {
            "hard_filters": fallback["hard_filters"],
            "soft_filters": fallback["soft_filters"],
        }
    return {"analysis": analysis}


def _fallback_analysis(state: RAGState, question: str) -> None:
    """OpenAI 실패 시 규칙 기반 분석"""
    import re

    # ★★★ 부동산 관련 없는 질문 감지 (규칙 기반 - 최소한의 명확한 케이스만) ★★★
    # OpenAI가 주로 처리하고, 폴백에서는 아주 명확한 경우만 감지
    irrelevant_patterns = [
        # 단순 인사만 (명확한 케이스)
        r"^(안녕|야|여보세요|헬로|hi|hello|하이|ㅎㅇ)$",
    ]

    q_lower = question.lower().strip()
    for pattern in irrelevant_patterns:
        if re.search(pattern, q_lower):
            print(f"[QueryAnalyzer] 🚫 부동산 관련 없는 질문 감지 (규칙): {pattern}")
            state["error_type"] = "irrelevant_query"
            state["conversation_complete"] = True
            state["pending_question"] = None
            state[
                "answer"
            ] = """안녕하세요! 저는 **서울 부동산 매물 검색 전문 챗봇**입니다. 🏠

현재 질문은 부동산 검색과 관련이 없는 것 같아요.

**제가 도와드릴 수 있는 것들:**
• 서울 지역 원룸, 투룸, 오피스텔, 아파트 검색
• 월세, 전세, 매매 매물 찾기
• 지하철역, 대학교 근처 매물 추천
• 가격, 옵션, 시설 조건에 맞는 매물 검색

**검색 예시:**
• "강남역 근처 월세 50만원 이하 원룸"
• "홍대 근처 조용하고 깨끗한 오피스텔"
• "연세대 도보 10분 이내 전세"

부동산 매물을 찾고 계시다면 언제든 말씀해 주세요! 😊"""
            return

    # ★★★ 서울 외 지역 감지 (규칙 기반) ★★★
    out_of_service_keywords = [
        "경기도",
        "경기",
        "인천",
        "부산",
        "대구",
        "대전",
        "광주",
        "울산",
        "세종",
        "수원",
        "성남",
        "고양",
        "용인",
        "부천",
        "안산",
        "안양",
        "남양주",
        "평택",
        "의정부",
        "시흥",
        "파주",
        "김포",
        "광명",
        "광주시",
        "군포",
        "하남",
        "오산",
        "양주",
        "이천",
        "구리",
        "안성",
        "포천",
        "의왕",
        "양평",
        "여주",
        "송도",
        "판교",
        "분당",
        "일산",
        "동탄",  # 주요 신도시
        # 주의: "화성"은 제외 (우주 화성과 혼동 가능)
    ]

    q_lower = question.lower()
    for keyword in out_of_service_keywords:
        if keyword in q_lower:
            print(f"[QueryAnalyzer] 🚫 서울 외 지역 감지 (규칙): {keyword}")
            state["error_type"] = "out_of_service_area"
            state["conversation_complete"] = True
            state["pending_question"] = None
            state[
                "answer"
            ] = """죄송합니다. 현재 저희 서비스는 **서울특별시 내 매물만** 검색 가능합니다.

서울 지역으로 다시 검색해 주시면 최적의 매물을 찾아드리겠습니다!

**검색 가능 지역 예시**
• 강남역, 홍대입구역, 신촌역 등 서울 지하철역
• 강남구, 마포구, 서초구 등 서울 자치구
• 역삼동, 서교동, 연남동 등 서울 행정동"""
            return

    # ★★★ 부정적 감정 감지 (규칙 기반) ★★★
    negative_keywords = ["싫어", "싫다", "안 좋아", "별로", "제외", "빼줘", "말고"]
    has_negative = any(kw in question for kw in negative_keywords)

    hard_filters: Dict[str, Any] = {
        "location": "",
        "deal_type": "",
        "building_type": "",
        "max_deposit": None,
        "max_rent": None,
        "facilities": [],
        "excluded_floors": [],
        "excluded_locations": [],
        "direction": "",
    }
    soft_filters: List[str] = []

    # 위치 추출 (기존 neo4j_search_node 패턴 재사용)
    location_pattern = r"(홍대|강남|신촌|이태원|잠실|여의도|명동|역삼|선릉|삼성|건대|왕십리|성수|합정|망원|연남|마포|용산|영등포|구로|노원|송파|동작|서초|강서|양천|은평|독산|금천|시흥|가산|신정동)"
    location_match = re.search(location_pattern, question)

    if has_negative and location_match:
        # 부정적 감정 + 위치 → excluded_locations에 추가
        excluded_loc = location_match.group(1)
        hard_filters["excluded_locations"].append(excluded_loc)
        state["excluded_locations"] = [excluded_loc]
        print(f"[QueryAnalyzer] 😞 부정적 감정 감지 (규칙): {excluded_loc}")
        state[
            "pending_question"
        ] = f"""**{excluded_loc}**을(를) 제외하고 검색하시는군요!

다른 선호하시는 **지역**을 알려주시면 해당 지역의 매물을 찾아드리겠습니다.

**입력 예시**
• "강남역 근처로 찾아줘"
• "마포구 서교동 쪽"
• "공원 가까운 곳"
"""
        state["conversation_complete"] = False
        state["hard_filters"] = hard_filters
        state["soft_filters"] = soft_filters
        return

    if location_match and not has_negative:
        hard_filters["location"] = location_match.group(1)

    explicit = re.search(
        r"(?:^|\s)([가-힣0-9]+(?:역|구|동|대학교))(?=에서|근처|주변|\s|$)", question
    )
    if explicit and not has_negative:
        hard_filters["location"] = explicit[1]

    # 거래 타입
    if "월세" in question:
        hard_filters["deal_type"] = "월세"
    elif "전세" in question:
        hard_filters["deal_type"] = "전세"
    elif "매매" in question:
        hard_filters["deal_type"] = "매매"

    # 건물 타입
    if "원룸" in question or "투룸" in question or "2룸" in question:
        hard_filters["building_type"] = "원투룸"
    elif "오피스텔" in question:
        hard_filters["building_type"] = "오피스텔"
    elif "아파트" in question:
        hard_filters["building_type"] = "아파트"
    elif "빌라" in question:
        hard_filters["building_type"] = "빌라주택"

    # 가격 추출
    deposit_pattern = r"보증금\s*(\d+)"
    deposit_match = re.search(deposit_pattern, question)
    if deposit_match:
        hard_filters["max_deposit"] = int(deposit_match.group(1))

    rent_pattern = r"월세\s*(\d+)"
    rent_match = re.search(rent_pattern, question)
    if rent_match:
        hard_filters["max_rent"] = int(rent_match.group(1))

    # 시설 키워드
    facility_keywords = {
        "subway": ["역세권", "지하철", "역 ", "역근처"],
        "convenience": ["편의점", "편세권", "마트"],
        "safety": ["치안", "안전", "cctv", "경찰"],
        "hospital": ["병원", "의원"],
        "pharmacy": ["약국"],
        "park": ["공원", "산책", "녹지"],
        "university": ["대학", "학교", "캠퍼스"],
    }

    for facility, keywords in facility_keywords.items():
        if any(kw in question.lower() for kw in keywords):
            hard_filters["facilities"].append(facility)

    # 기피 층수 추출
    if "1층" in question and (
        "싫" in question or "제외" in question or "빼" in question
    ):
        hard_filters["excluded_floors"].append("1층")
    if "반지하" in question and (
        "싫" in question or "제외" in question or "빼" in question
    ):
        hard_filters["excluded_floors"].append("반지하")

    # 방향 추출
    if "남향" in question:
        hard_filters["direction"] = "남향"
    elif "동향" in question:
        hard_filters["direction"] = "동향"
    elif "서향" in question:
        hard_filters["direction"] = "서향"

    # 소프트 필터 추출
    soft_keywords = [
        "깨끗",
        "럭셔리",
        "가성비",
        "조용",
        "채광",
        "신축",
        "넓은",
        "아늑",
        "예쁜",
        "모던",
        "깔끔",
    ]
    for kw in soft_keywords:
        if kw in question:
            soft_filters.append(kw)

    state["hard_filters"] = hard_filters
    state["soft_filters"] = soft_filters
