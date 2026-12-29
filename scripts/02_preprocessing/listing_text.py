"""피터팬과 직방 매물의 검색 문구 및 스타일 태그 생성."""

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
MODEL = os.getenv("OPENAI_MODEL") or "gpt-6-luna"
client = AsyncOpenAI(timeout=45, max_retries=4)

StyleTag = Literal[
    "깔끔함", "세련됨", "아늑함", "모던함", "럭셔리함", "탁트인전망", "화이트톤인테리어",
    "실용적임", "풀옵션", "채광좋음", "조용함", "넓은공간", "수납공간많음", "복층구조", "테라스있음",
    "1인가구추천", "신혼부부추천", "직장인추천", "학생추천", "재택근무추천",
    "신축", "가성비좋음", "반려동물가능", "주차가능", "보안좋음", "엘리베이터있음", "분리형원룸",
    "에어컨있음", "세탁기있음", "냉장고있음", "인덕션있음",
    "고층", "저층", "남향"
]

SYSTEM_PROMPT = """당신은 부동산 매물 설명을 작성하는 전문가입니다.

주어진 매물 정보를 바탕으로 다음 두 가지를 생성하세요:

1) search_text
- 3~6문장의 자연스러운 한국어 매물 설명
- 핵심 정보(위치, 건물 종류, 층수, 면적, 가격, 옵션 등) 포함
- 객관적이고 읽기 편한 문장. 입력에 명시되지 않은 구조, 위치, 가격은 추측하지 마세요.
- 상세설명의 중개사 홍보/광고는 무시하고 매물 정보만 활용

2) style_tags
- 허용된 태그 중 서로 다른 1~5개 선택
- 명시된 특성에 근거한 태그만 선택. 원룸이라는 이유만으로 분리형원룸을 선택하지 마세요."""


class ListingText(BaseModel):
    search_text: str = Field(min_length=1)
    style_tags: list[StyleTag] = Field(min_length=1, max_length=5)


async def generate_listing_text(listing_info: str) -> dict:
    response = await client.responses.parse(
        model=MODEL,
        instructions=SYSTEM_PROMPT,
        input=listing_info,
        text_format=ListingText,
        reasoning={"effort": "none"},
        max_output_tokens=800,
        store=False,
    )
    if response.status != "completed" or response.output_parsed is None:
        raise ValueError(f"Missing listing text ({response.status})")
    result = response.output_parsed
    return {"search_text": result.search_text, "style_tags": list(dict.fromkeys(result.style_tags))}
