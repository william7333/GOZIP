"""직방 매물을 피터팬 형식으로 변환하고 누락된 검색 문구와 태그를 생성한다."""

import asyncio
import json
from pathlib import Path

from listing_text import MODEL, generate_listing_text

SAVE_INTERVAL = 100  # 저장 간격

DATA_DIR = Path(__file__).parent.parent / "01_crawling" / "zigbang" / "data"
OUTPUT_DIR = Path(__file__).parent.parent.parent / "data" / "RDB" / "zigbangland"

def transform_zigbang_to_peterpan(item: dict) -> dict:
    """직방 데이터를 피터팬 형식으로 변환"""
    deal_info = item.get("거래_정보", {})
    deal_type = deal_info.get("거래유형", "")
    
    if deal_type == "월세":
        deposit = deal_info.get("보증금", 0)
        monthly = deal_info.get("월세", 0)
        deposit_str = f"{deposit:,}만원" if deposit else "-"
        monthly_str = f"{monthly:,}만원" if monthly else "-"
    elif deal_type == "전세":
        deposit = deal_info.get("전세금", 0)
        deposit_str = f"{deposit:,}만원" if deposit else "-"
        monthly_str = "-"
    else:
        deposit_str = "-"
        monthly_str = "-"
    
    manage_fee = deal_info.get("관리비", 0)
    manage_str = f"{manage_fee}만원" if manage_fee else "-"
    
    listing = item.get("매물_정보", {})
    area_m2 = listing.get("전용면적_m2", 0)
    area_pyeong = listing.get("전용면적_평", 0)
    floor = listing.get("해당층", "")
    total_floor = listing.get("총층", "")
    
    room_type = listing.get("방타입", "")
    if "투룸" in room_type or "쓰리룸" in room_type:
        room_count = "2개" if "투룸" in room_type else "3개"
    else:
        room_count = "1개"
    
    options = item.get("추가_옵션", [])
    life_facilities = ", ".join(options) if options else "-"
    
    has_elevator = listing.get("엘리베이터", False)
    parking = listing.get("주차", "")
    
    extra_options = []
    if has_elevator:
        extra_options.append("엘리베이터")
    if parking and "가능" in parking:
        extra_options.append("주차가능")
    if "풀옵션" in str(options) or len(options) >= 5:
        extra_options.append("풀옵션")
    
    return {
        "중개사_정보": item.get("중개사_정보", {}),
        "매물번호": item.get("매물번호", ""),
        "매물_URL": item.get("매물_URL", ""),
        "매물_이미지": item.get("매물_이미지", []),
        "주소_정보": {"전체주소": item.get("주소_정보", {}).get("전체주소", "")},
        "평면도_URL": [],
        "거래_정보": {
            "관리비": manage_str, "융자금": "-",
            "입주가능일": deal_info.get("입주가능일", "-"),
            "거래유형": deal_type, "매매가": "-",
            "보증금": deposit_str,
            "월세": monthly_str if deal_type == "월세" else "-"
        },
        "매물_정보": {
            "전입신고 여부": "-", "건축물용도": "공동주택",
            "건물형태": listing.get("건물유형", "원룸"), "건물명": "-",
            "전용/공급면적": f"{area_m2}m2/{area_m2}m2 ({area_pyeong}평/{area_pyeong}평)",
            "해당층/전체층": f"{floor}층/{total_floor}층" if floor and total_floor else "-",
            "방/욕실개수": f"{room_count}/1개",
            "방거실형태": "분리형" if "분리" in room_type else "오픈형",
            "주실기준/방향": f"안방/{listing.get('방향', '-')}향" if listing.get('방향') else "-",
            "현관유형": "-", "총세대수": "-", "총주차대수": "-",
            "주차": "가능" if parking and "가능" in parking else "불가",
            "위반건축물 여부": "-", "사용승인일": "-", "난방방식": "-",
            "냉방시설": "에어컨" if "에어컨" in options else "-",
            "생활시설": life_facilities, "보안시설": "-", "기타시설": "-"
        },
        "추가_옵션": extra_options if extra_options else options[:3],
        "주변_학교": [],
        "상세_설명": item.get("상세_설명", ""),
        "좌표_정보": {
            "위도": item.get("위치", {}).get("위도"),
            "경도": item.get("위치", {}).get("경도")
        },
        "search_text": "",
        "style_tags": []
    }


def extract_listing_info(item: dict) -> str:
    """매물 정보 추출 (GPT 프롬프트용)"""
    parts = []
    addr = item.get("주소_정보", {}).get("전체주소", "")
    if addr:
        parts.append(f"주소: {addr}")
    
    deal = item.get("거래_정보", {})
    if deal.get("거래유형"):
        parts.append(f"거래유형: {deal['거래유형']}")
    if deal.get("보증금") and deal["보증금"] != "-":
        parts.append(f"보증금: {deal['보증금']}")
    if deal.get("월세") and deal["월세"] != "-":
        parts.append(f"월세: {deal['월세']}")
    if deal.get("관리비") and deal["관리비"] != "-":
        parts.append(f"관리비: {deal['관리비']}")
    
    listing = item.get("매물_정보", {})
    for key in ["건물형태", "전용/공급면적", "해당층/전체층", "방/욕실개수", "방거실형태"]:
        if listing.get(key) and listing[key] != "-":
            parts.append(f"{key}: {listing[key]}")
    
    if listing.get("생활시설") and listing["생활시설"] != "-":
        parts.append(f"생활시설: {listing['생활시설']}")
    
    options = item.get("추가_옵션", [])
    if options:
        parts.append(f"추가옵션: {', '.join(options)}")
    
    detail = item.get("상세_설명", "")
    if detail:
        parts.append(f"상세설명: {detail[:500]}")
    
    return "\n".join(parts)


async def process_file(input_path: Path, output_path: Path):
    # 데이터 로드
    if output_path.exists():
        print(f"📂 기존 파일에서 이어서 처리")
        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        print(f"📥 원본 파일 로드 및 형식 변환 중...")
        with open(input_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
        data = [transform_zigbang_to_peterpan(item) for item in raw_data]
        print(f"✅ {len(data)}개 매물 형식 변환 완료")
    
    # 처리할 항목 필터링
    to_process = [(i, item) for i, item in enumerate(data) if not item.get("search_text")]
    
    total = len(data)
    already_done = total - len(to_process)
    remaining = len(to_process)
    
    print(f"📊 총 {total}개 (완료: {already_done}, 남음: {remaining})")
    
    if not to_process:
        print("✅ 모두 처리 완료!")
        return
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    for start in range(0, remaining, SAVE_INTERVAL):
        batch = to_process[start:start + SAVE_INTERVAL]
        results = await asyncio.gather(*(
            generate_listing_text(extract_listing_info(item)) for _, item in batch
        ))
        for (idx, _), result in zip(batch, results):
            data[idx].update(result)
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"저장 완료 {already_done + start + len(batch)}/{total}")


async def main():
    print(f"직방 데이터 전처리 모델 {MODEL}")

    files = [
        ("zigbang_seoul_wolse.json", "zigbang_seoul_wolse_processed.json"),
        ("zigbang_seoul_jeonse.json", "zigbang_seoul_jeonse_processed.json"),
    ]
    
    for input_name, output_name in files:
        input_path = DATA_DIR / input_name
        output_path = OUTPUT_DIR / output_name
        
        if input_path.exists():
            await process_file(input_path, output_path)
        else:
            print(f"⚠️ 파일 없음: {input_path}")
    
    print("\n🎉 모든 파일 처리 완료!")


if __name__ == "__main__":
    asyncio.run(main())
