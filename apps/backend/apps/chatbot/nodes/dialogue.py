"""Apply turn-level updates to the previous constraints without copying old results."""

import re
from copy import deepcopy

from .neo4j_search_node import UNITS, requirements, set_limits
from .preference_evidence import priority
from .style_mapping import map_style_keywords

RESET = re.compile(r"처음부터|모두 초기화|조건 초기화|다 지워")
DELETE = re.compile(r"상관없|상관 없|제한 없|무관|없애|해제|빼줘|제거")
FIELDS = {
    "건물 유형": "building_type",
    "건물 종류": "building_type",
    "보증금": "max_deposit",
    "월세": "max_rent",
    "면적": "max_size",
    "방향": "direction",
    "옵션": "options",
    "채광": "style",
    "스타일": "style",
    "층수": "excluded_floors",
}
PRICES = ("min_deposit", "max_deposit", "max_rent", "min_rent")
LISTS = ("options", "facilities", "excluded_floors", "excluded_locations")


# When both the field and the bound are explicit, keep the user's exact amount.
# Relative changes and bare numbers still require the dialogue context.
BOUND = re.compile(
    r"(월세|보증금|전세(?:가)?|매매(?:가)?)(?:은|는|도|을|를|이|가)?\s*"
    r"(?:(최대|최소|상한|하한)(?:은|는|을|이)?\s*)?"
    r"(\d+(?:,\d{3})*)\s*(억|천|백)?\s*(?:만\s*원?|원)?\s*"
    r"(?:은|는|을|를)?\s*"
    r"(이하|까지|이상|부터|이내|넘(?:기)?지\s*(?:않|말)|안\s*넘|초과하지\s*않|미만|초과)?"
)


def explicit_bounds(text):
    bounds = {}
    for match in BOUND.finditer(text):
        field, prefix, num, unit, suffix = match.groups()
        if not (prefix or suffix) or re.match(r"\d|\.\d", text[match.end() :]):
            continue
        if not suffix and re.match(
            r"(?:만|씩)?\s*(?:더|올|내|높|낮|줄|늘)", text[match.end() :]
        ):
            continue
        if "원" in match[0] and not unit and not re.search(r"만\s*원", match[0]):
            continue
        name = "rent" if field == "월세" else "deposit"
        lower = prefix in ("최소", "하한") or suffix in ("이상", "부터", "초과")
        scale = {"억": 10000, "천": 1000, "백": 100, None: 1}[unit]
        amount = int(num.replace(",", "")) * scale
        bounds[("min_" if lower else "max_") + name] = amount + {
            "미만": -1,
            "초과": 1,
        }.get(suffix, 0)
    return bounds


def prior(state):
    collected = state.get("collected_conditions") or {}
    if collected:
        return (
            deepcopy(
                collected.get("filters")
                or {
                    **{
                        k: v
                        for k, v in collected.items()
                        if k
                        in (
                            "location",
                            "deal_type",
                            "building_type",
                            *LISTS,
                            "limits",
                            "direction",
                            "max_size",
                        )
                    },
                    **collected.get("price_info", {}),
                }
            ),
            collected.get("style", []),
        )
    prev = state.get("previous_filters") or {}
    return deepcopy(prev.get("hard_filters") or {}), (
        prev.get("soft_filters") or []
    ) + (prev.get("unmapped_styles") or [])


def reference_intent(text, analysis):
    ranks = [int(n) for n in re.findall(r"(\d+)\s*(?:번|순위|위)", text)]
    if not ranks:
        ranks = analysis.get("references") or []
    intent = analysis.get("intent", "refine_search")
    if ranks and re.search("비슷|유사", text):
        intent = "similar"
    elif ranks and "비교" in text:
        intent = "compare"
    elif (
        ranks
        and intent in ("new_search", "refine_search")
        and not re.search("호선|출구", text)
    ):
        intent = "detail"
    return intent, ranks


def update(state):
    a = state["analysis"]
    text = state["question"]
    if state.get("error_type") or state.get("pending_question"):
        return {}
    if a.get("is_out_of_service_area"):
        return {
            "error_type": "out_of_service_area",
            "answer": "서울 지역 매물만 검색할 수 있어요.",
        }
    intent, ranks = reference_intent(text, a)
    reset = bool(RESET.search(text) or intent == "reset")
    if a.get("is_irrelevant_query") and not reset:
        return {
            "error_type": "irrelevant_query",
            "answer": "서울에서 찾는 집의 지역이나 조건을 알려주세요.",
        }
    h, styles = prior(state)
    delta = {
        k: v
        for k, v in (a.get("hard_filters") or {}).items()
        if v not in ("", None, [])
    }
    bounds = explicit_bounds(text)
    if bounds and intent in ("new_search", "refine_search"):
        delta.update(bounds)
    if intent in ("detail", "compare", "sort", "similar"):
        h, styles = prior({"previous_filters": state.get("previous_filters")})
        a = {}
        delta = {}
    drop = set(a.get("remove_fields") or [])
    drop.difference_update(bounds)
    # A replacement can be parsed both as a removal and as a new value.
    if intent in ("new_search", "refine_search"):
        replacement = re.search(
            r"(?:말고|대신)\s*(원투룸|원룸|투룸|빌라주택|빌라|오피스텔|아파트)(?=만|으로|로|[ .,!~?]|$)",
            text,
        )
        if replacement:
            kind = replacement[1]
            delta["building_type"] = {
                "원룸": "원투룸",
                "투룸": "원투룸",
                "빌라": "빌라주택",
            }.get(kind, kind)
            drop.discard("building_type")
    follow = re.search(
        r"그대로|바꿔|변경|그중|거기에|아까|추가|넓혀|좁혀|말고|올려|낮춰|만 해줘", text
    )
    if not drop and DELETE.search(text) and not bounds:
        for phrase, key in FIELDS.items():
            if re.search(phrase + r"[^,.\d]{0,8}(?:" + DELETE.pattern + ")", text):
                drop.add(key)
    if "max_deposit" in drop and "보증금" in text and not re.search("상한|최대", text):
        drop.add("min_deposit")
    fresh = (
        intent == "new_search"
        and not (follow or drop or state.get("collected_conditions"))
        and delta.get("location")
    )
    if reset or fresh:
        h, styles = {}, []
    if delta.get("location") and delta["location"] != h.get("location"):
        for key in ("district", "limits", "facilities", "max_distance"):
            h.pop(key, None)
    if (
        delta.get("deal_type")
        and delta["deal_type"] != h.get("deal_type")
        and h.get("deal_type")
    ):
        for key in PRICES:
            h.pop(key, None)
    for key in drop:
        h.pop(key, None)
        delta.pop(key, None)
        if key == "facilities":
            h.pop("max_distance", None)
            h.pop("limits", None)
        if key == "limits":
            h.pop("max_distance", None)
    if (
        "style" in drop
        or a.get("replace_styles")
        or a.get("condition_change_intent") == "style"
    ):
        styles = []
    if (
        a.get("rent_delta")
        and "max_rent" not in bounds
        and h.get("max_rent") is not None
    ):
        delta["max_rent"] = h["max_rent"] + a["rent_delta"]
    for key in LISTS:
        if key in delta:
            delta[key] = list(dict.fromkeys([*(h.get(key) or []), *delta[key]]))
    h.update(delta)
    new_styles = (
        []
        if intent in ("detail", "compare", "sort", "similar")
        or ("style" in drop and not a.get("replace_styles"))
        else [
            s
            for s in a.get("soft_filters", [])
            if not UNITS.search(s)
            and not re.fullmatch(
                r"(?:두|모든|각|이)?\s*조건(?:을|이|은)?\s*(?:모두|다|전부)?\s*(?:중요|필수|충족)(?:함|해|한)?",
                s.strip(),
            )
        ]
    )
    if (
        "보안" in text
        and "safety" in delta.get("facilities", [])
        and not re.search("치안|주변|경찰|귀가|동네", text)
    ):
        h["facilities"].remove("safety")
        new_styles.append("보안좋음")
    if "풀옵션" in (h.get("options") or []):
        new_styles.append("풀옵션")
        h["options"].remove("풀옵션")
    if intent not in ("detail", "compare", "sort", "similar"):
        set_limits(h, text)
    tags, words = map_style_keywords([*styles, *new_styles])
    previous = state.get("collected_conditions") or state.get("previous_filters") or {}
    ranking = priority(
        text, None if fresh or reset else previous.get("ranking_priority")
    )
    collected = {
        "ranking_priority": ranking,
        **h,
        "filters": h,
        "style": tags + words,
        "price_info": {k: h[k] for k in PRICES if k in h},
    }
    return {
        "ranking_priority": ranking,
        "hard_filters": h,
        "soft_filters": tags,
        "unmapped_styles": words,
        "collected_conditions": collected,
        "intent": intent,
        "references": ranks,
        "reset_session": bool(reset or fresh),
    }


def validate(state):
    if state.get("error_type") or state.get("pending_question"):
        return {"conversation_complete": False}
    h = state["hard_filters"]
    intent = state["intent"]
    if intent in ("detail", "compare", "similar", "sort"):
        ids = state.get("cached_property_ids") or []
        ranks = state["references"] or (
            list(range(1, len(ids) + 1)) if intent in ("compare", "sort") else [1]
        )
        ranks = list(dict.fromkeys(ranks))
        if (
            not ids
            or any(i < 1 or i > len(ids) for i in ranks)
            or (intent == "compare" and len(ranks) < 2)
            or (intent == "similar" and len(ranks) != 1)
        ):
            return {
                "error_type": "invalid_reference",
                "answer": "직전 추천 목록에 해당 번호가 없어요. 표시된 매물 번호를 확인해 주세요.",
            }
        selected = [ids[i - 1] for i in ranks]
        if intent == "similar":
            return {
                "conversation_complete": True,
                "similar_id": selected[0],
                "search_strategy": "geo_hybrid" if requirements(h) else "hybrid",
            }
        return {
            "conversation_complete": True,
            "reference_ids": selected,
            "reference_ranks": ranks,
            "search_strategy": intent,
        }
    missing = []
    if not h.get("location") and not h.get("facilities"):
        missing.append("location")
    if not h.get("deal_type"):
        missing.append("deal_type")
    if missing:
        return {
            "conversation_complete": False,
            "missing_conditions": missing,
            "pending_question": "서울 어느 구·동이나 역 근처를 찾으세요?"
            if missing[0] == "location"
            else "월세, 전세, 매매, 단기임대 중 어떤 거래를 원하세요?",
        }
    for low, high, label in (
        ("min_rent", "max_rent", "월세"),
        ("min_deposit", "max_deposit", "보증금"),
    ):
        if h.get(low, 0) > h.get(high, float("inf")):
            return {
                "conversation_complete": False,
                "pending_question": f"{label} 하한이 상한보다 높아요. 원하는 범위를 다시 알려주세요.",
            }
    pref = bool(state["soft_filters"] or state["unmapped_styles"])
    strategy = (
        ("geo_hybrid" if pref else "geo")
        if requirements(h)
        else ("hybrid" if pref else "filters")
    )
    return {"conversation_complete": True, "search_strategy": strategy}


def plan(state):
    if state.get("error_type"):
        return {
            "answer": state.get("answer")
            or "검색 서비스에 연결하지 못했어요. 잠시 후 다시 시도해 주세요."
        }
    if state.get("sql_results"):
        return {}
    if state.get("similar_id"):
        return {"answer": "같은 조건에서 유사한 다른 매물을 찾지 못했어요."}
    h = state["hard_filters"]
    collected = dict(state["collected_conditions"])
    message = "조건을 모두 만족하는 매물이 없어요. "
    for key, label in (
        ("direction", "방향"),
        ("options", "필수 옵션"),
        ("max_size", "면적 상한"),
        ("excluded_floors", "층 제외"),
        ("building_type", "건물 유형"),
        ("limits", "지정 거리·시간"),
        ("max_rent", "월세 상한"),
        ("max_deposit", "가격 상한"),
        ("min_deposit", "가격 하한"),
        ("min_rent", "월세 하한"),
        ("facilities", "주변 시설"),
    ):
        if h.get(key):
            collected["pending_filter_removal"] = key
            message += f"{label} 조건만 {'기본 범위로 바꿔' if key == 'limits' else '해제하고'} 다시 찾아볼까요?"
            break
    else:
        message += "어느 지역으로 바꿔볼까요?"
    return {
        "pending_question": message,
        "conversation_complete": False,
        "collected_conditions": collected,
    }
