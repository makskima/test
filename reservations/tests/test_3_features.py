"""문제 3 회귀 테스트 — 픽업 예약 화면이 고치기 전후에 그대로인가.

맞다고 볼 값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다. 화면 글자(#result-message · 「예약 현황」 표)와
저장된 예약 · 알림 수로만 확인하고, 쿼리 모양이나 함수 이름은 보지 않는다. 데이터는 notes/keep-3.md의 「정답 데이터셋」이다.
정답 데이터셋 한 줄 = subTest 한 행, 테스트 함수 = (기능, 화면) 한 쌍.
번호(OK · RP2 · W1 …)는 harness/CONTRACT-3.md 「지킬 기능」 표의 번호다.

공통 조건: 지금 = 2026-12-01(화) 14:00 서울 시각(모든 요청을 frozen_now로 고정한다) · 본점 08:00~20:00 월요일 휴무 · 호두 깜빠뉴 한도 12.
요일: 12-01 화 · 12-02 수 · 12-03 목 · 12-04 금 · 12-05 토 · 12-06 일 · 12-07 월 · 12-08 화 · 12-09 수 · 12-14 월.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Notification, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
WALNUT = "walnut-campagne"
MILK = "milk-loaf"
RYE = "rye-bread"  # 한도 행이 없는 상품(기본 한도 20)
ACCEPT = "예약 완료"

MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."


def over_limit(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


def case(label, date, time, qty, expected, store="본점", product=WALNUT, existing=()):
    """정답 데이터셋 한 줄. existing = 먼저 있던 예약 [(매장, 상품, 수량, '날짜 시각')]."""
    return {"label": label, "date": date, "time": time, "qty": qty, "expected": expected,
            "store": store, "product": product, "existing": existing}


def status_rows(client):
    """「예약 현황」 표의 줄: (날짜, 매장, 상품, 예약 합계, 하루 한도, 상태) 글자."""
    with frozen_now(NOW):
        html = client.get("/reservations/new/").content.decode("utf-8")
    cells = re.findall(r'<td[^>]*data-col="(\w+)"[^>]*>(.*?)</td>', html, flags=re.S)
    texts = [" ".join(re.sub(r"<[^>]+>", "", text).split()) for _, text in cells]
    return [tuple(texts[i:i + 6]) for i in range(0, len(texts), 6)]


class PickupCase(TestCase):
    """본점(월요일 휴무) · 판교점(화요일 휴무) · 일산점(수요일 휴무)과 상품 셋(호두 · 우유 한도 12, 호밀빵 한도 행 없음)."""

    STORES = {"본점": (8, 20, 0), "판교점": (10, 20, 1), "일산점": (9, 19, 2)}

    def setUp(self):
        category = make_category("빵", "bread")
        self.products = {
            WALNUT: make_product("호두 깜빠뉴", category, slug=WALNUT),
            MILK: make_product("우유 식빵", category, slug=MILK),
            RYE: make_product("호밀빵", category, slug=RYE),
        }
        self.stores = {}
        for name, (opens, closes, closed_weekday) in self.STORES.items():
            store = make_pickup_store(name, opens, closes, closed_weekday)
            for slug in (WALNUT, MILK):
                DailyCapacity.objects.create(store=store, product=self.products[slug], daily_limit=12)
            self.stores[name] = store

    def add_existing(self, existing):
        for store, slug, qty, when in existing:
            Reservation.objects.create(
                store=self.stores[store], product=self.products[slug], quantity=qty,
                pickup_at=at(when), created_at=at("2026-11-30 10:00"),
            )

    def reset(self):
        Notification.objects.all().delete()
        Reservation.objects.all().delete()

    def book(self, c):
        with frozen_now(NOW):
            return reserve(self.client, self.stores[c["store"]], c["product"], c["qty"], c["date"], c["time"])

    def run_cases(self, cases, cumulative=False):
        """한 줄마다: (이어서가 아니면 비우고) 먼저 있던 예약을 넣고 → 화면에 예약을 보내 → 문구와 저장 수를 본다."""
        for c in cases:
            with self.subTest(c["label"]):
                if not cumulative:
                    self.reset()
                self.add_existing(c["existing"])
                before = saved_counts()
                result = self.book(c)
                after = saved_counts()
                saved = (after["reservations"] - before["reservations"], after["notifications"] - before["notifications"])
                if c["expected"] == ACCEPT:
                    self.assertTrue(result["ok"], f"{c['label']} → 예약 완료여야 하는데 「{result['message']}」")
                    self.assertEqual(result["message"], f"예약 완료: 확인 번호 P{Reservation.objects.latest('id').id:05d}")
                    self.assertEqual(saved, (1, 1), f"{c['label']} → 예약 1건 · 알림 1건이 저장돼야 한다")
                else:
                    self.assertEqual(result["message"], c["expected"], f"{c['label']} → 「{c['expected']}」여야 하는데 「{result['message']}」")
                    self.assertEqual(saved, (0, 0), f"{c['label']} → 거절인데 저장됐다")


class OkSaveTest(PickupCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_accepted_saves_one_reservation_and_one_notification(self):
        # Given: 정답 데이터셋 한 줄 = subTest 한 행(이어서 넣는다)
        cases = [
            case("12-02(수) 11:00 2개", "2026-12-02", "11:00", 2, ACCEPT),
            case("이어서 12-03(목) 11:00 3개", "2026-12-03", "11:00", 3, ACCEPT),
            case("거절 입력 12-02 11:00 11개", "2026-12-02", "11:00", 11, MSG_QTY),
        ]
        # When: 예약 화면에 보낸다 → Then: 예약 완료 문구 · 저장된 예약 · 알림 수
        self.run_cases(cases, cumulative=True)
        self.assertEqual(saved_counts(), {"reservations": 2, "notifications": 2})
        self.assertEqual(sorted(Reservation.objects.values_list("quantity", flat=True)), [2, 3])
        self.assertEqual(
            sorted(Notification.objects.values_list("reservation_id", flat=True)),
            sorted(Reservation.objects.values_list("id", flat=True)),
        )


class Rp2HoursTest(PickupCase):
    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_hours_until_30_minutes_before_closing(self):
        # Given: 받는 값(19:30 · 08:00 · 일산점 18:30)과 한 칸 넘은 값(19:31 · 07:59 · 19:45 · 일산점 18:31)
        cases = [
            case("본점 12-02 19:30", "2026-12-02", "19:30", 2, ACCEPT),
            case("본점 12-02 19:31", "2026-12-02", "19:31", 2, MSG_HOURS),
            case("본점 12-02 08:00", "2026-12-02", "08:00", 2, ACCEPT),
            case("본점 12-02 07:59", "2026-12-02", "07:59", 2, MSG_HOURS),
            case("본점 12-02 19:45 (E4)", "2026-12-02", "19:45", 2, MSG_HOURS),
            case("일산점(09:00~19:00) 12-03 18:30", "2026-12-03", "18:30", 2, ACCEPT, store="일산점"),
            case("일산점 12-04 18:31", "2026-12-04", "18:31", 2, "픽업 시각은 09:00~18:30 사이여야 합니다.", store="일산점"),
        ]
        # When: 예약 화면에 보낸다 → Then: 예약 완료 또는 영업시간 안내 · 저장 수
        self.run_cases(cases)


class Rp3LeadTimeTest(PickupCase):
    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_after_now(self):
        # Given: 지금 14:00 · 받는 값(16:00)과 한 칸 넘은 값(15:59 · 15:30)
        cases = [
            case("12-01(화) 16:00", "2026-12-01", "16:00", 2, ACCEPT),
            case("12-01 15:59", "2026-12-01", "15:59", 2, MSG_LEAD),
            case("12-01 15:30 (E5)", "2026-12-01", "15:30", 2, MSG_LEAD),
        ]
        # When: 예약 화면에 보낸다 → Then: 예약 완료 또는 2시간 안내 · 저장 수
        self.run_cases(cases)


class Rp4DaysTest(PickupCase):
    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        # Given: 받는 값(오늘 · 7일째)과 한 칸 넘은 값(8일째 · 어제)
        cases = [
            case("12-01(오늘) 16:00", "2026-12-01", "16:00", 2, ACCEPT),
            case("12-08(화, 7일째) 11:00", "2026-12-08", "11:00", 2, ACCEPT),
            case("12-09(수, 8일째) 11:00 (E6)", "2026-12-09", "11:00", 2, MSG_DAYS),
            case("11-30(월, 어제) 11:00", "2026-11-30", "11:00", 2, MSG_DAYS),
        ]
        # When: 예약 화면에 보낸다 → Then: 예약 완료 또는 7일 안내 · 저장 수
        self.run_cases(cases)


class Rp5QuantityTest(PickupCase):
    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        # Given: 받는 값(1개 · 10개)과 한 칸 넘은 값(0개 · 11개)
        cases = [
            case("1개", "2026-12-03", "11:00", 1, ACCEPT),
            case("10개", "2026-12-02", "11:00", 10, ACCEPT),
            case("0개", "2026-12-02", "11:00", 0, MSG_QTY),
            case("11개 (E7)", "2026-12-02", "11:00", 11, MSG_QTY),
        ]
        # When: 예약 화면에 보낸다 → Then: 예약 완료 또는 수량 안내 · 저장 수
        self.run_cases(cases)


class Rp6CapacityTest(PickupCase):
    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_limit_is_rejected_with_remaining(self):
        # Given: 호두 한도 12 · 12-02 11:00에 먼저 10개(같은 시각) / 한도 행 없는 호밀빵은 기본 한도 20
        ten = [("본점", WALNUT, 10, "2026-12-02 11:00")]
        cases = [
            case("10 + 2 = 12 (한도를 딱 채움)", "2026-12-02", "11:00", 2, ACCEPT, existing=ten),
            case("10 + 3 = 13 (한도 + 1)", "2026-12-02", "11:00", 3, over_limit(2), existing=ten),
            case("12(10 + 2) 뒤에 1개", "2026-12-02", "11:00", 1, over_limit(0), existing=ten + [("본점", WALNUT, 2, "2026-12-02 11:00")]),
            case("호밀빵 18 + 2 = 20 (기본 한도)", "2026-12-02", "11:00", 2, ACCEPT, product=RYE, existing=[("본점", RYE, 18, "2026-12-02 11:00")]),
            case("호밀빵 18 + 3 = 21", "2026-12-02", "11:00", 3, over_limit(2), product=RYE, existing=[("본점", RYE, 18, "2026-12-02 11:00")]),
        ]
        # When: 같은 시각에 예약을 보낸다 → Then: 예약 완료 또는 남은 수량 안내 · 저장 수
        self.run_cases(cases)


class PrioTest(PickupCase):
    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_only_the_highest_priority_message_is_shown(self):
        # Given: 둘 이상 어기는 입력(수량 → 날짜 → 영업시간 → 2시간 → 한도 순). 휴무가 낀 순서는 재현 테스트 C4가 맡는다
        cases = [
            case("11개 + 8일째 (수량 + 날짜)", "2026-12-09", "11:00", 11, MSG_QTY),
            case("11개 + 8일째 + 07:59 (수량 + 날짜 + 영업시간)", "2026-12-09", "07:59", 11, MSG_QTY),
            case("12-14(월) 07:00 (날짜 + 휴무 + 영업시간)", "2026-12-14", "07:00", 2, MSG_DAYS),
            case("12-01 07:00 (영업시간 + 2시간)", "2026-12-01", "07:00", 2, MSG_HOURS),
            case("12-01 15:30 3개 (2시간 + 한도)", "2026-12-01", "15:30", 3, MSG_LEAD,
                 existing=[("본점", WALNUT, 10, "2026-12-01 15:30")]),
        ]
        # When: 예약 화면에 보낸다 → Then: 안내 하나 · 저장 0건
        self.run_cases(cases)


class W1OpenWeekdaysTest(PickupCase):
    # 기능: 휴무가 아닌 화~토요일 픽업은 받는다 (W1) · F-PICKUP-008 · T-PICKUP-008-FUNC-001
    def test_w1_tuesday_to_saturday_are_accepted(self):
        # Given: 본점(월요일 휴무) 화~토 각 2개(이어서 넣는다)
        cases = [
            case("12-01(화) 17:00", "2026-12-01", "17:00", 2, ACCEPT),
            case("12-02(수) 11:00", "2026-12-02", "11:00", 2, ACCEPT),
            case("12-03(목) 11:00", "2026-12-03", "11:00", 2, ACCEPT),
            case("12-04(금) 11:00", "2026-12-04", "11:00", 2, ACCEPT),
            case("12-05(토) 11:00", "2026-12-05", "11:00", 2, ACCEPT),
        ]
        # When: 예약 화면에 보낸다 → Then: 모두 예약 완료 · 예약 5건 · 알림 5건
        self.run_cases(cases, cumulative=True)
        self.assertEqual(saved_counts(), {"reservations": 5, "notifications": 5})


class M1OtherStoresTest(PickupCase):
    # 기능: 휴무 요일이 다른 매장(판교점 화 · 일산점 수)도 휴무가 아닌 요일은 받는다 (M1) · F-PICKUP-009 · T-PICKUP-009-FUNC-001
    def test_m1_other_stores_accept_their_open_days(self):
        # Given: 판교점(화요일 휴무) 수 · 목 · 일, 일산점(수요일 휴무) 목 · 일 · 월(이어서 넣는다)
        cases = [
            case("판교점 12-02(수) 11:00", "2026-12-02", "11:00", 2, ACCEPT, store="판교점"),
            case("판교점 12-03(목) 11:00", "2026-12-03", "11:00", 2, ACCEPT, store="판교점"),
            case("판교점 12-06(일) 11:00", "2026-12-06", "11:00", 2, ACCEPT, store="판교점"),
            case("일산점 12-03(목) 11:00", "2026-12-03", "11:00", 2, ACCEPT, store="일산점"),
            case("일산점 12-06(일) 11:00", "2026-12-06", "11:00", 2, ACCEPT, store="일산점"),
            case("일산점 12-07(월) 11:00", "2026-12-07", "11:00", 2, ACCEPT, store="일산점"),
        ]
        # When: 예약 화면에 보낸다 → Then: 모두 예약 완료 · 예약 6건 · 알림 6건
        self.run_cases(cases, cumulative=True)
        self.assertEqual(saved_counts(), {"reservations": 6, "notifications": 6})


class L1DailyTotalTest(PickupCase):
    # 기능: 하루 합계가 한도와 같으면 받고, 다른 날 · 다른 매장 · 다른 상품의 예약은 세지 않는다 (L1) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_l1_daily_total_equal_to_limit_is_accepted_and_others_are_not_counted(self):
        # Given: 호두 한도 12 · 10개가 먼저 있는 여러 경우(같은 날 같은 시각 · 다른 시각 · 다른 날 · 날짜 경계 · 다른 매장 · 다른 상품)
        cases = [
            case("같은 11:00 10 + 2 = 12", "2026-12-02", "11:00", 2, ACCEPT, existing=[("본점", WALNUT, 10, "2026-12-02 11:00")]),
            case("12:00 10 + 2 = 12 (E9)", "2026-12-02", "12:00", 2, ACCEPT, existing=[("본점", WALNUT, 10, "2026-12-02 11:00")]),
            case("다른 날: 12-03에 10개, 12-02에 10개", "2026-12-02", "12:00", 10, ACCEPT, existing=[("본점", WALNUT, 10, "2026-12-03 11:00")]),
            case("12-03 00:00의 10개는 12-02가 아니다", "2026-12-02", "19:30", 10, ACCEPT, existing=[("본점", WALNUT, 10, "2026-12-03 00:00")]),
            case("12-01 23:30의 10개는 12-02가 아니다", "2026-12-02", "08:00", 10, ACCEPT, existing=[("본점", WALNUT, 10, "2026-12-01 23:30")]),
            case("다른 매장: 판교점 10개, 본점 10개", "2026-12-02", "12:00", 10, ACCEPT, existing=[("판교점", WALNUT, 10, "2026-12-02 11:00")]),
            case("다른 상품: 호두 10개, 우유 식빵 10개", "2026-12-02", "12:00", 10, ACCEPT, product=MILK, existing=[("본점", WALNUT, 10, "2026-12-02 11:00")]),
        ]
        # When: 예약 화면에 보낸다 → Then: 모두 예약 완료 · 저장 1건씩
        self.run_cases(cases)


class St1StatusTableTest(PickupCase):
    LABELS = {"본점": "본점 (08:00~20:00, 월요일 휴무)", "판교점": "판교점 (10:00~20:00, 화요일 휴무)"}

    # 기능: 「예약 현황」 표는 날짜 · 매장 · 상품별 예약 합계와 하루 한도를 보여 주고, 합계가 한도를 넘는 줄만 「한도 초과」로 표시한다 (ST1) · F-PICKUP-011 · T-PICKUP-011-FUNC-001
    def test_st1_status_table_shows_totals_limits_and_flags_only_over_limit(self):
        main, pangyo = self.LABELS["본점"], self.LABELS["판교점"]
        # Given: 정답 데이터셋 한 줄 = (화면으로 넣는 예약, 먼저 있던 예약, 표에 보여야 할 줄)
        walnut = "호두 깜빠뉴"
        cases = [
            ("화면 12-02 08:00 2개 + 19:30 3개 + 12-03 08:00 4개",
             [("2026-12-02", "08:00", 2), ("2026-12-02", "19:30", 3), ("2026-12-03", "08:00", 4)], [],
             [("12-02(수)", main, walnut, "5개", "12개", "정상"), ("12-03(목)", main, walnut, "4개", "12개", "정상")]),
            ("12-04 7개 + 5개 = 한도",
             [], [("본점", WALNUT, 7, "2026-12-04 11:00"), ("본점", WALNUT, 5, "2026-12-04 12:00")],
             [("12-04(금)", main, walnut, "12개", "12개", "정상")]),
            ("12-05 7개 + 6개 = 한도 + 1",
             [], [("본점", WALNUT, 7, "2026-12-05 11:00"), ("본점", WALNUT, 6, "2026-12-05 12:00")],
             [("12-05(토)", main, walnut, "13개", "12개", "한도 초과")]),
            ("한도 행 없는 호밀빵 12-04 20개",
             [], [("본점", RYE, 20, "2026-12-04 11:00")],
             [("12-04(금)", main, "호밀빵", "20개", "20개", "정상")]),
            ("판교점 12-02 호두 3개",
             [], [("판교점", WALNUT, 3, "2026-12-02 11:00")],
             [("12-02(수)", pangyo, walnut, "3개", "12개", "정상")]),
        ]
        for label, screen_bookings, existing, expected_rows in cases:
            with self.subTest(label):
                self.reset()
                self.add_existing(existing)
                for date, time, qty in screen_bookings:
                    result = self.book(case(label, date, time, qty, ACCEPT))
                    self.assertTrue(result["ok"], f"{date} {time} {qty}개 → 예약 완료여야 하는데 「{result['message']}」")
                # When: 예약 화면을 열어 → Then: 「예약 현황」 표의 줄
                self.assertEqual(status_rows(self.client), expected_rows, f"{label} → 표의 줄이 규칙으로 센 값과 같아야 한다")
