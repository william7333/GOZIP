"""Run with python -m evaluation.benchmark baseline inside the backend image."""

import json
import logging
import math
import os
import re
import statistics
import sys
import time
from pathlib import Path

from .cases import PATTERNS, STYLES, cases

ROOT = Path(os.environ.get("EVAL_DIR", "/results"))
ROOT.mkdir(exist_ok=True, parents=True)


def save(name, data):
    path = ROOT / name
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False))
    tmp.replace(path)


def load(name):
    return json.loads((ROOT / name).read_text())


def metrics(ids, grades):
    """Unjudged IDs in this exhaustive rule set are outside the required constraints."""
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate listing IDs")
    binary = [grades.get(i, 0) >= 2 for i in ids]
    relevant = sum(v >= 2 for v in grades.values())
    result = {
        "empty": int(not ids),
        "eligible": len(grades),
        "relevant": relevant,
        "returned": len(ids[:3]),
        "hard_ok": sum(i in grades for i in ids[:3]),
    }
    if not relevant:
        return result
    result["MRR@50"] = next((1 / i for i, ok in enumerate(binary[:50], 1) if ok), 0)

    def dcg(values):
        return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(values))

    ideal = sorted(grades.values(), reverse=True)
    for k in (3, 10):
        count = sum(binary[:k])
        result[f"P@{k}"] = count / k
        result[f"R@{k}"] = count / relevant
        result[f"nDCG@{k}"] = dcg([grades.get(i, 0) for i in ids[:k]]) / dcg(ideal[:k])
    return result


def gold():
    from django.db import connection

    from apps.listings.neo4j_client import Neo4jClient

    with connection.cursor() as cur:
        cur.execute("""SELECT land_num,address,deal_type,monthly_rent,deposit,
            concat_ws(' ',description,listing_info->>'주실기준/방향',listing_info->>'생활시설',
            listing_info->>'보안시설',array_to_string(additional_options,' '))
            FROM land ORDER BY land_num""")
        rows = cur.fetchall()
    station = {}
    park = {}
    with Neo4jClient.get_driver().session() as session:
        for r in session.run("""MATCH (p:Property)-[r:NEAR_SUBWAY]->(s:SubwayStation)
            WHERE r.distance <= 800 RETURN p.id,s.name,r.distance"""):
            name = r[1].split("(")[0].removesuffix("역") + "역"
            dist = station.setdefault(name, {})
            dist[str(r[0])] = min(r[2], dist.get(str(r[0]), 801))
        for r in session.run("""MATCH (p:Property)-[r:NEAR_PARK]->(:Park)
            WHERE r.distance <= 500 RETURN p.id,min(r.distance)"""):
            park[str(r[0])] = r[1]
    evidence = {style: re.compile(pattern, re.IGNORECASE) for style, pattern in STYLES}
    rules = {k: re.compile(pattern, re.I) for k, pattern in PATTERNS.items()}
    negative = re.compile(
        r"불가|금지|아니|않|안됨|없음|예정|원하시는|찾으시는|문의|상담|중개|부족|취약"
    )
    result = {}
    for q in cases():
        if q["reject"]:
            continue
        grades = {}
        for num, address, deal, rent, deposit, detail in rows:
            if deal != q["deal"] or (q["max_rent"] and not 0 < rent <= q["max_rent"]):
                continue
            if q["max_deposit"] and deposit > q["max_deposit"]:
                continue
            if q["facility"]:
                distance = station.get(q["location"], {}).get(num)
                if distance is None or (q["facility"] == "park" and num not in park):
                    continue
                close = park[num] <= 250 if q["facility"] == "park" else distance <= 400
                grade = 3 if close else 2
            elif q["location"] not in (address or "").split():
                continue
            elif q.get("targets"):
                clauses = [
                    x
                    for x in re.split(r"[.,!?\n|★]+", detail.replace(" ", ""))
                    if not negative.search(x)
                ]
                matches = sum(
                    any(rules[k].search(x) for x in clauses) for k in q["targets"]
                )
                grade = 3 if matches == len(q["targets"]) else 1 if matches else 0
            elif q["style"]:
                hits = set(evidence[q["style"]].findall(detail.replace(" ", "")))
                grade = min(3, 1 + len(hits))
            else:
                grade = 2
            grades[num] = grade
        result[q["id"]] = grades
    save("questions.json", cases())
    save("qrels.json", result)
    return result


def query(q, scope=None):
    filters = [{"term": {"deal_type": q["deal"]}}]
    if not q["facility"]:
        filters.append(
            {"match": {"address": {"query": q["location"], "operator": "and"}}}
        )
    if scope is not None:
        filters.append({"terms": {"land_num": scope}})
    for field, key in [("monthly_rent", "max_rent"), ("deposit", "max_deposit")]:
        if q[key]:
            filters.append({"range": {field: {"lte": q[key]}}})
    return {"bool": {"filter": filters, "must": [{"match_all": {}}]}}


def preferences(q):
    from apps.chatbot.nodes.style_mapping import map_style_keywords

    if q["style"]:
        return map_style_keywords([q["style"]])
    if q["facility"]:
        return [], [q["location"]] + (["공원"] if q["facility"] == "park" else [])
    return [], []


def keyword(es, q, scope=None):
    from apps.chatbot.nodes import soft_filter_rerank_node as rank

    tags, phrases = preferences(q)
    hard = query(q, scope)
    hits = rank.keyword_candidates(es, hard, tags, phrases)
    return hits, (hits or rank.keyword_candidates(es, hard, [], []))


def summarize(records):
    scored = [r for r in records if r["relevant"]]
    n = sum(r["returned"] for r in records)
    result = {
        "count": len(records),
        "scored": len(scored),
        "empty_rate": statistics.mean(r["empty"] for r in records),
        "hard@3": sum(r["hard_ok"] for r in records) / n if n else None,
    }
    if scored:
        for k in ("P@3", "R@3", "P@10", "R@10", "MRR@50", "nDCG@3", "nDCG@10"):
            result[k] = round(statistics.mean(r[k] for r in scored), 5)
    return result


def report(name, rows):
    save(name + ".json", rows)
    result = {}
    for group in ["all", "dev", "holdout"] + sorted({r["group"] for r in rows}):
        subset = [r for r in rows if group in ("all", r["split"], r["group"])]
        result[group] = summarize(subset)
    save(name + "-summary.json", result)
    print(name, result["all"], flush=True)


def record(q, ids, grades, start):
    elapsed = time.perf_counter() - start
    return dict(
        id=q["id"],
        group=q["group"],
        split=q["split"],
        ids=ids,
        ms=round(elapsed * 1000, 2),
        **metrics(ids, grades[q["id"]]),
    )


def ids(hits):
    return [h["_source"]["land_num"] for h in hits]


def baseline(es):
    from apps.search.es_client import ES_INDEX_NAME

    if (ROOT / "snapshot.json").exists():
        raise FileExistsError("Use a new EVAL_DIR to avoid mixing snapshots")
    grades = gold()
    rows = []
    for q in cases():
        if not q["reject"]:
            start = time.perf_counter()
            raw, hits = keyword(es, q)
            rows.append(dict(record(q, ids(hits), grades, start), raw_ids=ids(raw)))
    report("keyword", rows)
    save(
        "snapshot.json",
        {"index": ES_INDEX_NAME, "count": es.count(index=ES_INDEX_NAME)["count"]},
    )


if __name__ == "__main__":
    import django

    django.setup()
    logging.disable(logging.INFO)
    from apps.search.es_client import get_es_client

    if sys.argv[1] == "baseline":
        baseline(get_es_client())
