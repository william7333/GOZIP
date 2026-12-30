"""Freeze one Luna extraction per case for replay after indexing."""

import logging
import time
from concurrent.futures import ThreadPoolExecutor

import django

from .benchmark import ROOT, load, save
from .budget import account, client


def history(q):
    return (
        [{"question": q["previous"], "answer": "어떤 스타일을 원하세요?"}]
        if q["previous"]
        else []
    )


def initial(q):
    filters = {}
    if q["previous"]:
        filters = {
            "location": q["location"],
            "deal_type": "월세",
            "price_info": {"max_rent": 110 if q["group"] == "followup" else 130},
        }
    return {
        "question": q["question"],
        "session_id": "",
        "collected_conditions": filters,
    }


def main():
    django.setup()
    logging.disable(logging.INFO)
    from apps.chatbot import llm
    from apps.chatbot.nodes.query_analyzer_node import _analyze_with_openai

    api = client("analysis")
    llm._client = lambda: api
    questions = load("questions.json")
    assert questions and len({q["id"] for q in questions}) == len(questions)
    (ROOT / "analysis").mkdir(exist_ok=True)

    def run(q):
        path = f"analysis/{q['id']}.json"
        if (ROOT / path).exists():
            return
        start = time.perf_counter()
        try:
            parsed = _analyze_with_openai(q["question"], history(q))
            save(
                path,
                {
                    "parsed": parsed,
                    "ms": round(1000 * (time.perf_counter() - start), 2),
                },
            )
        except Exception as exc:
            print(q["id"], type(exc).__name__, getattr(exc, "code", None), flush=True)
            raise

    with ThreadPoolExecutor(max_workers=5) as pool:
        for n, _ in enumerate(pool.map(run, questions), 1):
            if n % 20 == 0:
                print("analysis", n, round(account(), 5), flush=True)


if __name__ == "__main__":
    main()
