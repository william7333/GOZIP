"""Check preferences against listing text, without treating similarity as a fact."""

import re
from collections import Counter
from functools import lru_cache

from .style_mapping import get_keywords_for_tag

# Query the original description independently from the generated tags and summary.
TERMS = {
    "깔끔함": ("깔끔", "깨끗", "청결"),
    "럭셔리함": ("럭셔리", "고급", "하이엔드", "프리미엄"),
    "세련됨": ("세련", "감각적", "스타일리시", "스타일리쉬", "트렌디"),
    "리모델링": ("리모델링", "올수리", "전체 수리"),
    "분리형원룸": ("분리형", "주방 분리", "주방이 분리", "공간 분리"),
    "실용적임": ("공간 활용", "효율적", "실용적"),
    "채광좋음": ("채광", "햇살", "햇빛", "햇볕", "일조량", "해가 잘"),
    "조용함": ("조용", "한적", "고요", "소음 없음", "소음 없는", "소음 걱정 없는"),
    "넓은공간": ("넓은", "널찍", "넓고", "넓은 방"),
    "풀옵션": ("풀옵션", "풀 옵션"),
    "주차가능": ("주차 가능", "주차 가능함", "주차 무료"),
    "신축": ("신축", "새 건물", "첫 입주"),
    "복층구조": ("복층",),
    "테라스있음": ("테라스",),
    "탁트인전망": ("탁 트인", "전망 좋은", "뷰 좋은", "막힘 없는"),
    "수납공간많음": ("수납공간 넉넉", "수납 넉넉", "수납공간 많은", "수납공간이 많"),
    "반려동물가능": ("반려동물 가능", "반려견 가능", "애완동물 가능", "반려동물 환영"),
    "보안좋음": ("보안", "이중 잠금", "경비원", "CCTV"),
    "가성비좋음": ("가성비", "저렴", "합리적인 가격"),
}
# For ambiguous words, require the relevant positive claim in the same clause.
POSITIVE = {
    "럭셔리함": r"럭셔리|하이엔드|고급스|(?:고급|프리미엄)\s*(?:인테리어|마감|자재|주택|빌라|오피스텔|원룸|가구|스럽|아파트|레지던스|맨션|스튜디오|내장재)",
    "채광좋음": r"(채광|햇살|햇빛|햇볕|일조|해가|빛이).{0,10}(좋|잘|가득|풍부|우수|최고|굿|good|뛰어|훌륭|충분|밝|환하|쏟아|들어|확보|만점)",
    "조용함": r"조용|고요|한적|소음.{0,7}없|시끄럽지\s*않",
    "주차가능": r"주차.{0,6}(가능|무료|포함)",
    "반려동물가능": r"(반려|애완|강아지|고양이|펫).{0,10}(가능|허용|환영)",
}
INDIRECT = {
    "깔끔함": r"(?:리모델링|도배|올수리|입주\s*청소)\s*(?:완료|마침|했습니다)",
    "채광좋음": r"남향|남동향|남서향",
    "조용함": r"방음\s*(?:공사|시공|창)|이중창",
}
AD = re.compile(
    r"원하시는|싶은 분|찾는 분|사용하실|구하는 분|추천드리는|매물을 찾|중개|상담|계약|일처리|일\s*처리|보여드|구해드|찾아드|문의|연락|고객|저희|다량|다수\s*보유|매물\s*보유|원하시|원하는|찾으시|구합니다|세입자\s*모집|청소비|청소해|퇴실|요청|전화|카톡|https?|www|@|\d{4}|추가\s*질문|\d+\s*(?:순위|위)"
)
NEGATIVE = re.compile(
    r"않|아니|아님|없음에도|기대하기|보장.{0,3}없|나쁨|불가능|다소 떨어|좋지|취약|힘들|안\s*깔끔|못하|불가|금지|부족|나쁘|나쁜|별로|어렵|약한|안\s*(?:좋|되|돼|들|됨|하|깨끗|깔끔|조용)|없는\s*편|없습니다|없어요|제외|필요|예정|조건부|협의|불량|취약|적은|지저분|시끄러|시끄럽|어두"
)
SPLIT = re.compile(r"[\n\r.!?。;|▶✔★◆•]+")
LABELS = {
    "깔끔함": "깔끔함",
    "채광좋음": "채광",
    "조용함": "조용함",
    "넓은공간": "넓은 공간",
    "보안좋음": "보안",
    "탁트인전망": "전망",
    "가성비좋음": "가성비",
}


def terms(style):
    return (
        TERMS.get(style)
        or tuple(k for k in get_keywords_for_tag(style) if len(k) > 1)
        or (style,)
    )


@lru_cache(maxsize=256)
def matcher(style):
    return re.compile(
        POSITIVE.get(style)
        or "|".join(re.escape(term).replace(r"\ ", r"\s*") for term in terms(style)),
        re.I,
    )


def preferences(state):
    return list(
        dict.fromkeys(
            [*(state.get("soft_filters") or []), *(state.get("unmapped_styles") or [])]
        )
    )


def priority(text, previous=None):
    if re.search(
        r"최대한\s*가까|가장\s*가까|제일\s*가까|가까운\s*순|거리\s*(위주|우선|순)|가까운\s*게\s*(중요|우선)",
        text,
    ):
        return "distance"
    if re.search(
        r"가장\s*(저렴|싼)|최저가|저렴한\s*순|가격\s*(위주|우선)|월세\s*낮은\s*순", text
    ):
        return "price"
    if re.search(
        r"분위기|스타일|거리보다|가격보다|(?:함|한 게|한 것).{0,4}(우선|중요)", text
    ):
        return "style"
    return previous or "style"


def clauses(text):
    for raw in SPLIT.split(text or ""):
        line = " ".join(raw.split()).strip(" -:🔸")
        if not line or AD.search(line):
            continue
        yield line


def excerpt(line, match):
    # Keep the matched clause intact and skip unrelated loan/transport copy.
    start = max(line.rfind(",", 0, match.start()) + 1, match.start() - 14, 0)
    end = min(match.end() + 22, len(line))
    if start > 0 and not line[start - 1].isspace():
        boundary = line.find(" ", start, match.start())
        if boundary >= 0:
            start = boundary + 1
    if end < len(line):
        boundary = line.rfind(" ", match.end(), end)
        if boundary > match.end():
            end = boundary
    # Keep both sides of the matched phrase, ending at a clause boundary.
    prefix = line[start : match.start()]
    prefix = re.split(r"(?:위치한|좋고|완비 및|역세권|도보 \d+분|대출가능)\s+", prefix)[
        -1
    ]
    suffix = re.split(
        r",|\s+(?:그래서|때문에|이제|마트|편의점|잠귀|교통|보증금|대출)",
        line[match.end() : end],
    )[0]
    raw = prefix + match.group() + suffix
    plain = " ".join(re.sub(r"[^가-힣a-zA-Z0-9\s,·%]", " ", raw).split())
    return plain + ("…" if plain and plain[-1] in "서며게고" else "")


def design_scope(quote):
    """Specific room finishes and equipment only weakly support whole-home style."""
    if re.search(
        r"주방|화장실|욕실|바닥|자재|단열재|옵션|가전|가구|냉장고|붙박이|벽지|조명|도어|침대|타일",
        quote,
    ):
        return 0
    if re.search(
        r"인테리어|내부|실내|분위기|디자인|꾸며|리모델링|스타일|컨셉|내외관", quote
    ):
        return 2
    return 1


def check(style, lines, tags):
    pattern = matcher(style)
    indirect = None
    denied = False
    quotes = []
    design = style in ("럭셔리함", "세련됨")
    for line in lines:
        # Exclude misleading negatives even when a generated tag says otherwise.
        test = line
        if style == "조용함":
            test = re.sub(r"시끄럽지\s*않|소음.{0,6}없", "조용", line)
        if NEGATIVE.search(test) or re.search(
            r"(?:채광|햇빛|햇살|일조|주차|엘리베이터|옵션|세탁기|냉장고|에어컨|테라스).{0,4}없",
            test,
        ):
            if any(word in line for word in terms(style)) or pattern.search(line):
                denied = True
            continue
        match = pattern.search(line)
        if match:
            if style == "신축" and re.search(
                r"신축급|신축같|신축처럼|신축\s*수준", line
            ):
                continue
            if style == "깔끔함" and re.search(
                r"사용하실|사용해\s*주|살아주|살\s*분|쓰실|해주실|관리하실|해드", line
            ):
                continue
            if style == "깔끔함" and re.search(
                r"정리정돈|깔끔한 구조|깔끔한 생활|옵션이 깔끔|깔끔한 거래|깔끔한 대출",
                line,
            ):
                continue
            quote = excerpt(line, match)
            if design and quote and not design_scope(quote):
                indirect = quote
            elif quote:
                quotes.append(quote)
        elif style in INDIRECT and (hint := re.search(INDIRECT[style], line)):
            indirect = hint.group()
    if denied:
        return {"kind": "conflict"}
    if quotes:
        return {
            "kind": "direct",
            "quote": max(
                quotes,
                key=lambda q: (
                    design_scope(q)
                    if design
                    else bool(re.search("내부|실내|관리|상태|공간|투룸|원룸|방", q))
                ),
            ),
        }
    if indirect:
        return {"kind": "indirect", "quote": indirect}
    if style in tags:
        return {"kind": "tag"}
    return {"kind": "unconfirmed"}


def verify(state):
    rows = state.get("sql_results") or []
    styles = preferences(state)
    if not rows or not styles:
        return {}
    items = {str(item["id"]): item for item in state["graph_results"]}
    counts = Counter()
    for row in rows:
        key = str(row["land_num"])
        lines = list(clauses(row.get("description")))
        evidence = {
            style: check(style, lines, items[key].get("style_tags") or [])
            for style in styles
        }
        counts.update({e["quote"] for e in evidence.values() if e["kind"] == "direct"})
        items[key] = {**items[key], "evidence": evidence}

    def score(row):
        evidence = items[str(row["land_num"])]["evidence"].values()
        direct = [e["quote"] for e in evidence if e["kind"] == "direct"]
        return (
            -sum(e["kind"] == "conflict" for e in evidence),
            len(direct),
            sum(
                design_scope(e["quote"])
                for k, e in items[str(row["land_num"])]["evidence"].items()
                if k in ("럭셔리함", "세련됨") and e["kind"] == "direct"
            ),
            sum(counts[q] == 1 for q in direct),
            sum(e["kind"] == "indirect" for e in evidence),
            sum(e["kind"] == "tag" for e in evidence),
        )

    # A stable sort retains RRF order for ties and preserves numbered references.
    if not (
        state.get("reference_ids")
        or state.get("similar_id")
        or state.get("explicit_order")
    ):
        rows = sorted(rows, key=score, reverse=True)
    return {
        "sql_results": rows,
        "graph_results": [items[str(r["land_num"])] for r in rows],
    }


def explain(evidence):
    parts = []
    for style, record in evidence.items():
        label = LABELS.get(style, style)
        if record["kind"] == "direct":
            parts.append(f"{label} · 등록 설명 “{record['quote']}”")
        elif record["kind"] == "indirect":
            parts.append(f"{label} 미확인 · 관련 단서 “{record['quote']}”")
        elif record["kind"] == "conflict":
            parts.append(f"{label} · 설명에 상충하는 표현이 있어 확인 필요")
        elif record["kind"] == "tag":
            parts.append(f"{label} · 자동 분류 태그만 있고 원문 근거는 미확인")
        else:
            parts.append(f"{label} · 등록 설명에서 확인되지 않음")
    return " / ".join(parts)


def overview(state, ranks):
    styles = preferences(state)
    if not styles:
        return ""
    lines = []
    for style in styles:
        label = LABELS.get(style, style)
        matches = [
            f"{rank}번"
            for rank, item in zip(ranks, state["graph_results"])
            if item.get("evidence", {}).get(style, {}).get("kind") == "direct"
        ]
        if matches:
            lines.append(
                f"등록 설명에서 ‘{label}’ 관련 표현을 찾은 매물은 {', '.join(matches)}이에요."
            )
        else:
            lines.append(
                f"표시한 매물의 등록 설명에서는 ‘{label}’에 대한 직접적인 근거를 찾지 못했어요."
            )
    if len(styles) > 1:
        joint = [
            f"{rank}번"
            for rank, item in zip(ranks, state["graph_results"])
            if all(
                item.get("evidence", {}).get(style, {}).get("kind") == "direct"
                for style in styles
            )
        ]
        lines.insert(
            0,
            f"모든 선호 조건의 근거가 함께 있는 매물은 {', '.join(joint)}이에요."
            if joint
            else "모든 선호 조건을 함께 확인한 매물이 없어 일부 조건에 맞는 대안을 보여드려요.",
        )
    if (
        len(styles) == 1
        and not state.get("reference_ids")
        and not any(
            e["kind"] == "direct"
            for item in state["graph_results"][: len(ranks)]
            for e in item.get("evidence", {}).values()
        )
    ):
        lines.append("아래는 필수 조건을 만족하는 대안이에요.")
    if state.get("explicit_order"):
        lines.insert(
            0,
            "거리순으로 정렬했어요."
            if state.get("ranking_priority") == "distance"
            else "요청한 가격순으로 정렬했어요.",
        )
    if "깔끔함" in styles:
        lines.append("현재 청결 상태는 사진이나 방문으로 확인해 주세요.")
    return " ".join(lines)
