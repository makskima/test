"""문제 1 회귀 테스트 — 상품 목록(과 상세의 별점)이 고치기 전후에 그대로인가.

맞다고 볼 값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다. 화면에 보이는 글자로만 확인하고,
쿼리 모양이나 함수 이름은 보지 않는다. 데이터는 notes/keep-1.md의 「정답 데이터셋」이다.
번호(R1 · C1 …)는 harness/CONTRACT-1.md 「지킬 기능」 표의 번호다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

RATING_HEAD = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)
EMPTY_TEXT = "판매 중인 상품이 없습니다."


def list_rows(client, url="/products/"):
    return read_rows(client.get(url).content)


def detail_rating(client, product):
    html = client.get(f"/products/{product.slug}/").content.decode("utf-8")
    found = RATING_HEAD.search(html)
    return " ".join(found.group(1).split()) if found else None


class R1ActiveOnlyTest(TestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_product_is_hidden(self):
        cake = make_category("케이크", "cake")
        for i in range(5):
            make_product(f"판매 {i}", cake)
        make_product("중지 상품", cake, is_active=False)
        rows = list_rows(self.client)
        self.assertEqual(len(rows), 5, f"판매 중 5개 + 판매 중지 1개 → 5줄이어야 하는데 {len(rows)}줄")
        self.assertNotIn("중지 상품", names(rows), "판매 중지 상품이 목록에 보인다")

    # 판매 중인 상품만 목록에 보인다
    def test_r1_three_active_one_inactive(self):
        cake = make_category("케이크", "cake")
        for i in range(3):
            make_product(f"판매 {i}", cake)
        make_product("중지 상품", cake, is_active=False)
        rows = list_rows(self.client)
        self.assertEqual(len(rows), 3, f"판매 중 3개 + 판매 중지 1개 → 3줄이어야 하는데 {len(rows)}줄")

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_inactive_shows_empty_message(self):
        cake = make_category("케이크", "cake")
        make_product("중지 상품", cake, is_active=False)
        response = self.client.get("/products/")
        self.assertEqual(read_rows(response.content), [], "판매 중 0개 + 판매 중지 1개 → 0줄이어야 한다")
        self.assertContains(response, EMPTY_TEXT)

    # 판매 중인 상품만 목록에 보인다
    def test_r1_category_filter_hides_inactive_too(self):
        cake = make_category("케이크", "cake")
        make_product("판매 케이크", cake)
        make_product("중지 케이크", cake, is_active=False)
        self.assertEqual(names(list_rows(self.client, "/products/?category=cake")), ["판매 케이크"])


class R2OrderTest(TestCase):
    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        # 일부러 화면 순서와 다르게 등록한다(식빵을 먼저 만들고, 이름도 뒤섞는다)
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        self.assertEqual(names(list_rows(self.client)), ["녹차 롤", "호두 롤", "우유 식빵"])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_beats_name_order(self):
        # 종류 순서(1 → 2)와 이름순(가 → 하)이 반대인 경우: 이름순만 쓰면 순서가 뒤집힌다
        first = make_category("식빵", "bread", display_order=1)
        second = make_category("케이크", "cake", display_order=2)
        make_product("가 케이크", second)
        make_product("하 식빵", first)
        self.assertEqual(names(list_rows(self.client)), ["하 식빵", "가 케이크"])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_checklist_example_bread_first(self):
        bread = make_category("식빵", "bread", display_order=1)
        cake = make_category("케이크", "cake", display_order=2)
        make_product("나 케이크", cake)
        make_product("가 식빵", bread)
        self.assertEqual(names(list_rows(self.client)), ["가 식빵", "나 케이크"])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_filter_keeps_name_order(self):
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        self.assertEqual(names(list_rows(self.client, "/products/?category=cake")), ["녹차 롤", "호두 롤"])


class R3IngredientsTest(TestCase):
    def _ingredient_text(self, ingredients):
        cake = make_category("케이크", "cake")
        make_product("시험 상품", cake, ingredients=ingredients)
        return list_rows(self.client)[0]["ingredients"]

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_five_ingredients(self):
        text = self._ingredient_text(["호두", "버터", "밀가루", "설탕", "달걀"])
        self.assertEqual(text, "달걀, 밀가루, 버터 외 2개", f"재료 5개 → 「달걀, 밀가루, 버터 외 2개」여야 하는데 「{text}」")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients(self):
        text = self._ingredient_text(["호두", "버터", "밀가루", "달걀"])
        self.assertEqual(text, "달걀, 밀가루, 버터 외 1개", f"재료 4개 → 「달걀, 밀가루, 버터 외 1개」여야 하는데 「{text}」")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_have_no_suffix(self):
        text = self._ingredient_text(["버터", "밀가루", "달걀"])
        self.assertEqual(text, "달걀, 밀가루, 버터", f"재료 3개 → 「달걀, 밀가루, 버터」(외 0개 없음)여야 하는데 「{text}」")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_sorted_regardless_of_insert_order(self):
        text = self._ingredient_text(["호두", "버터", "밀가루"])
        self.assertEqual(text, "밀가루, 버터, 호두", f"넣은 순서(호두, 버터, 밀가루)와 달리 가나다순이어야 하는데 「{text}」")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_each_product_has_its_own_ingredients(self):
        cake = make_category("케이크", "cake")
        make_product("가 상품", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        make_product("나 상품", cake, ingredients=["우유", "소금"])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["가 상품"]["ingredients"], "달걀, 밀가루, 버터 외 2개")
        self.assertEqual(rows["나 상품"]["ingredients"], "소금, 우유", "다른 상품의 재료가 섞였다")


class R4StockTest(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake")
        self.main = make_store("본점")
        self.gangnam = make_store("강남점")
        self.suwon = make_store("수원점", is_open=False)

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_sum_of_open_stores_only(self):
        # 리뷰도 함께 둔다: 재고와 리뷰를 한꺼번에 묶어 계산하다 합계가 부풀려지는 실수를 잡는다
        make_product("시험 상품", self.cake, stocks=[(self.main, 3), (self.gangnam, 4), (self.suwon, 10)],
                     reviews=[4, 5, (1, True)])
        stock = list_rows(self.client)[0]["stock"]
        self.assertEqual(stock, "7개", f"본점 3 + 강남점 4 + 수원점(휴업) 10 → 「7개」여야 하는데 「{stock}」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_only_closed_store_stock_is_soldout(self):
        make_product("시험 상품", self.cake, stocks=[(self.main, 0), (self.suwon, 5)])
        stock = list_rows(self.client)[0]["stock"]
        self.assertEqual(stock, "품절", f"영업 매장 0 + 휴업 매장 5 → 「품절」이어야 하는데 「{stock}」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_no_stock_rows_is_soldout(self):
        make_product("시험 상품", self.cake, stocks=[], reviews=[4, 5])
        self.assertEqual(list_rows(self.client)[0]["stock"], "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_one_item_is_not_soldout(self):
        make_product("시험 상품", self.cake, stocks=[(self.main, 1), (self.suwon, 0)])
        stock = list_rows(self.client)[0]["stock"]
        self.assertEqual(stock, "1개", f"영업 매장 재고 1개 → 「1개」여야 하는데 「{stock}」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_each_product_has_its_own_stock(self):
        make_product("가 상품", self.cake, stocks=[(self.main, 3), (self.gangnam, 4)], reviews=[5, 5, 5])
        make_product("나 상품", self.cake, stocks=[(self.main, 2)])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["가 상품"]["stock"], "7개")
        self.assertEqual(rows["나 상품"]["stock"], "2개", "다른 상품의 재고가 섞였다")


class R5RatingTest(TestCase):
    def _rating(self, reviews):
        cake = make_category("케이크", "cake")
        make_product("시험 상품", cake, reviews=reviews)
        return list_rows(self.client)[0]["rating"]

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_hidden_review_excluded_and_half_rounds_up(self):
        rating = self._rating([4, 4, 5, 4, (1, True)])
        self.assertEqual(rating, "4.3 (4)", f"보이는 리뷰 4·4·5·4 + 숨김 1 → 평균 4.25 → 「4.3 (4)」여야 하는데 「{rating}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_exact_one_decimal_average(self):
        rating = self._rating([5, 4, 4, 4, 4])
        self.assertEqual(rating, "4.2 (5)", f"평균 4.2 → 「4.2 (5)」여야 하는데 「{rating}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_repeating_decimal_average(self):
        rating = self._rating([4, 4, 5])
        self.assertEqual(rating, "4.3 (3)", f"평균 4.333… → 「4.3 (3)」여야 하는데 「{rating}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review(self):
        rating = self._rating([5])
        self.assertEqual(rating, "5.0 (1)", f"리뷰 1개(5점) → 「5.0 (1)」여야 하는데 「{rating}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_reviews(self):
        self.assertEqual(self._rating([]), "리뷰 없음")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_only_hidden_reviews_is_no_review(self):
        rating = self._rating([(1, True)])
        self.assertEqual(rating, "리뷰 없음", f"보이는 리뷰 없음 + 숨김 1 → 「리뷰 없음」이어야 하는데 「{rating}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_each_product_has_its_own_rating(self):
        cake = make_category("케이크", "cake")
        make_product("가 상품", cake, reviews=[5, 5])
        make_product("나 상품", cake, reviews=[1])
        make_product("다 상품", cake)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["가 상품"]["rating"], "5.0 (2)")
        self.assertEqual(rows["나 상품"]["rating"], "1.0 (1)", "다른 상품의 리뷰가 섞였다")
        self.assertEqual(rows["다 상품"]["rating"], "리뷰 없음", "다른 상품의 리뷰가 섞였다")


class R6LinkTest(TestCase):
    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake")
        first = make_product("가 상품", cake, slug="cake-001")
        second = make_product("나 상품", cake, slug="cake-002")
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["가 상품"]["href"], "/products/cake-001/")
        self.assertEqual(rows["나 상품"]["href"], "/products/cake-002/", "상품마다 자기 slug의 주소여야 한다")
        for product in (first, second):
            self.assertEqual(self.client.get(f"/products/{product.slug}/").status_code, 200)
            self.assertContains(self.client.get(f"/products/{product.slug}/"), product.name)


class R7FreshnessTest(TestCase):
    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_is_visible_on_next_request(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("시험 상품", cake, stocks=[(main, 3), (gangnam, 4)])
        before = list_rows(self.client)[0]["stock"]
        self.assertEqual(before, "7개", f"본점 3 + 강남점 4 → 「7개」여야 하는데 「{before}」")
        Stock.objects.filter(store=main, product=product).update(quantity=8)
        after = list_rows(self.client)[0]["stock"]
        self.assertEqual(after, "12개", f"본점을 8로 바꾼 뒤 → 「12개」(8 + 4)여야 하는데 「{after}」")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_is_visible_on_next_request(self):
        cake = make_category("케이크", "cake")
        product = make_product("시험 상품", cake, reviews=[4])
        before = list_rows(self.client)[0]["rating"]
        self.assertEqual(before, "4.0 (1)", f"리뷰 4점 1개 → 「4.0 (1)」여야 하는데 「{before}」")
        Review.objects.create(product=product, rating=2)
        after = list_rows(self.client)[0]["rating"]
        self.assertEqual(after, "3.0 (2)", f"2점 리뷰를 더한 뒤 → 「3.0 (2)」여야 하는데 「{after}」")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_hiding_a_review_is_visible_on_next_request(self):
        cake = make_category("케이크", "cake")
        product = make_product("시험 상품", cake, reviews=[5, 1])
        self.assertEqual(list_rows(self.client)[0]["rating"], "3.0 (2)")
        Review.objects.filter(product=product, rating=1).update(is_hidden=True)
        after = list_rows(self.client)[0]["rating"]
        self.assertEqual(after, "5.0 (1)", f"1점 리뷰를 숨긴 뒤 → 「5.0 (1)」여야 하는데 「{after}」")


class C1CategoryColumnTest(TestCase):
    # 상품 목록의 종류 칸에 상품의 종류 이름이 보인다
    def test_c1_category_name_per_row(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("가 케이크", cake)
        make_product("나 케이크", cake)
        make_product("다 식빵", bread)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["가 케이크"]["category"], "케이크")
        self.assertEqual(rows["나 케이크"]["category"], "케이크")
        self.assertEqual(rows["다 식빵"]["category"], "식빵", "상품마다 자기 종류의 이름이어야 한다")

    # 상품 목록의 종류 칸에 상품의 종류 이름이 보인다
    def test_c1_category_name_with_category_filter(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("가 케이크", cake)
        make_product("다 식빵", bread)
        rows = list_rows(self.client, "/products/?category=bread")
        self.assertEqual([(r["name"], r["category"]) for r in rows], [("다 식빵", "식빵")])


class C2DetailRatingTest(TestCase):
    # 상품 상세의 리뷰 머리글에 별점이 보인다
    def test_c2_detail_rating_excludes_hidden_and_matches_list(self):
        cake = make_category("케이크", "cake")
        product = make_product("시험 상품", cake, reviews=[4, 4, 5, 4, (1, True)])
        detail = detail_rating(self.client, product)
        self.assertEqual(detail, "4.3 (4)", f"상세: 보이는 리뷰 4·4·5·4 + 숨김 1 → 「4.3 (4)」여야 하는데 「{detail}」")
        self.assertEqual(list_rows(self.client)[0]["rating"], detail, "목록과 상세의 별점이 다르다")

    # 상품 상세의 리뷰 머리글에 별점이 보인다
    def test_c2_detail_rating_no_reviews(self):
        cake = make_category("케이크", "cake")
        plain = make_product("리뷰 없는 상품", cake)
        hidden_only = make_product("숨김만 있는 상품", cake, reviews=[(2, True)])
        self.assertEqual(detail_rating(self.client, plain), "리뷰 없음")
        self.assertEqual(detail_rating(self.client, hidden_only), "리뷰 없음")

    # 상품 상세의 리뷰 머리글에 별점이 보인다
    def test_c2_detail_rating_each_product_has_its_own(self):
        cake = make_category("케이크", "cake")
        good = make_product("가 상품", cake, reviews=[5, 5])
        bad = make_product("나 상품", cake, reviews=[1])
        self.assertEqual(detail_rating(self.client, good), "5.0 (2)")
        self.assertEqual(detail_rating(self.client, bad), "1.0 (1)", "다른 상품의 리뷰가 섞였다")

    # 상품 상세의 리뷰 머리글에 별점이 보인다
    def test_c2_detail_rating_changes_on_next_request(self):
        cake = make_category("케이크", "cake")
        product = make_product("시험 상품", cake, reviews=[4])
        self.assertEqual(detail_rating(self.client, product), "4.0 (1)")
        Review.objects.create(product=product, rating=2)
        self.assertEqual(detail_rating(self.client, product), "3.0 (2)")
