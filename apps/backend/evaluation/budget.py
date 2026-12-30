"""Shared spend guard for evaluation only. No text or credentials in the ledger."""

import fcntl
import json
import os
import uuid

import httpx
from openai import OpenAI

from .benchmark import ROOT

LIMIT = 10_000_000  # micro-USD
LEDGER = ROOT / "api-cost.jsonl"
MODEL = "gpt-6-luna"
EMBED = "text-embedding-3-large"


def account(event=None):
    with LEDGER.open("a+") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        file.seek(0)
        latest = {}
        for line in file:
            entry = json.loads(line)
            latest[entry["id"]] = entry
        spent = sum(row["cost"] for row in latest.values())
        if event:
            if event["id"] not in latest and spent + event["cost"] > LIMIT:
                raise RuntimeError("evaluation spending limit reached")
            file.write(json.dumps(event) + "\n")
            file.flush()
        return spent / 1e6


class Guard(httpx.HTTPTransport):
    def handle_request(self, request):
        body = json.loads(request.content)
        model = body.get("model")
        if request.url.host != "api.openai.com":
            raise ValueError("unexpected API host")
        if model == MODEL and request.url.path == "/v1/responses":
            rate, output = 0.10, body["max_output_tokens"]
        elif model == EMBED and request.url.path == "/v1/embeddings":
            rate, output = 0.13, 0
        else:
            raise ValueError("unpriced model or endpoint")
        # Reserve a conservative UTF-8 byte bound plus message framing before dispatch.
        event = {
            "id": uuid.uuid4().hex,
            "model": model,
            "stage": self.stage,
            "cost": (len(request.content) + 2048) * rate + output * 0.50,
            "reserved": True,
        }
        account(event)
        response = super().handle_request(request)
        response.read()
        if response.status_code == 200:
            usage = response.json().get("usage")
            if usage:
                n_in = usage.get("input_tokens", usage.get("prompt_tokens"))
                n_out = usage.get("output_tokens", 0)
                account(
                    dict(
                        event,
                        cost=n_in * rate + n_out * 0.50,
                        reserved=False,
                        input=n_in,
                        output=n_out,
                    )
                )
        return response


def client(stage):
    if (
        os.environ.get("EVAL_PAID") != "yes"
        or os.getenv("OPENAI_MODEL", MODEL) != MODEL
    ):
        raise RuntimeError(
            "Set EVAL_PAID=yes and use gpt-6-luna to run paid evaluation"
        )
    guard = Guard()
    guard.stage = stage
    return OpenAI(
        http_client=httpx.Client(transport=guard, timeout=60), timeout=60, max_retries=1
    )
