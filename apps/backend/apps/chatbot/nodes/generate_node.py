import json
import re

from openai import OpenAIError

from apps.chatbot.llm import FollowUps, structured_response
from apps.chatbot.state import RAGState

from . import listing_facts, preference_evidence


def format_distance(detail, kind="subway"):
    from .neo4j_search_node import LABELS

    name = detail.get("name") or LABELS[kind]
    if kind == "subway" and not name.split("(")[0].endswith("역"):
        name = name.replace("(", "역(", 1) if "(" in name else name + "역"
    elif kind != "subway" and LABELS[kind] not in name:
        name = f"{LABELS[kind]} {name}"
    text = f"{name} 직선 {detail['dist']}m"
    minutes = detail.get("time")
    if minutes is not None:
        text += f" (도보 약 {minutes}분)" if minutes else " (도보 1분 미만 추정)"
    return text


def maintenance(trade):
    raw = str(trade.get("관리비", "")).strip()
    if raw in ("없음", "관리비 없음", "0원"):
        return 0
    amount = re.match(
        r"(?:(?:관리비 합계\s*)?(?:정액 관리비|기타 부과)?\s*)(\d+(?:\.\d+)?)만\s*원(?:\s|$)",
        raw,
    )
    return float(amount[1]) if amount else None


def facts(row, item, state):
    h = state["hard_filters"]
    deal = row["deal_type"]
    value = row["sale_price"] if deal == "매매" else row["deposit"]
    rent = row["monthly_rent"]
    fee = maintenance(row["trade_info"])
    monthly = deal in ("월세", "단기임대")
    price = (
        f"보증금 {value:,}만원, 월세 {rent:,}만원"
        if monthly
        else f"{deal} {value:,}만원"
    )
    if deal == "단기임대":
        price = "단기임대 " + price
    total = rent + fee if monthly and fee is not None else None
    cost = price + (" · 관리비 미확인" if fee is None else f" · 관리비 {fee:g}만원")
    if total is not None:
        cost += f" · 월 합계 약 {total:g}만원(월세+관리비)"
    if monthly and h.get("max_rent") is not None:
        cost += f" · 월세 상한까지 {h['max_rent'] - rent:,}만원"
    info = row["listing_info"]
    size = listing_facts.area(info)
    options = listing_facts.amenities(info, row["additional_options"])
    room = [
        f"전용 {size:g}㎡ ({size * 0.3025:.1f}평)" if size else "",
        info.get("방/욕실개수"),
        info.get("해당층/전체층"),
        listing_facts.direction(info.get("주실기준/방향")),
    ]
    fields = {"cost": cost, "area": " · ".join(x for x in room if x and x != "-")}
    if item.get("poi_details"):
        fields["station"] = format_distance(item["poi_details"][0])
    fields["facilities"] = " · ".join(
        format_distance(v, k)
        for k, v in item.get("nearby", {}).items()
        if k != "subway"
    )
    if item.get("evidence"):
        fields["style"] = preference_evidence.explain(item["evidence"])
    if options:
        options.sort(key=lambda v: not any(o in v for o in h.get("options", [])))
        fields["options"] = "확인된 옵션 " + ", ".join(
            options[: 12 if state["intent"] == "detail" else 5]
        )
    return {k: v for k, v in fields.items() if v}, total, size


def summary(state, cards, ranks):
    overview = preference_evidence.overview(state, ranks)
    if overview and state["intent"] not in ("detail", "compare", "similar", "sort"):
        return overview
    if state["intent"] == "detail":
        return "직전 추천 매물의 등록 정보예요."
    if state.get("similar_id"):
        return "기존 필수 조건을 유지하고 기준 매물을 제외한 뒤 매물 설명의 유사도순으로 골랐어요."
    lines = [overview] if overview else []
    if state.get("style_filter_removed"):
        lines.append(
            "선호 조건과 일치하는 결과를 확인하지 못해 필수 조건에 맞는 매물을 보여드려요."
        )
    if state["search_strategy"] == "filters" and not re.search(
        "순|비싼|저렴", state["question"]
    ):
        lines.append(
            "월세가 낮은 순으로, 같은 월세는 보증금이 낮은 순으로 골랐어요."
            if state["hard_filters"]["deal_type"] in ("월세", "단기임대")
            else "가격이 낮은 순으로 골랐어요."
        )
    if len(cards) > 1:
        deals = state["sql_results"][: len(cards)]
        renting = deals[0]["deal_type"] in ("월세", "단기임대")
        for label, values, unit, choose in (
            (
                "보증금이 가장 낮은" if renting else "가격이 가장 낮은",
                [r["sale_price"] or r["deposit"] for r in deals],
                "만원",
                min,
            ),
            ("월세와 관리비 합계가 가장 낮은", [c[1] for c in cards], "만원", min),
            ("전용면적이 가장 넓은", [c[2] for c in cards], "㎡", max),
            (
                "역 직선거리가 가장 짧은",
                [
                    (p.get("poi_details") or [{}])[0].get("dist")
                    for p in state["graph_results"][: len(cards)]
                ],
                "m",
                min,
            ),
        ):
            if not renting and "월세" in label:
                continue
            if None in values or len(set(values)) == 1:
                continue
            best = choose(values)
            winners = ", ".join(
                f"{r}번" for r, v in zip(ranks, values, strict=True) if v == best
            )
            lines.append(f"{label} 매물은 {winners}({best:g}{unit})예요.")
    return " ".join(lines)


def recommendation_intro(state, ranks):
    filters = state["hard_filters"]
    terms = [
        filters.get("location"),
        filters.get("building_type"),
        None
        if filters.get("deal_type") == "월세" and filters.get("max_rent")
        else filters.get("deal_type"),
    ]
    for key, name in (("max_deposit", "보증금"), ("max_rent", "월세")):
        if filters.get(key) is not None:
            terms.append(f"{name} {filters[key]:,}만원 이하")
    for kind, bound in (filters.get("limits") or {}).items():
        if kind in ("subway", "park") and bound.get("dist"):
            label = "역" if kind == "subway" else "공원"
            terms.append(f"{label}에서 직선 {bound['dist']:g}m 이내")
    title = " · ".join(str(t) for t in terms if t)
    overview = preference_evidence.overview(state, ranks)
    return f"{title} 조건으로 {len(ranks)}건을 골랐어요." + (
        " " + overview if overview else ""
    )


def generate(state: RAGState):
    context = []
    for row, item in zip(state["sql_results"], state["graph_results"], strict=True):
        row = {k: v for k, v in row.items() if k != "url"}
        context.append(
            {
                **item,
                "postgres_details": row,
                "detail_link": f"[📋 상세보기](/landDetail/{row['land_id']})",
                "formatted_poi": ", ".join(
                    format_distance(p) for p in item.get("poi_details", [])
                ),
            }
        )
    visible = context[:3]
    cards = [facts(p["postgres_details"], p, state) for p in visible]
    ranks = (
        state["reference_ranks"]
        if state["intent"] in ("detail", "compare")
        else list(range(1, len(cards) + 1))
    )
    highlights = []
    questions = []
    try:
        suggestions = structured_response(
            FollowUps,
            "서울 매물 추천입니다. 질문과 조건을 보고 각 매물에서 먼저 설명할 실제 항목 키를 순서대로 하나씩 고르세요. "
            "사용자가 이어서 할 수 있는 짧은 조건 변경이나 매물 비교 질문 두 개도 작성하세요. 링크와 줄바꿈은 제외하세요.",
            json.dumps(
                {
                    "question": state["question"],
                    "filters": state["hard_filters"],
                    "preferences": preference_evidence.preferences(state),
                    "listings": {
                        rank: {k: v for k, v in card[0].items() if k != "style"}
                        for rank, card in zip(ranks, cards, strict=True)
                    },
                },
                ensure_ascii=False,
            ),
        )
        if isinstance(suggestions.highlights, list):
            highlights = suggestions.highlights
        questions = [
            q.strip()
            for q in suggestions.questions
            if q.strip() and not re.search(r"[\n\r<>\[\]/]|https?", q)
        ]
    except (ValueError, OpenAIError):
        pass
    compact = state["intent"] not in (
        "compare",
        "detail",
        "sort",
        "similar",
    ) and not state.get("explicit_order")
    parts = [
        recommendation_intro(state, ranks) if compact else summary(state, cards, ranks)
    ]
    for i, (rank, card, item) in enumerate(zip(ranks, cards, visible, strict=True)):
        row = item["postgres_details"]
        fields = card[0]
        if compact:
            h = state["hard_filters"]
            keep = {"style", "cost", "facilities"}
            if (
                (h.get("location") or "").endswith("역")
                or "subway" in (h.get("facilities") or [])
                or "역" in state["question"]
            ):
                keep.add("station")
            if h.get("options") or re.search(
                "옵션|가전|가구|보안|수납|설비", state["question"]
            ):
                keep.add("options")
            if (
                h.get("direction")
                or h.get("excluded_floors")
                or re.search("방향|층|방 수|욕실", state["question"])
            ):
                keep.add("area")
            fields = {k: v for k, v in fields.items() if k in keep}
            fields["cost"] = fields["cost"].split(" · 월 ")[0].split(" · 월세 상한")[0]
            if card[2] and "area" not in fields:
                fields["cost"] += f" · 전용 {card[2]:g}㎡"
        key = highlights[i] if i < len(highlights) else "cost"
        first = "style" if "style" in fields else key if key in fields else "cost"
        lines = [
            f"**{rank}순위**",
            f"- {row['address']} · {row['building_type']}",
            f"- **{fields[first]}**",
        ]
        lines.extend("- " + v for k, v in fields.items() if k != first)
        parts.append("\n".join([*lines, item["detail_link"]]))
    if questions:
        parts.append("💡 추가질문\n" + "\n".join(questions[:2]))
    return {"answer": "\n\n".join(filter(None, parts)), "graph_results": context}
