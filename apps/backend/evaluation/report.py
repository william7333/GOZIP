"""Rebuild aggregate metrics and the offline results explorer from saved runs."""

import json
import math
import os
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from .benchmark import ROOT, load, save
from .reliability import diagnostics

METHODS = ["keyword", "vector", "rrf", "neo_rrf", "end-to-end"]
GROUPS = {
    "all": "전체",
    "dev": "개발",
    "holdout": "검증",
    "budget": "지역·예산",
    "subway": "역세권",
    "park": "공원",
    "style": "스타일",
    "mixed": "복합",
    "followup": "후속",
    "change": "변경",
    "paraphrase": "새 선호 표현",
    "dual": "두 가지 선호",
    "reject": "범위 외",
}


def extraction(questions, chats):
    scored = []
    for q, row in zip(questions, chats, strict=True):
        assert q["id"] == row["id"]
        if q["reject"]:
            continue
        f = row["filters"]
        pairs = [
            {(k, v) for k, v in f[key].items() if v is not None}
            for key in ("expected", "actual")
        ]
        expected, actual = pairs
        scored.append((q["group"], expected, actual))

    def score(rows):
        tp = sum(len(a & b) for _, a, b in rows)
        pred = sum(len(b) for _, a, b in rows)
        gold = sum(len(a) for _, a, b in rows)
        return {
            "n": len(rows),
            "exact": mean(a == b for _, a, b in rows),
            "precision": tp / max(1, pred),
            "recall": tp / gold,
            "f1": 2 * tp / (gold + pred),
        }

    return {
        group: score([r for r in scored if group in ("all", r[0])])
        for group in GROUPS
        if group not in ("reject", "dev", "holdout")
    }


def paired(questions, baseline, other):
    # Resample locations rather than treating near-duplicate queries as independent.
    delta = defaultdict(list)
    for q, a, b in zip(
        [q for q in questions if not q["reject"]], baseline, other, strict=True
    ):
        assert q["id"] == a["id"] == b["id"]
        if a["split"] == "holdout" and a["relevant"]:
            delta[q["location"]].append(b["nDCG@3"] - a["nDCG@3"])
    rng = random.Random(42)
    blocks = list(delta.values())
    values = [x for group in blocks for x in group]
    samples = sorted(
        mean(x for b in rng.choices(blocks, k=len(blocks)) for x in b)
        for _ in range(2000)
    )
    return {
        "delta": mean(values),
        "interval": [samples[49], samples[1949]],
        "wins": sum(x > 0 for x in values),
        "losses": sum(x < 0 for x in values),
        "n": len(values),
    }


def main():
    qs, chats = load("questions.json"), load("chat.json")
    groups = {
        k: v
        for k, v in GROUPS.items()
        if k in ("all", "dev", "holdout") or any(q["group"] == k for q in qs)
    }
    reports = {m: load(m + "-summary.json") for m in METHODS}
    records = {m: load(m + ".json") for m in METHODS}
    ledger = {}
    for line in (ROOT / "api-cost.jsonl").read_text().splitlines():
        event = json.loads(line)
        ledger[event["id"]] = event
    costs = Counter()
    for event in ledger.values():
        costs[event["stage"]] += event["cost"] / 1e6
    checks = [c for r in chats for c in r["checks"]]
    summary = {
        "retrieval": reports,
        "replay": (ROOT / "missing-vectors.json").exists(),
        "ragas": load("ragas-summary.json")
        if (ROOT / "ragas-summary.json").exists()
        else {},
        "tuning": load("tuning.json"),
        "paired": {
            m: paired(qs, records["keyword"], records[m])
            for m in ["vector", "rrf", "neo_rrf"]
        },
        "filters": extraction(qs, chats),
        "status": {
            g: dict(
                Counter(
                    r["status"] for q, r in zip(qs, chats) if g in ("all", q["group"])
                )
            )
            for g in ["all", *list(GROUPS)[3:]]
        },
        "reject_correct": sum(
            q["reject"] == r["status"] for q, r in zip(qs, chats) if q["reject"]
        ),
        "costs_usd": dict(costs),
        "reserved": sum(x["reserved"] for x in ledger.values()),
        "checks": {
            k: dict(Counter(str(c[k]) for c in checks if c[k] is not None))
            for k in ["link", "address", "rent", "deposit"]
        },
        "p95_ms": sorted(r["ms"] for r in chats)[math.ceil(0.95 * len(chats)) - 1],
        "mean_ms": mean(r["ms"] for r in chats),
    }
    if path := os.getenv("EVAL_MULTITURN_DIR"):
        folder = Path(path)
        summary["multiturn"] = json.loads((folder / "summary.json").read_text())
        for name in ("before", "intermediate"):
            if previous := os.getenv(f"EVAL_MULTITURN_{name.upper()}"):
                prior = Path(previous)
                if (prior / "scenarios.json").read_bytes() != (
                    folder / "scenarios.json"
                ).read_bytes():
                    raise ValueError("Different dialogue scripts")
                summary["multiturn_" + name] = json.loads(
                    (prior / "summary.json").read_text()
                )
    if (ROOT / "audit-calibrated-summary.json").exists():
        summary["audit"] = load("audit-calibrated-summary.json")
    for k in ["checks", "status", "costs_usd", "p95_ms", "paired"]:
        print(k, summary[k])
    scores = defaultdict(dict)
    if (ROOT / "ragas.json").exists():
        for score in load("ragas.json"):
            scores[score["id"]][score["metric"]] = score.get("value")
    control = (
        load("control-ragas.json") if (ROOT / "control-ragas.json").exists() else []
    )
    summary["diagnostics"] = diagnostics(
        qs, records["end-to-end"], chats, scores, control
    )
    save("summary.json", summary)
    by_id = {
        method: {row["id"]: row for row in rows} for method, rows in records.items()
    }
    for q, r in zip(qs, chats, strict=True):
        assert q["id"] == r["id"]
        q.update(
            status=r["status"],
            ms=r["ms"],
            top={},
            answer=r["answer"],
            ragas=scores[q["id"]],
        )
        if "audit" in summary and q["style"]:
            q["evidence"] = load(f"audit-calibrated/{q['id']}.json")["verdicts"]
        if not q["reject"]:
            for m in METHODS:
                rec = by_id[m][q["id"]]
                q["top"][m] = {"ids": rec["ids"][:3], "score": rec.get("nDCG@3")}
    html = Path(__file__).with_name("report.html").read_text()
    payload = json.dumps([summary, qs, groups], ensure_ascii=False).replace(
        "<", r"\u003c"
    )
    (ROOT / "report.html").write_text(html.replace("/*PAYLOAD*/", payload))


if __name__ == "__main__":
    main()
