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
    return rows
