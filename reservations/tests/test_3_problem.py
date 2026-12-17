"""문제 3 재현 테스트 — 받으면 안 되는 픽업 예약이 들어오는 문제.

고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다. 맞다고 볼 값은 업무 규칙(docs/rules-3.md RP1 · RP6 · 제약 1, 결정 테이블 E2 · E3 · E8 · E9)이다.
지금 화면의 결과(월요일 예약 완료 · 한도를 넘긴 예약 완료)를 정답으로 옮기지 않는다.
번호(C1 · C2 …)는 harness/CONTRACT-3.md 「재현 테스트」 표의 번호다. 정답 데이터셋 한 줄 = subTest 한 행.

공통 조건: 지금 = 2026-12-01(화) 14:00 서울 시각(모든 요청을 frozen_now로 고정한다) · 본점 08:00~20:00 월요일 휴무 · 호두 깜빠뉴 한도 12.
요일: 12-01 화 · 12-02 수 · 12-06 일 · 12-07 월 · 12-08 화.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Notification, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
WALNUT = "walnut-campagne"
ACCEPT = "예약 완료"


def over_limit(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


def closed(weekday, store):
    return f"선택한 날({weekday}요일)은 {store} 휴무일입니다."


def case(label, date, time, qty, expected, store="본점", existing=()):
    """정답 데이터셋 한 줄. existing = 먼저 있던 예약 [(매장, 수량, '날짜 시각')]."""
    return {"label": label, "date": date, "time": time, "qty": qty, "expected": expected, "store": store, "existing": existing}


class ProblemCase(TestCase):
    STORES = {"본점": (8, 20, 0), "판교점": (10, 20, 1), "일산점": (9, 19, 2)}

    def setUp(self):
        self.walnut = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=WALNUT)
        self.stores = {}
        for name, (opens, closes, closed_weekday) in self.STORES.items():
            store = make_pickup_store(name, opens, closes, closed_weekday)
            DailyCapacity.objects.create(store=store, product=self.walnut, daily_limit=12)
            self.stores[name] = store

    def run_cases(self, cases):
        """한 줄마다: 비우고 → 먼저 있던 예약을 넣고 → 화면에 예약을 보내 → 문구와 저장 수를 본다."""
        for c in cases:
            with self.subTest(c["label"]):
                Notification.objects.all().delete()
                Reservation.objects.all().delete()
                for store, qty, when in c["existing"]:
                    Reservation.objects.create(
                        store=self.stores[store], product=self.walnut, quantity=qty,
                        pickup_at=at(when), created_at=at("2026-11-30 10:00"),
                    )
                before = saved_counts()
                with frozen_now(NOW):
                    result = reserve(self.client, self.stores[c["store"]], WALNUT, c["qty"], c["date"], c["time"])
                after = saved_counts()
                saved = (after["reservations"] - before["reservations"], after["notifications"] - before["notifications"])
                if c["expected"] == ACCEPT:
                    self.assertTrue(result["ok"], f"{c['label']} → 예약 완료여야 하는데 「{result['message']}」")
                    self.assertEqual(saved, (1, 1), f"{c['label']} → 예약 1건 · 알림 1건이 저장돼야 한다")
                else:
                    self.assertEqual(result["message"], c["expected"], f"{c['label']} → 「{c['expected']}」여야 하는데 「{result['message']}」")
                    self.assertEqual(saved, (0, 0), f"{c['label']} → 거절인데 저장됐다")


class C1ClosedWeekdayTest(ProblemCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-012 · T-PICKUP-012-REG-001
    def test_c1_closed_weekday_is_rejected_and_other_days_are_accepted(self):
        # Given: 본점(월요일 휴무) · 휴무 요일(월)과 휴무 전날(일)
        cases = [
            case("12-07(월) 11:00 (E2)", "2026-12-07", "11:00", 2, closed("월", "본점")),
            case("12-06(일) 11:00 (E3)", "2026-12-06", "11:00", 2, ACCEPT),
        ]
        # When: 예약 화면에 보낸다 → Then: 휴무 안내(저장 0건) 또는 예약 완료
        self.run_cases(cases)


class C2DailyLimitTest(ProblemCase):
    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-013 · T-PICKUP-013-REG-001
    def test_c2_daily_limit_counts_all_times_of_the_day(self):
        # Given: 호두 한도 12 · 같은 날 다른 시각에 먼저 있던 예약 — 합계가 한도와 같으면 받고 한도 + 1이면 거절
        at_11 = [("본점", 10, "2026-12-02 11:00")]
        at_00 = [("본점", 10, "2026-12-02 00:00")]
        split = [("본점", 5, "2026-12-02 08:00"), ("본점", 5, "2026-12-02 11:00")]
        cases = [
            case("11:00에 10개 + 12:00에 3개 (E8)", "2026-12-02", "12:00", 3, over_limit(2), existing=at_11),
            case("11:00에 10개 + 12:00에 2개 (E9)", "2026-12-02", "12:00", 2, ACCEPT, existing=at_11),
            case("00:00에 10개 + 19:30에 3개", "2026-12-02", "19:30", 3, over_limit(2), existing=at_00),
            case("00:00에 10개 + 19:30에 2개", "2026-12-02", "19:30", 2, ACCEPT, existing=at_00),
            case("08:00에 5개 + 11:00에 5개 + 19:30에 3개", "2026-12-02", "19:30", 3, over_limit(2), existing=split),
            case("08:00에 5개 + 11:00에 5개 + 19:30에 2개", "2026-12-02", "19:30", 2, ACCEPT, existing=split),
        ]
        # When: 예약 화면에 보낸다 → Then: 남은 수량 안내(저장 0건) 또는 예약 완료
        self.run_cases(cases)


class C3OtherStoreClosedTest(ProblemCase):
    # 기능: 휴무 요일이 다른 매장(판교점 화 · 일산점 수)은 그 매장의 휴무 요일에 거절한다 (C3) · F-PICKUP-014 · T-PICKUP-014-REG-001
    def test_c3_other_stores_are_closed_on_their_own_weekday(self):
        # Given: 판교점(화요일 휴무) · 일산점(수요일 휴무)
        cases = [
            case("판교점 12-08(화) 11:00", "2026-12-08", "11:00", 2, closed("화", "판교점"), store="판교점"),
            case("판교점 12-07(월) 11:00", "2026-12-07", "11:00", 2, ACCEPT, store="판교점"),
            case("일산점 12-02(수) 11:00", "2026-12-02", "11:00", 2, closed("수", "일산점"), store="일산점"),
            case("일산점 12-08(화) 11:00", "2026-12-08", "11:00", 2, ACCEPT, store="일산점"),
        ]
        # When: 예약 화면에 보낸다 → Then: 그 매장의 휴무 안내(저장 0건) 또는 예약 완료
        self.run_cases(cases)


class C4ClosedBeforeOthersTest(ProblemCase):
    # 기능: 휴무 안내는 영업시간 · 2시간 · 한도 안내보다 먼저 보인다 (C4) · F-PICKUP-015 · T-PICKUP-015-REG-001
    def test_c4_closed_day_message_comes_before_hours_lead_time_and_limit(self):
        # Given: 휴무 요일에 영업시간 · 2시간 · 한도도 함께 어기는 입력(제약 1: 휴무 → 영업시간 → 2시간 → 한도)
        cases = [
            case("본점 12-07(월) 07:00 (휴무 + 영업시간)", "2026-12-07", "07:00", 2, closed("월", "본점")),
            case("판교점 12-01(화) 15:30 (휴무 + 2시간)", "2026-12-01", "15:30", 2, closed("화", "판교점"), store="판교점"),
            case("본점 12-07(월) 11:00에 12개 + 3개 (휴무 + 한도)", "2026-12-07", "11:00", 3, closed("월", "본점"),
                 existing=[("본점", 12, "2026-12-07 11:00")]),
        ]
        # When: 예약 화면에 보낸다 → Then: 휴무 안내 하나만 · 저장 0건
        self.run_cases(cases)
