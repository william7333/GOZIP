"""챗봇의 검색 조건과 후속 질문에 사용하는 Responses API 계약."""

import os
from functools import lru_cache
from typing import Literal, TypeVar

from openai import OpenAI
from pydantic import BaseModel, Field


class HardFilters(BaseModel):
    location: str
    deal_type: Literal["", "월세", "전세", "매매", "단기임대"]
    building_type: Literal["", "원투룸", "빌라주택", "오피스텔", "아파트"]
    max_deposit: int | None
    min_deposit: int | None
    max_rent: int | None
    max_size: float | None
    max_distance: int | None
    facilities: list[Literal["subway", "convenience", "safety", "hospital", "park", "university"]]
    options: list[Literal["세탁기", "에어컨", "냉장고", "인덕션", "가스레인지", "전자레인지",
                          "건조기", "TV", "침대", "옷장", "책상", "풀옵션"]]
    excluded_floors: list[Literal["1층", "반지하", "저층", "탑층"]]
    excluded_locations: list[str]
    direction: str


class QueryAnalysis(BaseModel):
    hard_filters: HardFilters
    soft_filters: list[str]
    search_strategy: Literal["neo4j_only", "keyword_only", "neo4j_keyword", "keyword_vector", "full"]
    use_cached_context: bool
    cached_context_reason: str
    condition_change_intent: Literal["location", "deal_type", "style"] | None
    is_out_of_service_area: bool
    has_negative_sentiment: bool
    is_irrelevant_query: bool


class FollowUps(BaseModel):
    questions: list[str] = Field(min_length=2, max_length=2)


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    return OpenAI(timeout=30, max_retries=1)


T = TypeVar("T", bound=BaseModel)


def structured_response(schema: type[T], instructions: str, content: str) -> T:
    response = _client().responses.parse(
        model=os.getenv("OPENAI_MODEL") or "gpt-6-luna",
        instructions=instructions,
        input=content,
        text_format=schema,
        reasoning={"effort": "none"},
        max_output_tokens=1000,
        store=False,
    )
    if response.status != "completed" or response.output_parsed is None:
        raise ValueError(f"Missing {schema.__name__} output ({response.status})")
    return response.output_parsed
