"""Compare retrieval alone, holding the target filters and data constant."""

import logging
import time
from collections import defaultdict

import django

from .benchmark import (
    ROOT,
    ids,
    keyword,
    load,
    preferences,
    query,
    record,
    report,
    save,
    summarize,
)
from .budget import EMBED, client


def freeze_vectors(questions):
    path = ROOT / "query-vectors.json"
    phrases = {}
    for q in questions:
        tags, words = preferences(q)
        phrases[q["id"]] = " ".join(tags + words) or q["question"]
    if path.exists():
        frozen = load(path.name)
        if frozen["inputs"] != phrases:
            raise ValueError("query vector cache differs from current benchmark")
        return frozen["vectors"]
    texts = list(dict.fromkeys(phrases.values()))
    result = client("queries").embeddings.create(
        model=EMBED, input=texts, dimensions=3072
    )
    vectors = {texts[item.index]: item.embedding for item in result.data}
    assert len(vectors) == len(texts) and all(
        len(v) == 3072 and any(v) for v in vectors.values()
    )
    save(path.name, {"inputs": phrases, "vectors": vectors})
    return vectors


def verify(es):
    from apps.search.es_client import ES_INDEX_NAME

    count = es.count(index=ES_INDEX_NAME)["count"]
    complete = es.count(
        index=ES_INDEX_NAME,
        query={
            "bool": {
                "filter": [
                    {"exists": {"field": "embedding"}},
                    {"term": {"embedding_model": EMBED}},
                    {"term": {"embedding_dims": 3072}},
                    {"exists": {"field": "embedding_hash"}},
                ]
            }
        },
    )["count"]
    print("ES coverage", complete, count, flush=True)
    if (
        load("snapshot.json") != {"index": ES_INDEX_NAME, "count": count}
        or complete != count
    ):
        raise RuntimeError("snapshot not fully indexed")


def run():
    django.setup()
    logging.disable(logging.INFO)
    from apps.chatbot.nodes import neo4j_search_node as geo
    from apps.chatbot.nodes import soft_filter_rerank_node as rank
    from apps.search.es_client import ES_INDEX_NAME, get_es_client

    es = get_es_client()
    verify(es)
    grades = load("qrels.json")
    expected = {x["id"]: x for x in load("keyword.json")}
    questions = [q for q in load("questions.json") if not q["reject"]]
    vectors = freeze_vectors(questions)
    results = defaultdict(list)
    tuning = defaultdict(list)
    spatial = defaultdict(list)
    for q in questions:
        tags, words = preferences(q)
        vector = vectors[" ".join(tags + words) or q["question"]]

        def retrieve(scope=None, q=q, vector=vector):
            return es.search(
                index=ES_INDEX_NAME,
                knn={
                    "field": "embedding",
                    "query_vector": vector,
                    "filter": query(q, scope),
                    "k": rank.WINDOW,
                    "num_candidates": rank.WINDOW * 3,
                },
                size=rank.WINDOW,
                _source=["land_num"],
            )["hits"]["hits"]

        start = time.perf_counter()
        hits = retrieve()
        results["vector"].append(record(q, ids(hits), grades, start))
        # Reuse pre-indexing lexical ranks exactly, including ties.
        raw = [{"_source": {"land_num": num}} for num in expected[q["id"]]["raw_ids"]]
        start = time.perf_counter()
        fused = rank.reciprocal_rank_fusion(raw, hits)
        row = record(q, [d["id"] for d in fused], grades, start)
        results["rrf"].append(row)
        for k in (10, 30, 60, 100):
            ranking = rank.reciprocal_rank_fusion(raw, hits, constant=k)
            tuning[k].append(record(q, [r["id"] for r in ranking], grades, start))
        if q["facility"]:
            start = time.perf_counter()
            filters = {"location": q["location"], "facilities": [q["facility"]]}
            geo.set_limits(filters, q["question"])
            ordered = geo.nearby(filters)
            scope = [item["id"] for item in ordered]
            candidates, _ = keyword(es, q, scope)
            graph_vectors = retrieve(scope) if scope else []
            distances = rank.geographic_hits(es, query(q, scope), ordered)
            for weight in (0, 0.5, 1, 1.25, 2):
                fused = rank.reciprocal_rank_fusion(
                    candidates,
                    graph_vectors,
                    distances if weight else [],
                    weights=(1, 1, weight),
                )
                trial = record(q, [d["id"] for d in fused], grades, start)
                trial["scope_size"] = len(scope)
                spatial[weight].append(trial)
                if weight == rank.GEO_WEIGHT:
                    row = trial
        results["neo_rrf"].append(row)
        if len(results["vector"]) % 25 == 0:
            print("retrieved", len(results["vector"]), flush=True)
    for name, records in results.items():
        report(name, records)
    # Choose on development only. The production constant is not modified.
    dev = {
        k: summarize([r for r in rows if r["split"] == "dev"])
        for k, rows in tuning.items()
    }
    best = max(dev, key=lambda k: (dev[k]["nDCG@3"], k == 60))
    save(
        "tuning.json",
        {
            "dev": dev,
            "spatial": {
                weight: {
                    split: summarize([r for r in rows if r["split"] == split])
                    for split in ("dev", "holdout")
                }
                for weight, rows in spatial.items()
            },
            "selected": best,
            "holdout": summarize([r for r in tuning[best] if r["split"] == "holdout"]),
        },
    )


if __name__ == "__main__":
    run()
