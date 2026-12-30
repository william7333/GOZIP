"""Reference facts from source columns and query labels, never the generated answer."""

import re

from .cases import PATTERNS, STYLES


def descriptions(rows):
    from django.db import connection

    ids = {num for row in rows for num in row["ids"][:3]}
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT land_num, description FROM land WHERE land_num = ANY(%s::text[])",
            [list(ids)],
        )
        result = {str(num): text or "" for num, text in cursor}
    if ids - result.keys():
        raise ValueError("Missing source listing")
    return result


def excerpts(q, description):
    if not q["style"]:
        return []
    patterns = [PATTERNS[k] for k in q.get("targets", [])] or [dict(STYLES)[q["style"]]]
    # Only send short, relevant source clauses. Exclude contact and sales boilerplate.
    found = []
    for raw in re.split(r"[.!?\n|★◆▶•]+", description):
        text = " ".join(raw.split())
        if (
            not text
            or len(text) > 120
            or re.search(
                r"연락|상담|문의|전화|카톡|https?|@|\d[\s-]*\d[\s-]*\d|중개|구해드|원하시는|고객",
                text,
            )
        ):
            continue
        if any(re.search(p, text.replace(" ", ""), re.I) for p in patterns):
            found.append(text)
    return list(dict.fromkeys(found))[:4]


def inputs(q, row, sources):
    refs, contexts = [], []
    for i, (num, r) in enumerate(zip(row["ids"][:3], row["contexts"], strict=True), 1):
        snippets = excerpts(q, sources[num])
        price = (
            f"보증금 {r['deposit']}만원, 월세 {r['rent']}만원"
            if r["deal"] == "월세"
            else f"전세 {r['deposit']}만원"
        )
        area = re.match(r"\s*([\d.]+)\s*(?:m2|m²|㎡)", r["area"] or "")
        fee = re.match(
            r"^(?:관리비 합계\s*)?(?:정액 관리비|기타 부과)?\s*(\d+(?:\.\d+)?)만\s*원",
            str(r["maintenance"]).strip(),
        )
        facts = [f"{i}순위 {r['address']} {r['building_type']}", price]
        if area:
            facts.append(f"전용면적 {area[1]}㎡")
        if fee:
            facts.append(f"관리비 {fee[1]}만원")
        if q["facility"]:
            for kind, near in r["nearby"].items():
                facts.append(f"{kind} {near['name']} 직선 {near['dist']}m")
        if snippets:
            facts.append("등록 설명 " + snippets[0])
        facts.append(r["detail"])
        refs.append(", ".join(facts))
        # Do not pass the app's own preference verdicts, inferred tags or filter predictions.
        context = {
            k: v
            for k, v in r.items()
            if k not in ("preference_evidence", "style_tags", "rent_limit")
        }
        context["등록 설명 발췌"] = snippets
        contexts.append(context)
    import json

    return dict(
        user_input=" ".join(filter(None, [q["previous"], q["question"]])),
        response=row["answer"].split("💡 추가질문")[0].strip(),
        retrieved_contexts=[json.dumps(c, ensure_ascii=False) for c in contexts],
        reference="\n".join(refs),
    )
