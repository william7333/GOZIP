"""Replay frozen question analysis through the production graph without user side effects."""

import contextlib
import json
import logging
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import django

from .analyze import initial
from .benchmark import ROOT, load, record, report, save
from .budget import account, client
from .compare import verify


def fields(q, parsed):
    expected = {}
    actual = {}
    if q["reject"]:
        return {}
    for key in ("location", "deal_type", "max_deposit", "max_rent"):
        expected[key] = q.get("deal" if key == "deal_type" else key)
        actual[key] = parsed.get(key) or None
    return {"exact": expected == actual, "expected": expected, "actual": actual}


def capture(q, result, response, elapsed):
    reply = response["answer"]
    sql = result.get("sql_results") or []
    props = result.get("graph_results") or []
    visible = not response.get("awaiting_input") and "/landDetail/" in reply
    contexts, checks = [], []
    if visible:
        for row, prop in zip(sql[:3], props[:3]):
            info = row["listing_info"] or {}
            if not isinstance(info, dict):
                info = {}
            rent, deposit = row.get("monthly_rent"), row.get("deposit")
            contexts.append(
                {
                    "address": row["address"],
                    "deal": row["deal_type"],
                    "deposit": deposit,
                    "rent": rent,
                    "price_unit": "만원",
                    "area": info.get("전용/공급면적"),
                    "rooms": info.get("방/욕실개수"),
                    # Source fields for facts now displayed on the recommendation cards.
                    "building_type": row.get("building_type"),
                    "floor": info.get("해당층/전체층"),
                    "direction": info.get("주실기준/방향"),
                    "maintenance": (row.get("trade_info") or {}).get("관리비"),
                    "amenities": [
                        info[k]
                        for k in ("생활시설", "냉방시설", "기타시설", "보안시설")
                        if info.get(k) not in (None, "", "-")
                    ],
                    "options": row.get("additional_options") or [],
                    "preference_evidence": prop.get("evidence", {}),
                    "rent_limit": (result.get("hard_filters") or {}).get("max_rent"),
                    "nearby": prop.get("nearby", {}),
                    "style_tags": prop.get("style_tags", []),
                    "station": (prop.get("poi_details") or [])[:1],
                    "detail": "/landDetail/" + str(row["land_id"]),
                }
            )
            # Compare against the numeric DB columns, not the same formatted string.
            part = reply.split("**" + str(len(checks) + 1) + "순위**")[-1].split("[📋")[
                0
            ]

            def price(field, part=part):
                m = re.search(
                    field + r"\s*([0-9, ]+억)?\s*([0-9,]+)?\s*(?:만|원|,|$)",
                    part,
                    re.MULTILINE,
                )
                if not m:
                    return None
                return int(
                    (m[1] or "0").replace("억", "").replace(",", "")
                ) * 10000 + int((m[2] or "0").replace(",", ""))

            checks.append(
                {
                    "address": row["address"] in part,
                    "link": contexts[-1]["detail"] + ")" in reply,
                    "rent": price("월세") == rent
                    if row["deal_type"] == "월세"
                    else None,
                    "deposit": price("보증금" if row["deal_type"] == "월세" else "전세")
                    == deposit,
                }
            )
    return {
        "id": q["id"],
        "ms": round(elapsed, 2),
        "answer": reply,
        "contexts": contexts,
        "checks": checks,
        "strategy": result.get("search_strategy"),
        "status": result.get("error_type")
        or (
            "clarify"
            if response.get("awaiting_input")
            else "recommend"
            if visible
            else "empty"
        ),
        "filters": fields(q, result.get("hard_filters") or {}),
        "ids": [str(x["land_num"]) for x in sql] if visible else [],
    }


def main():
    django.setup()
    logging.disable(logging.INFO)
    from apps.chatbot import embedding_service, llm, service
    from apps.chatbot.nodes import generate_node
    from apps.chatbot.nodes import query_analyzer_node as qa
    from apps.chatbot.nodes import soft_filter_rerank_node as rank
    from apps.search.es_client import get_es_client

    verify(get_es_client())
    questions = load("questions.json")
    grades = load("qrels.json")
    assert questions and len({q["id"] for q in questions}) == len(questions)
    missing = set()
    replay = os.environ.get("EVAL_REPLAY") == "yes"
    if replay:
        ledger = ROOT / "api-cost.jsonl"
        if (ROOT / "ragas.json").exists() or (
            ledger.exists() and ledger.stat().st_size
        ):
            raise ValueError("Use a separate output folder for replay")
        vectors = load("query-vectors.json")["vectors"]

        def cached(text):
            if text not in vectors:
                missing.add(text)
                raise ValueError("missing frozen vector")
            return vectors[text]

        rank.embed_text = cached
        generate_node.structured_response = lambda *args: Mock(questions=[])
    else:
        if (ROOT / "missing-vectors.json").exists():
            raise ValueError("Use a separate output folder for paid runs")
        api = client("chat")
        llm._client = embedding_service._client = lambda: api
    # Evaluation process only. No search history, cache updates, or user records.
    service.UserSearchLog = Mock()
    service.save_collected_conditions = service.clear_collected_conditions = Mock()
    service.save_search_context = service.save_conversation_turn = Mock()
    graph = service.get_graph()
    original = qa.analyze_query
    # LangGraph invokes analyzer in worker threads; carry the frozen analysis in the case ID.
    parsed = {q["id"]: load("analysis/" + q["id"] + ".json") for q in questions}
    from contextvars import ContextVar

    current = ContextVar("current")

    def analyze(state):
        current.set(state["session_id"])
        state["session_id"] = ""
        return original(state)

    qa.analyze_query = analyze
    qa._analyze_with_openai = lambda *a, **kw: json.loads(
        json.dumps(parsed[current.get()]["parsed"])
    )
    (ROOT / "chat").mkdir(exist_ok=True)

    def run(q):
        path = "chat/" + q["id"] + ".json"
        if not replay and (ROOT / path).exists():
            return load(path)
        state = initial(q)
        state["session_id"] = q["id"]
        start = time.monotonic()
        r = graph.invoke(state)
        out = service._build_response(state, r, start)
        elapsed = 1000 * (time.monotonic() - start) + parsed[q["id"]]["ms"]
        row = capture(q, r, out, elapsed)
        save(path, row)
        return row

    with (
        open(os.devnull, "w") as sink,
        contextlib.redirect_stdout(sink),
        ThreadPoolExecutor(max_workers=5) as pool,
    ):
        rows = []
        for n, row in enumerate(pool.map(run, questions), 1):
            rows.append(row)
            if n % 20 == 0:
                print("chat", n, round(account(), 5), file=sys.stderr, flush=True)
    if replay:
        save("missing-vectors.json", sorted(missing))
    save("chat.json", rows)
    scored = []
    for q, r in zip(questions, rows):
        if not q["reject"]:
            scored.append(
                dict(record(q, r["ids"], grades, time.perf_counter()), ms=r["ms"])
            )
    report("end-to-end", scored)


if __name__ == "__main__":
    main()
