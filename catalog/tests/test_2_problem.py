"""문제 2 재현 테스트 — 골드 회원 금액이 화면마다 다르다. 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 지금 화면의 값을 베끼지 않는다.
번호(C1 · G1 · G2)는 harness/CONTRACT-2.md 「재현 테스트」 표의 번호다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class ProblemData(TestCase):
    def setUp(self):
        bread = make_category("식빵", "bread-cat")
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")


class C1CartUnitTest(ProblemData):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-008 · T-PRICING-008-REG-001
    def test_c1_cart_unit_equals_detail_price(self):
        # Given: 골드 · 호두 깜빠뉴(정가 4,350원) 2개. 규칙: 4,350 × 90 ÷ 100 = 3,915 → 10원 미만 버림 3,910
        # When: 상세 → 장바구니 → 주문 흐름을 따라 한다 → Then: 상세 회원가 · 장바구니 단가
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        self.assertEqual(seen["detail"], "3,910원", "상세 회원가(규칙 3,910원)")
        self.assertEqual(seen["cart_unit"], seen["detail"], f"장바구니 단가 {seen['cart_unit']}는 상세 회원가 {seen['detail']}와 같아야 한다")
        self.assertEqual(seen["cart_unit"], "3,910원", "장바구니 단가: 규칙 3,910원")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-008 · T-PRICING-008-REG-002
    def test_c1_cart_total_equals_order_total(self):
        # Given: 골드 · 호두 깜빠뉴 2개. 규칙: 3,910 × 2 = 7,820
        # When: 장바구니 → 주문 흐름을 따라 한다 → Then: 주문 금액 · 장바구니 합계
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        self.assertEqual(seen["order_total"], "7,820원", "주문 금액(규칙 3,910 × 2 = 7,820원)")
        self.assertEqual(seen["cart_total"], seen["order_total"], f"장바구니 합계 {seen['cart_total']}는 주문 금액 {seen['order_total']}와 같아야 한다")


class G1FollowSettingTest(ProblemData):
    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-009 · T-PRICING-009-REG-001
    def test_g1_all_five_screens_follow_15_percent(self):
        # Given: 테스트 안에서만 할인율을 15%로 덮어쓴 골드 · 호두 깜빠뉴 2개. 규칙: 4,350 × 85 ÷ 100 = 3,697 → 3,690원, 「골드 회원 15% 할인」
        # When: 목록 · 상세 · 장바구니 · 주문 · 헤더 배너를 본다 → Then: 다섯 곳 모두 규칙 값(5/5)
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(following, len(report), describe_follow(report))


class G2SingleSourceTest(TestCase):
    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-010 · T-PRICING-010-REG-001
    def test_g2_one_setting_read_and_no_hardcoded_number(self):
        # Given: 앱 코드(catalog/ .py · templates/ .html, 테스트 · 마이그레이션 제외) → When: 소스를 검색한다 → Then: 설정 참조 1곳 · 하드코딩 0곳
        found = source_report()
        self.assertEqual(len(found["setting_reads"]), 1, f"설정 참조는 1곳이어야 한다: {found['setting_reads']}")
        self.assertEqual(found["literals"], [], f"화면 코드에 할인 숫자 · 문구를 적지 않는다: {found['literals']}")
