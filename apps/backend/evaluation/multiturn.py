"""Fixed user scripts. The default command only validates annotations offline."""

import argparse
import json
import os
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from .scenarios import extra_dialogues

SCENARIOS = Path(__file__).with_name("dialogues.json")
NUMERIC = {"max_rent", "max_deposit", "station_m", "park_m"}
SLOTS = NUMERIC | {"location", "deal_type", "building_type", "style"}
LINK = re.compile(r"\]\(/landDetail/(\d+)\)")


def load_dialogues():
    cases = json.loads(SCENARIOS.read_text(encoding="utf-8"))
    cases.extend(extra_dialogues())
    assert len({tuple(t[0] for t in c["turns"]) for c in cases}) == len(cases)
    seen = set()
    for case in cases:
        key = case["id"]
        turns = case["turns"]
        if key in seen or not re.fullmatch(r"M\d{3}", key) or not case["group"]:
            raise ValueError(f"Invalid or duplicate scenario: {key}")
        seen.add(key)
        if not 2 <= len(turns) <= 5:
            raise ValueError(f"{key}: expected 2–5 turns")
        for text, goal in turns:
            if not text.strip() or not isinstance(goal, dict) or goal.keys() - SLOTS:
                raise ValueError(f"{key}: invalid utterance or slot")
            for name, value in goal.items():
                if name in NUMERIC:
                    valid = type(value) is int and value > 0
                elif name == "style":
                    valid = (
                        isinstance(value, list)
                        and bool(value)
                        and all(isinstance(v, str) and v.strip() for v in value)
                        and len(set(value)) == len(value)
                    )
                else:
                    valid = isinstance(value, str) and bool(value.strip())
                if not valid:
                    raise ValueError(f"{key}: invalid {name}")
            if goal.get("deal_type", "월세") not in {"전세", "월세"} or (
                goal.get("deal_type") == "전세" and "max_rent" in goal
            ):
                raise ValueError(f"{key}: invalid deal")
            if goal.get("building_type", "원투룸") not in {
                "원투룸",
                "빌라주택",
                "오피스텔",
                "아파트",
            }:
                raise ValueError(f"{key}: invalid category")
            if goal.get("location", "").endswith("역") != ("station_m" in goal):
                raise ValueError(f"{key}: specify station and radius together")
        if not {"location", "deal_type"} <= turns[-1][1].keys():
            raise ValueError(f"{key}: incomplete final goal")
    if not cases:
        raise ValueError("No scenarios")
    return cases


def observed(result):
    """Inspect the state used for search or saved for a clarification."""
    if not result.get("conversation_complete"):
        state = result.get("collected_conditions") or {}
        filters = {**state, **(state.get("price_info") or {})}
        styles = state.get("style") or []
    else:
        filters = result.get("hard_filters") or {}
        styles = (result.get("soft_filters") or []) + (
            result.get("unmapped_styles") or []
        )
    actual = {
        key: filters[key]
        for key in SLOTS - {"style"}
        if filters.get(key) not in (None, "")
    }
    if styles:
        actual["style"] = sorted(set(styles if isinstance(styles, list) else [styles]))
    limits = filters.get("limits") or {}
    for kind, slot in (("subway", "station_m"), ("park", "park_m")):
        distance = limits.get(kind, {}).get("dist")
        if distance is not None:
            actual[slot] = distance
    # Flag invented constraints, including a facility without an explicit radius.
    for key in (
        "direction",
        "excluded_floors",
        "excluded_locations",
        "options",
        "min_deposit",
        "max_size",
        "district",
    ):
        if filters.get(key):
            actual[key] = filters[key]
    extra = set(filters.get("facilities") or []) - {
        kind
        for kind, slot in (("subway", "station_m"), ("park", "park_m"))
        if slot in actual
    }
    if extra:
        actual["facilities"] = sorted(extra)
    for kind, bound in limits.items():
        if "time" in bound:
            actual[kind + "_minutes"] = bound["time"]
    return actual


def eligible_ids(goal):
    """Use independent DB evidence, never the chatbot's own list of candidates."""
    from django.db import connection

    clauses = ["deal_type = %s"]
    values = [goal["deal_type"]]
    if "station_m" not in goal:
        clauses.append("%s = ANY(string_to_array(address, ' '))")
        values.append(goal["location"])
    for key, clause in (
        ("building_type", "building_type = %s"),
        ("max_rent", "monthly_rent > 0 AND monthly_rent <= %s"),
        ("max_deposit", "deposit BETWEEN 0 AND %s"),
    ):
        if key in goal:
            clauses.append(clause)
            values.append(goal[key])
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT land_num, land_id FROM land WHERE " + " AND ".join(clauses), values
        )
        ids = {str(num): str(pk) for num, pk in cursor}
    if "station_m" in goal or "park_m" in goal:
        from apps.listings.neo4j_client import Neo4jClient

        with Neo4jClient.get_driver().session() as session:
            if "station_m" in goal:
                name = goal["location"].removesuffix("역")
                stations = session.run(
                    """
                    MATCH (p:Property)-[r:NEAR_SUBWAY]->(s:SubwayStation)
                    WHERE trim(split(s.name,'(')[0]) IN $names AND r.distance <= $radius
                    RETURN DISTINCT p.id
                """,
                    names=[name, name + "역"],
                    radius=goal["station_m"],
                )
                ids = {
                    str(num): ids[str(num)] for (num,) in stations if str(num) in ids
                }
            if "park_m" in goal:
                parks = session.run(
                    """
                    MATCH (p:Property)-[r:NEAR_PARK]->(:Park)
                    WHERE r.distance <= $radius RETURN DISTINCT p.id
                """,
                    radius=goal["park_m"],
                )
                ids = {str(num): ids[str(num)] for (num,) in parks if str(num) in ids}
    return set(ids.values())


def play(case, allowed, service, redis):
    session = "eval-" + uuid4().hex
    turns = []
    try:
        for text, expected in case["turns"]:
            start = time.monotonic()
            state = service._load_state(text, session)
            result = service.get_graph().invoke(state)
            actual = observed(result)
            response = service._build_response(state, result, start)
            expected = dict(expected)
            if "style" in expected:
                expected["style"] = sorted(expected["style"])
            links = LINK.findall(response["answer"].split("💡 추가질문")[0])
            turns.append(
                {
                    "user": text,
                    "expected": expected,
                    "actual": actual,
                    "exact": actual == expected,
                    "different_slots": sorted(
                        key
                        for key in expected.keys() | actual.keys()
                        if expected.get(key) != actual.get(key)
                    ),
                    "awaiting_input": response["awaiting_input"],
                    "error": result.get("error_type"),
                    "land_ids": links,
                    "answer": response["answer"],
                }
            )
        final = turns[-1]
        ids = final["land_ids"]
        success = (
            not final["error"]
            and not final["awaiting_input"]
            and final["exact"]
            and 1 <= len(ids) <= 3
            and len(set(ids)) == len(ids)
            and set(ids) <= allowed
        )
        return {
            "id": case["id"],
            "group": case["group"],
            "family": case.get("family", case["id"]),
            "turns": turns,
            "eligible_count": len(allowed),
            "success": success,
        }
    finally:
        redis.delete(
            *(
                f"{key}:{session}"
                for key in ("conversation", "search", "conditions", "session_loc")
            )
        )


def summarize(rows):
    turns = [turn for row in rows for turn in row["turns"]]
    success = sum(row["success"] for row in rows)
    exact = sum(t["exact"] for t in turns)
    return {
        "dialogues": len(rows),
        "successes": success,
        "TSR": success / len(rows),
        "turns": len(turns),
        "exact_turns": exact,
        "JGA": exact / len(turns),
        "mean_script_turns": len(turns) / len(rows),
        "slot_errors": dict(
            Counter(k for turn in turns for k in turn["different_slots"])
        ),
    }


def run(cases):
    if os.getenv("EVAL_PAID") != "yes" or not os.getenv("EVAL_DIR"):
        raise SystemExit("Explicit EVAL_PAID=yes and a fresh EVAL_DIR are required")
    root = Path(os.environ["EVAL_DIR"])
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit("Use an empty EVAL_DIR")
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Missing OPENAI_API_KEY")
    import django

    django.setup()
    from apps.chatbot import embedding_service, llm, service
    from apps.chatbot.redis_cache import get_redis_client

    from .benchmark import save
    from .budget import account, client

    redis = get_redis_client()
    redis.ping()
    goals = {c["id"]: eligible_ids(c["turns"][-1][1]) for c in cases}
    empty = [key for key, ids in goals.items() if not ids]
    if empty:
        raise ValueError(
            f"No eligible listings for {empty}. Review scenarios before running."
        )
    rows = []
    save("scenarios.json", cases)
    with (
        client("multiturn") as api,
        patch.object(llm, "_client", return_value=api),
        patch.object(embedding_service, "_client", return_value=api),
        patch.object(service, "UserSearchLog"),
    ):

        def evaluate(case):
            from django.db import connections

            try:
                row = play(case, goals[case["id"]], service, redis)
                save(case["id"] + ".json", row)
                return row
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=6) as pool:
            for row in pool.map(evaluate, cases):
                rows.append(row)

    summary = {
        "all": summarize(rows),
        "original": summarize(rows[:20]),
        "expanded": summarize(rows[20:]),
        "families": {
            f: summarize([r for r in rows if r["family"] == f])
            for f in sorted({r["family"] for r in rows[20:]})
        },
        "cost_usd": account(),
        "groups": {
            g: summarize([r for r in rows if r["group"] == g])
            for g in sorted({r["group"] for r in rows})
        },
    }
    save("summary.json", summary)
    print(summary["all"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["validate", "run"], nargs="?", default="validate"
    )
    args = parser.parse_args()
    dialogues = load_dialogues()
    if args.action == "run":
        run(dialogues)
    else:
        print(
            len(dialogues),
            "scenarios,",
            sum(len(c["turns"]) for c in dialogues),
            "scripted turns",
        )
        print(dict(Counter(c["group"] for c in dialogues)))
