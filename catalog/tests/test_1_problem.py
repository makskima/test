"""문제 1 재현 테스트 — 상품 목록을 여는 쿼리 수가 상품 수와 함께 늘어난다.

고치기 전에는 실패하는 것이 맞고, 고친 뒤에는 통과해야 한다.
번호(G1)는 harness/CONTRACT-1.md 「재현 테스트」 표의 번호다.
"""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store
from catalog.tests.pages import read_rows

LIMIT = 8  # 검증 기준 G1: 상품 수와 무관하게 이 수 이하


def open_list(client):
    """/products/를 한 번 열 때의 (표의 행 수, 쿼리 수)."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get("/products/")
    return len(read_rows(response.content)), len(captured.captured_queries)


class G1QueryCountTest(TestCase):
    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow_with_products(self):
        category = make_category("대량", "bulk", display_order=1)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category, stores)
        rows_small, queries_small = open_list(self.client)
        make_products(20, category, stores)
        rows_large, queries_large = open_list(self.client)
        self.assertEqual((rows_small, rows_large), (5, 25), f"목록 줄 수가 상품 수와 다르다: 5개 → {rows_small}줄, 25개 → {rows_large}줄")
        growth = queries_large - queries_small
        self.assertEqual(
            growth, 0,
            f"상품 5개 → 쿼리 {queries_small}개, 상품 25개 → 쿼리 {queries_large}개({growth}개 증가)",
        )
        self.assertLessEqual(queries_large, LIMIT, f"상품 25개 → 쿼리 {queries_large}개(기준 {LIMIT}개 이하)")
