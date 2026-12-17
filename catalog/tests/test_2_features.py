"""문제 2 회귀 테스트 — 골드 회원가 · 장바구니 · 주문 · 헤더 배너가 고치기 전후에 그대로인가.

맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다(식은 데이터 표 옆 주석). 화면에 보이는 글자와
저장된 데이터 수로만 확인하고, 함수 이름이나 식의 모양은 보지 않는다.
데이터는 notes/keep-2.md의 「정답 데이터셋」 한 줄 = subTest 한 행이다.
번호(P1 · P2 …)는 harness/CONTRACT-2.md 「지킬 기능」 표의 번호다.

골드 정가 4,350원의 장바구니 단가 · 줄 금액 · 합계는 지금 규칙과 다른 알려진 버그라 값을 확인하는 행에 넣지 않는다
(재현 테스트 C1이 맡는다). 그 자리의 장바구니 테스트는 「보인 단가 × 수량 = 보인 줄 금액」처럼 값에 기대지 않는 규칙만 본다.
"""

import re

from django.test import Client, TestCase

from catalog.models import Order
from catalog.tests.factories import make_category, make_product
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier
from reservations.tests.flow import frozen_now, make_pickup_store

BANNER_GOLD_10 = "골드 회원 10% 할인"
EMPTY_CART = "장바구니가 비어 있습니다."


def won(n):
    return f"{n:,}원"


def to_int(text):
    return int(text.replace(",", "").replace("원", ""))


class PricingData(TestCase):
    """정가별 상품. 4,350원은 10원 미만 끝자리가 생기는 값(3,915), 5,000원은 끝자리가 없는 값(4,500), 2,995원은 일반 등급용."""

    PRICES = (4350, 5000, 2995)

    def setUp(self):
        bread = make_category("식빵", "bread-cat")
        self.slug = {}
        for price in self.PRICES:
            self.slug[price] = make_product(f"빵 {price}", bread, price=price, slug=f"bread-{price}").slug

    def seen(self, tier, price, quantity=2):
        """등급 선택 → 목록 → 상세 → 장바구니 → 주문 흐름에서 각 화면이 보인 금액(제공 도구)."""
        return screen_prices(self.client, self.slug[price], quantity=quantity, tier=tier)

    def fill_cart(self, tier, items):
        """items = [(정가, 수량), …]"""
        set_tier(self.client, tier)
        self.client.post("/cart/clear/")
        for price, quantity in items:
            self.client.post(f"/cart/add/{self.slug[price]}/", {"quantity": quantity})

    def cart_html(self):
        return self.client.get("/cart/").content.decode("utf-8")

    def order(self):
        """장바구니를 주문하고 주문 완료 화면 HTML을 돌려준다."""
        return self.client.post("/order/", follow=True).content.decode("utf-8")


# ---------------------------------------------------------------- P1 · F-PRICING-001
class P1BasicTierTest(PricingData):
    # 정답 데이터셋: (등급, 정가, 수량, 목록 · 상세에 보이는 금액)
    VIEW = [
        ("basic", 4350, 2, "4,350원"),  # 일반은 정가 그대로 (끝자리를 버리면 4,350 → 4,350이라 같다 — 4,355는 P6)
        ("gold", 4350, 2, "3,910원"),  # 같은 상품 골드: 4,350 × 90 ÷ 100 = 3,915 → 3,910
        ("basic", 2995, 3, "2,995원"),  # 일반 2,995원 × 3: 끝자리 5가 그대로 보인다
    ]
    # 장바구니 · 주문: (등급, 정가, 수량, 단가, 줄 금액)
    BASIC_LINES = [
        ("basic", 4350, 2, "4,350원", "8,700원"),  # 4,350 × 2
        ("basic", 2995, 3, "2,995원", "8,985원"),  # 2,995 × 3
    ]

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_list_shows_list_price(self):
        for tier, price, quantity, expected in self.VIEW:
            # Given: 등급 · 정가 · 수량 한 줄 = subTest 한 행
            with self.subTest(tier=tier, price=price):
                # When: 목록 화면을 요청한다 → Then: 보이는 금액
                self.assertEqual(self.seen(tier, price, quantity)["list"], expected)

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-002
    def test_p1_detail_shows_list_price_without_banner(self):
        for tier, price, quantity, expected in self.VIEW:
            # Given: 등급 · 정가 · 수량 한 줄 = subTest 한 행
            with self.subTest(tier=tier, price=price):
                # When: 상세 화면을 요청한다 → Then: 보이는 금액(일반이면 배너 없음)
                seen = self.seen(tier, price, quantity)
                self.assertEqual(seen["detail"], expected)
                if tier == "basic":
                    self.assertEqual(seen["banner"], "", "일반 등급에는 배너가 없다")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-003
    def test_p1_cart_shows_list_price(self):
        # 골드 4,350원 행은 장바구니 단가가 알려진 버그(C1)라 일반 행만 본다
        for tier, price, quantity, unit, line in self.BASIC_LINES:
            # Given: 일반 등급 · 정가 · 수량 한 줄 = subTest 한 행
            with self.subTest(tier=tier, price=price):
                # When: 장바구니 화면을 요청한다 → Then: 보이는 단가 · 줄 금액
                seen = self.seen(tier, price, quantity)
                self.assertEqual(seen["cart_unit"], unit)
                self.assertEqual(seen["cart_line"], line)
                self.assertEqual(seen["cart_total"], line)

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-004
    def test_p1_order_shows_list_price(self):
        rows = self.BASIC_LINES + [("gold", 4350, 2, "3,910원", "7,820원")]  # 골드: 3,910 × 2
        for tier, price, quantity, unit, line in rows:
            # Given: 등급 · 정가 · 수량 한 줄 = subTest 한 행
            with self.subTest(tier=tier, price=price):
                # When: 주문 완료 화면을 요청한다 → Then: 보이는 단가 · 주문 금액
                seen = self.seen(tier, price, quantity)
                self.assertEqual(seen["order_unit"], unit)
                self.assertEqual(seen["order_total"], line)


# ---------------------------------------------------------------- P2 · F-PRICING-002
class P2MemberPriceTest(PricingData):
    # 정답 데이터셋: (정가, 규칙으로 계산한 골드 회원가). 할인율 10%
    GOLD = [
        (4350, "3,910원"),  # 4,350 × 90 ÷ 100 = 3,915 → 10원 미만 버림 3,910 (반올림이면 3,920)
        (5000, "4,500원"),  # 5,000 × 90 ÷ 100 = 4,500 (버릴 끝자리 없음)
    ]

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_list_price_is_floored(self):
        for price, expected in self.GOLD:
            # Given: 골드 · 정가 한 줄 = subTest 한 행
            with self.subTest(price=price):
                # When: 목록 화면을 요청한다 → Then: 보이는 회원가
                self.assertEqual(self.seen("gold", price)["list"], expected)

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-002
    def test_p2_detail_price_is_floored(self):
        for price, expected in self.GOLD:
            # Given: 골드 · 정가 한 줄 = subTest 한 행
            with self.subTest(price=price):
                # When: 상세 화면을 요청한다 → Then: 보이는 회원가
                self.assertEqual(self.seen("gold", price)["detail"], expected)

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-003
    def test_p2_cart_unit_is_floored(self):
        # 정가 4,350원 행은 장바구니 단가가 알려진 버그(C1)라 끝자리 없는 5,000원 행만 본다
        for price, expected in [row for row in self.GOLD if row[0] == 5000]:
            # Given: 골드 · 정가 한 줄 = subTest 한 행
            with self.subTest(price=price):
                # When: 장바구니 화면을 요청한다 → Then: 보이는 단가
                self.assertEqual(self.seen("gold", price)["cart_unit"], expected)

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-004
    def test_p2_order_unit_is_floored(self):
        for price, expected in self.GOLD:
            # Given: 골드 · 정가 한 줄 = subTest 한 행
            with self.subTest(price=price):
                # When: 주문 완료 화면을 요청한다 → Then: 보이는 단가
                self.assertEqual(self.seen("gold", price)["order_unit"], expected)


# ---------------------------------------------------------------- P3 · F-PRICING-003
class P3LineAndTotalTest(PricingData):
    # 정답 데이터셋: 골드 주문의 (장바구니 담기 [(정가, 수량)…], 주문 완료의 줄 금액들, 주문 금액)
    ORDERS = [
        ([(4350, 2)], ["7,820원"], "7,820원"),  # 회원가 3,910원 × 2 = 7,820
        ([(4350, 2), (5000, 1)], ["7,820원", "4,500원"], "12,320원"),  # 3,910 × 2 + 4,500 × 1 = 12,320
    ]

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_cart_line_is_unit_times_quantity_and_total_is_sum(self):
        # 장바구니의 단가(3,910 · 3,920)는 C1이 맡으므로 값을 적지 않고, 화면에 보인 단가 × 수량 = 보인 줄 금액을 본다
        for items, _lines, _total in self.ORDERS:
            # Given: 골드 · 담은 상품 한 줄 = subTest 한 행
            with self.subTest(items=items):
                self.fill_cart("gold", items)
                # When: 장바구니 화면을 요청한다 → Then: 줄 금액 = 보인 단가 × 수량, 합계 = 줄 금액의 합
                html = self.cart_html()
                rows = _rows(html, "data-line")
                self.assertEqual(len(rows), len(items))
                for row in rows:
                    self.assertEqual(row["line_total"], won(to_int(row["unit_price"]) * int(row["quantity"])), f"{row['slug']} 줄 금액")
                self.assertEqual(_text(html, "cart-total"), won(sum(to_int(row["line_total"]) for row in rows)))

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_order_line_and_total(self):
        for items, lines, total in self.ORDERS:
            # Given: 골드 · 담은 상품 한 줄 = subTest 한 행
            with self.subTest(items=items):
                self.fill_cart("gold", items)
                # When: 주문한다 → Then: 주문 완료 화면의 줄 금액들과 주문 금액
                html = self.order()
                self.assertEqual([row["line_total"] for row in _rows(html, "data-line")], lines)
                self.assertEqual(_text(html, "order-total"), total)


# ---------------------------------------------------------------- P4 · F-PRICING-004
class P4BannerTest(PricingData):
    """할인율 10%(운영 설정)인 골드 등급의 머리글 배너. 화면마다 함수 하나."""

    def gold_banner(self, url):
        set_tier(self.client, "gold")
        return _text(self.client.get(url).content.decode("utf-8"), "member-banner")

    def reservation_new_html(self):
        """픽업 예약 화면(2026-12-01 14:00 고정)을 요청한다."""
        make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        with frozen_now("2026-12-01 14:00"):
            return self.client.get("/reservations/new/").content.decode("utf-8")

    def reservation_done_html(self):
        """예약 1건을 넣어 예약 완료 화면(2026-12-01 14:00 고정)을 요청한다."""
        store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        with frozen_now("2026-12-01 14:00"):
            response = self.client.post(
                "/reservations/new/",
                {"store": store.pk, "product": self.slug[4350], "quantity": 1, "pickup_date": "2026-12-02", "pickup_time": "11:00"},
            )
        return response.content.decode("utf-8")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_on_home(self):
        # Given: 할인율 10% · 골드 → When: 홈 화면을 요청한다 → Then: 보이는 배너
        self.assertEqual(self.gold_banner("/"), BANNER_GOLD_10)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-002
    def test_p4_banner_on_list(self):
        # Given: 할인율 10% · 골드 → When: 목록 화면을 요청한다 → Then: 보이는 배너
        self.assertEqual(self.gold_banner("/products/"), BANNER_GOLD_10)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-003
    def test_p4_banner_on_detail(self):
        # Given: 할인율 10% · 골드 → When: 상세 화면을 요청한다 → Then: 보이는 배너
        self.assertEqual(self.gold_banner(f"/products/{self.slug[4350]}/"), BANNER_GOLD_10)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-004
    def test_p4_banner_on_cart(self):
        # Given: 할인율 10% · 골드 → When: 장바구니 화면을 요청한다 → Then: 보이는 배너
        self.assertEqual(self.gold_banner("/cart/"), BANNER_GOLD_10)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-005
    def test_p4_banner_on_order_complete(self):
        # Given: 할인율 10% · 골드 · 5,000원 1개를 담는다
        self.fill_cart("gold", [(5000, 1)])
        # When: 주문해 주문 완료 화면을 본다 → Then: 보이는 배너
        self.assertEqual(_text(self.order(), "member-banner"), BANNER_GOLD_10)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-006
    def test_p4_banner_on_reservation_new(self):
        # Given: 할인율 10% · 골드
        set_tier(self.client, "gold")
        # When: 픽업 예약 화면을 요청한다 → Then: 보이는 배너
        self.assertEqual(_text(self.reservation_new_html(), "member-banner"), BANNER_GOLD_10)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-007
    def test_p4_banner_on_reservation_done(self):
        # Given: 할인율 10% · 골드 · 예약 1건
        set_tier(self.client, "gold")
        # When: 예약하고 예약 완료 화면을 본다 → Then: 예약 완료 문구와 보이는 배너
        html = self.reservation_done_html()
        self.assertIn("예약 완료", html)
        self.assertEqual(_text(html, "member-banner"), BANNER_GOLD_10)


# ---------------------------------------------------------------- P5 · F-PRICING-005
class P5TierSelectTest(PricingData):
    # 정답 데이터셋: (이름, 고른 등급들 — 차례로, 마지막에 선택된 등급, 배너)
    ROWS = [
        ("처음 방문", [], "basic", ""),
        ("골드 선택", ["gold"], "gold", BANNER_GOLD_10),
        ("골드 뒤 일반 선택", ["gold", "basic"], "basic", ""),
        ("목록에 없는 등급 선택", ["platinum"], "basic", ""),
    ]

    def choose(self, client, picks):
        """등급 선택 폼을 차례로 보낸다. 목록에 있는 등급이면 next(목록)로 돌아오는지도 함께 본다."""
        for tier in picks:
            response = client.post("/member/tier/", {"tier": tier, "next": "/products/"})
            if tier in ("gold", "basic"):
                self.assertEqual((response.status_code, response["Location"]), (302, "/products/"), "적용하면 next 화면으로 돌아간다")

    def selected_and_banner(self, client, url):
        html = client.get(url).content.decode("utf-8")
        found = re.search(r'<option value="(\w+)"\s+selected', html)
        return (found.group(1) if found else None), _text(html, "member-banner")

    # 기능: 머리글의 회원 등급 선택으로 등급이 바뀌고 모든 화면이 따른다 (P5) · F-PRICING-005 · T-PRICING-005-FUNC-001
    def test_p5_tier_select_on_list(self):
        for name, picks, selected, banner in self.ROWS:
            # Given: 새 방문자(쿠키 없음)가 등급을 차례로 고른다 = subTest 한 행
            with self.subTest(row=name):
                client = Client()
                self.choose(client, picks)
                # When: 목록 화면을 요청한다 → Then: 등급 선택 칸과 배너
                self.assertEqual(self.selected_and_banner(client, "/products/"), (selected, banner))

    # 기능: 머리글의 회원 등급 선택으로 등급이 바뀌고 모든 화면이 따른다 (P5) · F-PRICING-005 · T-PRICING-005-FUNC-002
    def test_p5_tier_select_on_cart(self):
        for name, picks, selected, banner in self.ROWS:
            # Given: 새 방문자(쿠키 없음)가 등급을 차례로 고른다 = subTest 한 행
            with self.subTest(row=name):
                client = Client()
                self.choose(client, picks)
                # When: 장바구니 화면을 요청한다 → Then: 다른 화면도 같은 등급 선택 칸과 배너
                self.assertEqual(self.selected_and_banner(client, "/cart/"), (selected, banner))


# ---------------------------------------------------------------- P6 · F-PRICING-006
class P6OrderSavedTest(PricingData):
    # 정답 데이터셋: (이름, 등급, 정가, 수량, 저장된 주문 금액, 줄 단가, 줄 금액)
    ROWS = [
        ("골드 5,000원 2개", "gold", 5000, 2, 9000, 4500, 9000),
        ("일반 4,355원 2개", "basic", 4355, 2, 8710, 4355, 8710),
        ("골드 4,350원 2개", "gold", 4350, 2, 7820, 3910, 7820),
    ]

    def setUp(self):
        super().setUp()
        self.slug[4355] = make_product("빵 4355", make_category("끝자리", "tail-cat"), price=4355, slug="bread-4355").slug

    # 기능: 주문하면 주문과 주문 줄이 저장되고 장바구니가 비워진다 (P6) · F-PRICING-006 · T-PRICING-006-FUNC-001
    def test_p6_order_and_lines_saved(self):
        for name, tier, price, quantity, total, unit, line_total in self.ROWS:
            # Given: 등급 · 정가 · 수량 한 줄 = subTest 한 행
            with self.subTest(row=name):
                before = Order.objects.count()
                self.fill_cart(tier, [(price, quantity)])
                # When: 주문한다 → Then: 저장된 주문 1건과 주문 줄 1건
                self.order()
                self.assertEqual(Order.objects.count(), before + 1, "주문 1건")
                order = Order.objects.latest("id")
                self.assertEqual((order.tier, order.total), (tier, total))
                self.assertEqual(order.lines.count(), 1, "주문 줄 1건")
                line = order.lines.get()
                self.assertEqual((line.unit_price, line.quantity, line.line_total), (unit, quantity, line_total))
        with self.subTest(row="빈 장바구니"):
            # Given: 골드 · 빈 장바구니
            before = Order.objects.count()
            set_tier(self.client, "gold")
            self.client.post("/cart/clear/")
            # When: 주문한다 → Then: 주문이 생기지 않는다
            self.client.post("/order/")
            self.assertEqual(Order.objects.count(), before, "빈 장바구니로는 주문이 생기지 않는다")

    # 기능: 주문하면 주문과 주문 줄이 저장되고 장바구니가 비워진다 (P6) · F-PRICING-006 · T-PRICING-006-FUNC-002
    def test_p6_cart_is_emptied_after_order(self):
        # Given: 골드 · 정가 5,000원 2개를 담는다
        self.fill_cart("gold", [(5000, 2)])
        # When: 주문한 뒤 장바구니 화면을 요청한다 → Then: 비어 있다는 문구
        self.order()
        self.assertContains(self.client.get("/cart/"), EMPTY_CART)


# ---------------------------------------------------------------- P7 · F-PRICING-007
class P7HiddenMemberPriceTest(PricingData):
    def list_html(self):
        return self.client.get("/products/?category=bread-cat").content.decode("utf-8")

    def detail_html(self):
        return self.client.get(f"/products/{self.slug[4350]}/").content.decode("utf-8")

    # 기능: 일반 등급에서는 목록의 회원가 칸과 상세의 회원가가 보이지 않는다 (P7) · F-PRICING-007 · T-PRICING-007-FUNC-001
    def test_p7_member_price_column_on_list(self):
        for tier in ("basic", "gold"):
            # Given: 등급 한 줄 = subTest 한 행
            with self.subTest(tier=tier):
                set_tier(self.client, tier)
                # When: 목록 화면을 요청한다
                html = self.list_html()
                rows = {row["slug"]: row for row in read_rows(html)}
                if tier == "basic":
                    # Then: 「회원가」 열 머리글 없음 · 각 줄에 회원가 칸 없음
                    self.assertNotIn("회원가", html)
                    self.assertTrue(rows and all("member_price" not in row for row in rows.values()))
                else:
                    # Then: 「골드 회원가」 열 머리글과 회원가 칸
                    self.assertIn("골드 회원가", html)
                    self.assertEqual(rows[self.slug[4350]]["member_price"], "3,910원")

    # 기능: 일반 등급에서는 목록의 회원가 칸과 상세의 회원가가 보이지 않는다 (P7) · F-PRICING-007 · T-PRICING-007-FUNC-002
    def test_p7_member_price_on_detail(self):
        for tier, expected in [("basic", ""), ("gold", "3,910원")]:
            # Given: 등급 한 줄 = subTest 한 행
            with self.subTest(tier=tier):
                set_tier(self.client, tier)
                # When: 상세 화면을 요청한다 → Then: 회원가는 일반이면 없고 골드면 3,910원, 정가 칸은 그대로
                html = self.detail_html()
                self.assertEqual(_text(html, "member-price"), expected)
                self.assertEqual(_text(html, "list-price"), "4,350원")
