"""OpenAI API로 매물의 search_text와 style_tags를 병렬 생성한다."""

import asyncio
import json
from pathlib import Path

from tqdm.asyncio import tqdm_asyncio

from listing_text import MODEL, generate_listing_text

SAVE_INTERVAL = 20     # 저장 간격

DATA_DIR = Path(__file__).parent.parent.parent / "data" / "preprocessing"
OUTPUT_DIR = Path(__file__).parent.parent.parent / "data" / "RDB" / "land"

def extract_listing_info(item: dict) -> str:
    """매물 정보 추출"""
    parts = []
    
    addr = item.get("주소_정보", {}).get("전체주소", "")
    if addr:
        parts.append(f"주소: {addr}")
    
    deal = item.get("거래_정보", {})
    if deal.get("거래방식"):
        parts.append(f"거래방식: {deal['거래방식']}")
    if deal.get("관리비"):
        parts.append(f"관리비: {deal['관리비'].split(chr(10))[0][:50]}")
    
    listing = item.get("매물_정보", {})
    for key in ["건물형태", "전용/공급면적", "해당층/전체층", "방/욕실개수", "방거실형태", "사용승인일"]:
        if listing.get(key) and listing[key] != "-":
            parts.append(f"{key}: {listing[key]}")
    
    if listing.get("생활시설"):
        parts.append(f"생활시설: {listing['생활시설']}")
    if listing.get("보안시설"):
        parts.append(f"보안시설: {listing['보안시설']}")
    
    options = item.get("추가_옵션", [])
    if options:
        parts.append(f"추가옵션: {', '.join(options)}")
    
    detail = item.get("상세_설명", "")
    if detail:
        parts.append(f"상세설명 (중개사 홍보 무시): {detail}")
    
    return "\n".join(parts)


def save_progress(data: list, output_path: Path):
    """중간 저장"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

async def process_file(input_path: Path, output_path: Path):
    """파일 처리 (비동기)"""
    print(f"\n처리 중: {input_path.name}")
    
    # 입력 파일 읽기 (data/preprocessing - 최신 크롤링 데이터)
    with open(input_path, "r", encoding="utf-8") as f:
        input_data = json.load(f)
    
    # 기존 출력 파일 읽기 (data/RDB/land - 이전에 처리된 데이터)
    existing_data_by_id = {}
    if output_path.exists():
        print(f"기존 출력 파일 확인 중...")
        with open(output_path, "r", encoding="utf-8") as f:
            existing_data = json.load(f)
            # 매물번호로 인덱싱
            for item in existing_data:
                listing_id = item.get("매물번호")
                if listing_id:
                    existing_data_by_id[listing_id] = item
        print(f"  기존 데이터: {len(existing_data_by_id)}개")
    
    # 입력 데이터를 기반으로 최종 데이터 구성
    final_data = []
    to_process = []  # 새로 처리해야 할 항목 (인덱스, 매물 데이터)
    
    for i, item in enumerate(input_data):
        listing_id = item.get("매물번호")
        if not listing_id:
            final_data.append(item)
            continue
        
        # 기존 데이터에 있는지 확인
        if listing_id in existing_data_by_id:
            existing_item = existing_data_by_id[listing_id]
            
            # 기존 search_text와 style_tags가 있으면 재사용
            if existing_item.get("search_text"):
                # 기존 데이터의 search_text와 style_tags를 현재 데이터에 복사
                item["search_text"] = existing_item.get("search_text", "")
                item["style_tags"] = existing_item.get("style_tags", [])
                final_data.append(item)
            else:
                # search_text가 없으면 새로 생성 필요
                final_data.append(item)
                to_process.append((len(final_data) - 1, item))
        else:
            # 새로운 매물 - 처리 필요
            final_data.append(item)
            to_process.append((len(final_data) - 1, item))
    
    total = len(final_data)
    already_done = total - len(to_process)
    remaining = len(to_process)
    
    print(f"총 {total}개 (완료: {already_done}, 새로 처리 필요: {remaining})")
    
    if not to_process:
        print("모두 처리 완료!")
        # 변경사항이 없어도 최신 입력 데이터로 저장 (매물 정보 업데이트 반영)
        save_progress(final_data, output_path)
        return
    
    processed_count = 0
    start_time = asyncio.get_event_loop().time()
    
    # 배치 처리
    for batch_start in range(0, len(to_process), SAVE_INTERVAL):
        batch = to_process[batch_start:batch_start + SAVE_INTERVAL]
        
        tasks = [generate_listing_text(extract_listing_info(item)) for _, item in batch]
        results = await tqdm_asyncio.gather(*tasks, desc=f"배치 {batch_start//SAVE_INTERVAL + 1}")
        
        # 결과 반영
        for (idx, item), result in zip(batch, results):
            final_data[idx]["search_text"] = result.get("search_text", "")
            final_data[idx]["style_tags"] = result.get("style_tags", [])
        
        processed_count += len(batch)
        
        # 중간 저장
        save_progress(final_data, output_path)
        
        # 진행 상황 출력
        elapsed = asyncio.get_event_loop().time() - start_time
        speed = processed_count / elapsed if elapsed > 0 else 0
        items_left = remaining - processed_count
        eta_minutes = (items_left / speed / 60) if speed > 0 else 0
        
        print(f"[저장] {already_done + processed_count}/{total} 완료 | 경과: {elapsed/60:.1f}분 | 속도: {speed:.1f}개/초 | 남은 시간: 약 {eta_minutes:.1f}분")
    
    print(f"완료: {output_path}")


async def main():
    print("=" * 60)
    print("매물 search_text & style_tags 생성 (병렬 처리)")
    print(f"모델: {MODEL}")
    print(f"동시 처리: {SAVE_INTERVAL}개")
    print("429 에러 시 자동 대기 후 재시도")
    print("=" * 60)
    
    json_files = [f for f in DATA_DIR.glob("*.json") if f.name != "crawled_ids.txt"]
    print(f"\n파일: {len(json_files)}개")
    
    for json_file in json_files:
        output_path = OUTPUT_DIR / json_file.name
        await process_file(json_file, output_path)
    
    print("\n" + "=" * 60)
    print("모든 파일 처리 완료!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
