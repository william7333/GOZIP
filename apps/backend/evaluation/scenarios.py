"""Fixed synthetic stress conversations. Expected states are built without app code."""

from .cases import DISTRICTS, STATIONS


def extra_dialogues():
    rows = []
    styles = [
        ("럭셔리한", "럭셔리함"),
        ("세련된", "세련됨"),
        ("모던한", "모던함"),
        ("조용한", "조용함"),
        ("채광 좋은", "채광좋음"),
        ("깔끔한", "깔끔함"),
        ("아늑한", "아늑함"),
        ("화이트톤", "화이트톤인테리어"),
        ("전망 좋은", "탁트인전망"),
        ("수납공간 많은", "수납공간많음"),
        ("고급스러운", "럭셔리함"),
        ("감각적인", "세련됨"),
        ("한적한", "조용함"),
        ("햇살 잘 드는", "채광좋음"),
        ("깨끗한", "깔끔함"),
    ]

    def add(group, family, *steps):
        state = {}
        turns = []
        for text, changes in steps:
            state = {k: v for k, v in (state | changes).items() if v is not None}
            turns.append([text, state])
        rows.append(
            dict(id=f"M{len(rows) + 21:03}", group=group, family=family, turns=turns)
        )

    for i, (phrase, tag) in enumerate(styles):
        loc = DISTRICTS[i] + "구"
        dest = DISTRICTS[(i + 5) % 15] + "구"
        station = STATIONS[i] + "역"
        rent = 90 + i % 6 * 10
        deposit = [2000, 3000, 5000][i % 3]
        start = dict(location=loc, deal_type="월세")
        cap = dict(max_rent=rent)
        limit = dict(max_deposit=deposit)
        pref = dict(style=[tag])
        other, next_tag = styles[(i + 3) % 10]
        suffix = ["찾아 줘", "보여주세요", "추천해 줄래?"][i % 3]
        first = (f"{loc} 월세 {suffix}", start)
        price = (
            f"한 달에 {rent}만원까지 월세로 생각해.",
            dict(deal_type="월세", **cap),
        )
        region = (f"지역은 {loc} 쪽이야.", dict(location=loc))
        cash = (f"보증금 {deposit}만원은 넘기지 말아 줘.", limit)
        rent_step = (f"월세는 최대 {rent}만 원이야.", cap)
        styled = (f"그중 {phrase} 집으로 부탁해.", pref)
        station_goal = dict(location=station, station_m=800)
        add("clarify", "location_last", price, cash, region)
        add(
            "clarify",
            "deal_last",
            (f"{loc}에 {phrase} 집 있을까?", dict(location=loc, **pref)),
            ("월세로.", dict(deal_type="월세")),
        )
        add("add", "deposit_then_cap", first, cash, rent_step)
        add(
            "change",
            "relative_price",
            (f"{loc} 월세 {rent}만원 이하로 {suffix}", start | cap),
            ("상한을 10만원 더 올릴게.", dict(max_rent=rent + 10)),
            styled,
        )
        add(
            "change",
            "deal_switch",
            first,
            rent_step,
            (
                "월세 말고 전세로 볼게. 4억까지.",
                dict(deal_type="전세", max_rent=None, max_deposit=40000),
            ),
        )
        add(
            "remove",
            "drop_deposit",
            first,
            cash,
            ("보증금은 상관없어. 제한 풀어줘.", dict(max_deposit=None)),
            rent_step,
        )
        add(
            "reference",
            "park",
            (
                f"{station}에서 직선 800m 안쪽 월세 {suffix}",
                station_goal | dict(deal_type="월세"),
            ),
            ("거기서 공원도 500m 이내로 골라 줘.", dict(park_m=500)),
        )
        add(
            "reference",
            "second_style",
            first,
            styled,
            (f"거기에 {other} 느낌도 추가해 줘.", dict(style=[tag, next_tag])),
        )
        add(
            "relax",
            "radius",
            (
                f"{station}에서 200m 이내 월세가 있을까?",
                dict(location=station, station_m=200, deal_type="월세"),
            ),
            ("반경 800m까지 넓히자.", dict(station_m=800)),
        )
        add(
            "mixed",
            "move_with_budget",
            first,
            cash,
            (
                f"아까 보증금 그대로 {dest}로 바꾸고 월세 {rent} 이하로.",
                dict(location=dest, **cap),
            ),
        )
        add(
            "change",
            "replace_preference",
            first,
            styled,
            (f"그 스타일 대신 {other} 집으로 바꿔줘.", dict(style=[next_tag])),
        )
        add(
            "mixed",
            "building_and_budget",
            (
                f"{loc} 오피스텔을 알아봐 줘.",
                dict(location=loc, building_type="오피스텔"),
            ),
            price,
            ("오피스텔 말고 원투룸만.", dict(building_type="원투룸")),
        )
    return rows
