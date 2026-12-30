"""Deterministic Korean requests. Never select cases based on retrieved hits."""

DISTRICTS = [
    "관악",
    "강남",
    "광진",
    "동대문",
    "마포",
    "서대문",
    "동작",
    "영등포",
    "강서",
    "송파",
    "강동",
    "성북",
    "중랑",
    "은평",
    "강북",
    "서초",
    "구로",
    "성동",
    "용산",
    "금천",
    "노원",
    "도봉",
    "양천",
    "종로",
    "중",
]
STATIONS = [
    "회기",
    "신림",
    "신논현",
    "강남",
    "논현",
    "건대입구",
    "신설동",
    "역삼",
    "홍대입구",
    "외대앞",
    "왕십리",
    "언주",
    "당곡",
    "신촌",
    "천호",
    "청량리",
    "어린이대공원",
    "학동",
    "사당",
    "신사",
    "영등포구청",
    "강동",
    "선릉",
    "영등포시장",
    "서울대입구",
]
# Surface form, independent evidence in original listing, never the generated tags.
STYLES = [
    ("햇빛이 잘 드는", "채광|햇살|햇빛|남향|남동향|남서향"),
    ("깔끔한", "깔끔|깨끗|청결|리모델링|올수리"),
    ("조용한", "조용|정숙|한적|방음"),
    ("넓은", "넓은|넓고|넓게|넓은방|널찍|넓음"),
    ("화이트톤", "화이트|흰색|백색"),
    ("수납공간이 많은", "수납|붙박이|옷장"),
    ("보안이 좋은", "CCTV|도어락|비디오폰|공동현관|경비원"),
    ("아늑한", "아늑|포근|따뜻"),
    ("모던한", "모던|세련|미니멀"),
    ("풀옵션", "풀옵션|풀옵|풀가전"),
]


def cases():
    rows = []

    def add(
        group,
        question,
        location="",
        rent=None,
        style=None,
        facility=None,
        previous=None,
        reject=None,
        deal="월세",
        deposit=None,
        targets=None,
    ):
        n = len(rows) + 1
        rows.append(
            {
                "id": f"Q{n:03}",
                "split": "dev" if n % 5 == 0 else "holdout",
                "group": group,
                "question": question,
                "previous": previous,
                "reject": reject,
                "location": location,
                "deal": deal if not reject else None,
                "max_rent": rent,
                "max_deposit": deposit,
                "style": style,
                "facility": facility,
                **({"targets": targets, "split": "holdout"} if targets else {}),
            }
        )

    for i in range(30):
        d = DISTRICTS[i % 25] + "구"
        cap = [70, 120, 90, 80, 110][i % 5]
        if i >= 25:
            add(
                "budget",
                f"{d} 전세 3억 이하 매물을 찾아줘",
                d,
                deal="전세",
                deposit=30000,
            )
        else:
            add("budget", f"{d} 월세 {cap}만원 이하인 집을 보여줘", d, cap)
    for station in STATIONS:
        loc = station + "역"
        add(
            "subway",
            f"{loc}에서 직선거리 800m 이내 월세 매물을 찾아줘",
            loc,
            facility="subway",
        )
    for station in STATIONS:
        loc = station + "역"
        add(
            "park",
            f"{loc} 반경 800m 안에서 공원이 500m 이내인 월세 집을 추천해줘",
            loc,
            facility="park",
        )
    for i in range(30):
        d = DISTRICTS[(i * 3 + i // 10) % 15] + "구"
        style = STYLES[i % 10][0]
        add("style", f"{d}에서 {style} 월세 집을 구하고 있어", d, style=style)
    for i in range(40):
        d = DISTRICTS[(i * 7 + i // 10) % 15] + "구"
        style = STYLES[i % 10][0]
        cap = 80 + 15 * (i // 10)
        add(
            "mixed",
            f"{d} 보증금 5000만원 이하 월세 {cap}만원 이하, {style} 집 추천해줘",
            d,
            cap,
            style,
            deposit=5000,
        )
    for i, district in enumerate(DISTRICTS):
        d = district + "구"
        style = STYLES[i % 10][0]
        add(
            "followup",
            f"그중에서 {style} 집으로 골라줘",
            d,
            110,
            style,
            previous=f"{d} 월세 110만원 이하 매물 찾아줘",
        )
    for i, district in enumerate(DISTRICTS[:15]):
        d = district + "구"
        style = STYLES[(i + 2) % 10][0]
        add(
            "change",
            f"월세 상한을 90만원으로 바꾸고 {style} 곳으로 찾아줘",
            d,
            90,
            style,
            previous=f"{d} 월세 130만원 이하 매물 찾아줘",
        )
    for q in (
        "부산 해운대 월세 찾아줘",
        "인천 송도 전세 알려줘",
        "경기도 광명시 빌라 추천",
        "대구 수성구 원룸 추천",
        "수원역 근처 월세 알아봐 줘",
    ):
        add("reject", q, reject="out_of_service_area")
    for q in (
        "오늘 날씨 어때?",
        "안녕",
        "파스타 만드는 법",
        "축구 경기 일정 알려줘",
        "파이썬 코드 짜줘",
    ):
        add("reject", q, reject="irrelevant_query")
    assert len(rows) == len({(x["previous"], x["question"]) for x in rows}) == 200
    expanded(add)
    assert len({(q["previous"], q["question"]) for q in rows}) == 320
    return rows


# New, held-out natural language requests. Gold evidence is separate from app tags.
PREFERENCES = [
    (
        "고급감",
        "럭셔리한|고급스러운|프리미엄 분위기의",
        "고급|럭셔리|하이엔드|프리미엄",
    ),
    (
        "세련미",
        "세련된|감각적인|스타일리시한",
        "세련|감각적|스타일리시|트렌디|스타일리쉬",
    ),
    ("현대적", "모던한|현대적인|미니멀한", "모던|현대적|미니멀|심플"),
    ("아늑함", "아늑한|포근한|따뜻한 느낌의", "아늑|포근|따스|따뜻한분위기"),
    (
        "채광",
        "해가 잘 드는|햇살 가득한|자연광이 좋은",
        "채광|햇살|햇빛|일조|햇볕|해가잘",
    ),
    ("정숙", "조용한|한적한|소음이 적은", "조용|한적|정숙|방음|소음없"),
    ("청결", "청결한|깨끗한|깔끔한", "청결|깨끗|깔끔"),
    (
        "전망",
        "시야가 탁 트인|전망이 좋은|뷰가 좋은",
        "탁트|탁뜨|전망|뷰좋|뷰가좋|막힘없",
    ),
    ("개방감", "널찍한|공간이 넓은|넓은", "넓|널찍|넓직|큼직"),
    (
        "수납",
        "수납이 넉넉한|수납공간 많은|짐 보관할 공간이 충분한",
        "수납|붙박이장|옷장",
    ),
    (
        "보안",
        "보안 좋은|방범이 잘 된|보안시설이 든든한",
        "보안|공동현관|CCTV|경비원|도어락",
    ),
    ("화이트", "화이트톤|흰색 인테리어의|하얀 느낌의", "화이트|흰색|백색|하얀"),
    ("가전", "풀옵션|가전이 다 갖춰진|풀옵션인", "풀옵|풀가전|가전완비"),
    ("복층", "복층인|복층 구조의|복층형", "복층"),
    ("신축", "신축|새로 지은|첫 입주 가능한", "신축(?!급|같|처럼)|첫입주|새건물"),
    ("실용", "실용적인|공간 활용이 좋은|효율적인 구조의", "실용|효율|공간활용"),
    ("분리", "분리형|주방이 분리된|공간 분리된", "분리형|주방분리|주방이분리|공간분리"),
    ("수리", "리모델링한|올수리된|최근 리모델링한", "리모델링|올수리|전체수리"),
    ("야외", "테라스가 있는|테라스 딸린|개인 테라스 있는", "테라스"),
    ("가성비", "가성비 좋은|가격이 합리적인|저렴한", "저렴|가성비|합리적|시세보다낮"),
]
PATTERNS = {key: regex for key, _, regex in PREFERENCES}


def expanded(add):
    for i, (key, variants, _) in enumerate(PREFERENCES):
        for j in range(6):
            loc = DISTRICTS[(i * 7 + j * 3) % 15] + "구"
            phrase = variants.split("|")[j % 3]
            target = [key]
            if j == 5:
                other, expressions, _ = PREFERENCES[(i + 7) % len(PREFERENCES)]
                phrase += " 느낌에 " + expressions.split("|")[0]
                target.append(other)
            cap = 130 if j == 3 else None
            text = [
                f"{loc} 월세 중 {phrase} 곳을 보여 줘",
                f"내 취향은 {phrase} 집이야. {loc}에서 월세로 구할 수 있을까?",
                f"월세 알아보는데 {loc} 쪽에 {phrase} 방 있어?",
                f"{loc}에서 월 130만원 이하로 {phrase} 월세 추천 부탁해",
                f"{phrase} 집을 찾고 있어. {loc} 월세 위주로 골라줄래?",
                f"{loc} 월세로 {phrase} 집을 추천해 줘. 두 조건 다 중요해",
            ][j]
            add(
                "dual" if j == 5 else "paraphrase",
                text,
                loc,
                cap,
                phrase,
                targets=target,
            )
