"""Paired diagnostics. Preserve denominators, including cases with no positive label."""

import random
from collections import defaultdict
from statistics import mean

from .benchmark import summarize


def interval(values):
    """Resample locations together so near-identical questions aren't independent."""
    groups = defaultdict(list)
    for location, value in values:
        groups[location].append(value)
    blocks = [(sum(xs), len(xs)) for xs in groups.values()]
    if not blocks:
        return None
    rng = random.Random(42)
    samples = []
    for _ in range(2000):
        draw = rng.choices(blocks, k=len(blocks))
        samples.append(sum(x for x, _ in draw) / sum(n for _, n in draw))
    samples.sort()
    return dict(
        n=sum(n for _, n in blocks),
        clusters=len(blocks),
        mean=sum(x for x, _ in blocks) / sum(n for _, n in blocks),
        lower=samples[49],
        upper=samples[1949],
    )


def diagnostics(questions, rows, chats, scores, control):
    qs = {q["id"]: q for q in questions}
    answers = {c["id"]: c for c in chats}

    def location(row):
        return qs[row["id"]]["location"]

    expanded = [r for r in rows if qs[r["id"]].get("targets")]
    missing = [r["id"] for r in rows if not r["relevant"]]
    stats = {
        "legacy": summarize([r for r in rows if not qs[r["id"]].get("targets")]),
        "extra": summarize(expanded) if expanded else None,
        "no_positive": missing,
        "alternatives": [key for key in missing if "대안" in answers[key]["answer"]],
        "intervals": {
            k: interval((location(r), r[k]) for r in rows if r["relevant"])
            for k in ("P@3", "R@10", "MRR@50", "nDCG@3")
        },
        "rank_ceiling_R10": mean(
            min(10 / r["relevant"], 1) for r in rows if r["relevant"]
        ),
        "repeated_address": sum(
            len({c["address"] for c in chat["contexts"]}) < len(chat["contexts"])
            for chat in chats
        ),
        "unique_top_ids": len({num for r in rows for num in r["ids"][:3]}),
        "preferences": {},
        "paired_ragas": {},
    }
    for key in sorted({qs[r["id"]]["targets"][0] for r in expanded}):
        subset = [r for r in expanded if qs[r["id"]]["targets"] == [key]]
        if subset:
            stats["preferences"][key] = summarize(subset)
    old = defaultdict(dict)
    for s in control:
        if "value" in s:
            old[s["metric"]][s["id"]] = s["value"]
    for name, baseline in old.items():
        keys = [k for k in baseline if scores.get(k, {}).get(name) is not None]
        if keys:
            stats["paired_ragas"][name] = dict(
                before=mean(baseline[k] for k in keys),
                after=mean(scores[k][name] for k in keys),
                delta=interval(
                    (qs[k]["location"], scores[k][name] - baseline[k]) for k in keys
                ),
            )
    return stats
