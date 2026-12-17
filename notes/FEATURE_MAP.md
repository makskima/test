# 기능 · 코드 · 테스트 매핑

파일을 고쳤을 때 영향 범위의 테스트만 골라 돌리기 위한 표다. 선별 · 유지 규칙은 `CLAUDE.md` 「공통 규칙」, ID 규칙은 「이름 규칙」의 「ID 규칙」이다. 이 파일은 담당 서브에이전트가 직접 쓰지 않고 메인 대화가 두 담당의 보고를 받아 한 번에 적는다. `catalog/tests/test_2_ids.py` · `reservations/tests/test_3_ids.py`가 이 파일의 ID 형식 · 중복 · 테스트 주석과의 어긋남을 검사한다.

## 읽는 법

- 한 행 = 기능 하나. 열은 `기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호`다. 검증 기준 번호는 `harness/CONTRACT-N.md`의 번호이고, 없으면 `-`다.
- 코드 칸: 그 기능의 값을 계산하거나 그리는 파일과 함수. 모든 화면이 실행하는 파일이면 「공용」을 붙인다. 코드 칸 항목은 ` · `로 잇는다.
- 테스트 칸: `테스트 ID → 테스트 함수 이름`을 한 줄에 하나씩 `<br>`로 잇는다. 아직 테스트를 만들기 전인 기능은 비워 둔다(ID 검사는 빈 칸을 건너뛴다).
- 한 행의 테스트는 기능 이름 그대로 `manage.py test <모듈> -k <이름 앞부분>`으로 돌린다(예: `-k test_r1_`). 이름 앞부분은 검증 기준 번호다.

## 공용 코드 — 모든 화면이 실행한다 (바뀌면 전부 돌린다)

| 코드 | 이유 |
|---|---|
| bakery/settings.py · bakery/urls.py | 모든 요청의 설정 · 주소 |
| bakery/diagnostics.py | 모든 요청이 지나는 미들웨어(「디버그」 줄) |
| templates/base.html · templates/partials/header_extra.html · templates/partials/nav_extra.html | 모든 화면의 뼈대 · 머리글 · 메뉴 |
| catalog/context_processors.py:member | 모든 템플릿에 회원 등급 값을 넣는다 |

## 문제 1 — 상품 목록 (catalog)

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list | T-CATALOG-001-FUNC-001 → test_r1_inactive_product_is_hidden<br>T-CATALOG-001-FUNC-002 → test_r1_three_active_one_inactive<br>T-CATALOG-001-FUNC-003 → test_r1_only_inactive_shows_empty_message<br>T-CATALOG-001-FUNC-004 → test_r1_category_filter_hides_inactive_too | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name<br>T-CATALOG-002-FUNC-002 → test_r2_category_order_beats_name_order<br>T-CATALOG-002-FUNC-003 → test_r2_checklist_example_bread_first<br>T-CATALOG-002-FUNC-004 → test_r2_category_filter_keeps_name_order | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names · templates/catalog/product_list.html | T-CATALOG-003-FUNC-001 → test_r3_five_ingredients<br>T-CATALOG-003-FUNC-002 → test_r3_four_ingredients<br>T-CATALOG-003-FUNC-003 → test_r3_three_ingredients_have_no_suffix<br>T-CATALOG-003-FUNC-004 → test_r3_ingredients_sorted_regardless_of_insert_order<br>T-CATALOG-003-FUNC-005 → test_r3_each_product_has_its_own_ingredients | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total · templates/catalog/product_list.html | T-CATALOG-004-FUNC-001 → test_r4_sum_of_open_stores_only<br>T-CATALOG-004-FUNC-002 → test_r4_only_closed_store_stock_is_soldout<br>T-CATALOG-004-FUNC-003 → test_r4_no_stock_rows_is_soldout<br>T-CATALOG-004-FUNC-004 → test_r4_one_item_is_not_soldout<br>T-CATALOG-004-FUNC-005 → test_r4_each_product_has_its_own_stock | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | catalog/models.py:Product.rating_summary · templates/catalog/product_list.html | T-CATALOG-005-FUNC-001 → test_r5_hidden_review_excluded_and_half_rounds_up<br>T-CATALOG-005-FUNC-002 → test_r5_exact_one_decimal_average<br>T-CATALOG-005-FUNC-003 → test_r5_repeating_decimal_average<br>T-CATALOG-005-FUNC-004 → test_r5_single_review<br>T-CATALOG-005-FUNC-005 → test_r5_no_reviews<br>T-CATALOG-005-FUNC-006 → test_r5_only_hidden_reviews_is_no_review<br>T-CATALOG-005-FUNC-007 → test_r5_each_product_has_its_own_rating | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html · catalog/urls.py · catalog/shop_views.py:product_detail | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list · catalog/models.py | T-CATALOG-007-FUNC-001 → test_r7_stock_change_is_visible_on_next_request<br>T-CATALOG-007-FUNC-002 → test_r7_review_change_is_visible_on_next_request<br>T-CATALOG-007-FUNC-003 → test_r7_hiding_a_review_is_visible_on_next_request | R7 |
| F-CATALOG-008 | 상품 목록의 종류 칸에 상품의 종류 이름이 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-008-FUNC-001 → test_c1_category_name_per_row<br>T-CATALOG-008-FUNC-002 → test_c1_category_name_with_category_filter | C1 |
| F-CATALOG-009 | 상품 상세의 리뷰 머리글에 별점이 보인다 | catalog/models.py:Product.rating_summary · templates/catalog/product_detail.html · catalog/shop_views.py:product_detail | T-CATALOG-009-FUNC-001 → test_c2_detail_rating_excludes_hidden_and_matches_list<br>T-CATALOG-009-FUNC-002 → test_c2_detail_rating_no_reviews<br>T-CATALOG-009-FUNC-003 → test_c2_detail_rating_each_product_has_its_own<br>T-CATALOG-009-FUNC-004 → test_c2_detail_rating_changes_on_next_request | C2 |
| F-CATALOG-010 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list · catalog/models.py | T-CATALOG-010-REG-001 → test_g1_query_count_does_not_grow_with_products | G1 |
| F-COMMON-001 | 홈 · 상품 목록 · 종류별 목록 · 상품 상세 화면이 열린다 | 공용: bakery/urls.py · templates/base.html · catalog/context_processors.py:member · catalog/views.py:home · catalog/views.py:product_list · catalog/shop_views.py:product_detail | T-COMMON-001-FUNC-001 → test_pages_open | - |

## 문제 2 — 골드 회원 금액 (catalog)

원인 분석(`notes/analysis-2.md`)으로 채웠다. 코드 칸의 「(신규 · 수정 뒤)」는 방법 A로 만들 `catalog/pricing.py`다(아직 없다). 테스트 칸은 테스트 담당의 보고(`catalog/tests/test_2_*.py`의 주석 끝 ID)로 채웠다. 번호 순서는 「지킬 기능」 표(P1~P7) 다음 「재현 테스트」 표(C1 · G1 · G2)다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/pricing.py:member_price(신규 · 수정 뒤) · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/templatetags/member.py:member_price · templates/catalog/product_list.html | T-PRICING-001-FUNC-001 → test_p1_list_shows_list_price<br>T-PRICING-001-FUNC-002 → test_p1_detail_shows_list_price_without_banner<br>T-PRICING-001-FUNC-003 → test_p1_cart_shows_list_price<br>T-PRICING-001-FUNC-004 → test_p1_order_shows_list_price | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/pricing.py:member_price(신규 · 수정 뒤) · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/templatetags/member.py:member_price · templates/catalog/product_list.html | T-PRICING-002-FUNC-001 → test_p2_list_price_is_floored<br>T-PRICING-002-FUNC-002 → test_p2_detail_price_is_floored<br>T-PRICING-002-FUNC-003 → test_p2_cart_unit_is_floored<br>T-PRICING-002-FUNC-004 → test_p2_order_unit_is_floored | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/cart.html · templates/catalog/order_complete.html · catalog/pricing.py:member_price(신규 · 수정 뒤) | T-PRICING-003-FUNC-001 → test_p3_cart_line_is_unit_times_quantity_and_total_is_sum<br>T-PRICING-003-FUNC-002 → test_p3_order_line_and_total | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | 공용: templates/partials/header_extra.html · 공용: catalog/context_processors.py:member · 공용: templates/base.html · catalog/pricing.py:discount_rate(신규 · 수정 뒤) · reservations/views.py:reservation_new(예약 화면의 배너를 읽는 테스트) · templates/reservations/new.html · templates/reservations/done.html | T-PRICING-004-FUNC-001 → test_p4_banner_on_home<br>T-PRICING-004-FUNC-002 → test_p4_banner_on_list<br>T-PRICING-004-FUNC-003 → test_p4_banner_on_detail<br>T-PRICING-004-FUNC-004 → test_p4_banner_on_cart<br>T-PRICING-004-FUNC-005 → test_p4_banner_on_order_complete<br>T-PRICING-004-FUNC-006 → test_p4_banner_on_reservation_new<br>T-PRICING-004-FUNC-007 → test_p4_banner_on_reservation_done | P4 |
| F-PRICING-005 | 머리글의 회원 등급 선택으로 등급이 바뀌고 모든 화면이 따른다 | catalog/shop_views.py:set_tier · catalog/urls.py · 공용: templates/partials/header_extra.html · 공용: catalog/context_processors.py:member | T-PRICING-005-FUNC-001 → test_p5_tier_select_on_list<br>T-PRICING-005-FUNC-002 → test_p5_tier_select_on_cart | P5 |
| F-PRICING-006 | 주문하면 주문과 주문 줄이 저장되고 장바구니가 비워진다 | catalog/shop_views.py:order_create · catalog/shop_views.py:cart_add · catalog/shop_views.py:order_complete · catalog/models.py:Order · catalog/models.py:OrderLine · templates/catalog/cart.html · templates/catalog/order_complete.html · catalog/pricing.py:member_price(신규 · 수정 뒤) | T-PRICING-006-FUNC-001 → test_p6_order_and_lines_saved<br>T-PRICING-006-FUNC-002 → test_p6_cart_is_emptied_after_order | P6 |
| F-PRICING-007 | 일반 등급에서는 목록의 회원가 칸과 상세의 회원가가 보이지 않는다 | 공용: catalog/context_processors.py:member · catalog/shop_views.py:product_detail · templates/catalog/product_list.html · templates/catalog/product_detail.html | T-PRICING-007-FUNC-001 → test_p7_member_price_column_on_list<br>T-PRICING-007-FUNC-002 → test_p7_member_price_on_detail | P7 |
| F-PRICING-008 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/shop_views.py:product_detail · catalog/pricing.py:member_price(신규 · 수정 뒤) | T-PRICING-008-REG-001 → test_c1_cart_unit_equals_detail_price<br>T-PRICING-008-REG-002 → test_c1_cart_total_equals_order_total | C1 |
| F-PRICING-009 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | catalog/pricing.py:discount_rate · catalog/pricing.py:member_price(신규 · 수정 뒤) · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/templatetags/member.py:member_price · 공용: catalog/context_processors.py:member · 공용: templates/partials/header_extra.html | T-PRICING-009-REG-001 → test_g1_all_five_screens_follow_15_percent | G1 |
| F-PRICING-010 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | catalog/pricing.py(신규 · 수정 뒤) · catalog/shop_views.py · catalog/templatetags/member.py · 공용: catalog/context_processors.py · 공용: templates/partials/header_extra.html(검사는 catalog/*.py · templates/*.html 전체를 훑는다) | T-PRICING-010-REG-001 → test_g2_one_setting_read_and_no_hardcoded_number | G2 |

## 문제 3 — 픽업 예약 (reservations)

원인 분석(`notes/analysis-3.md`)으로 채웠다. 테스트 칸은 테스트 담당의 보고(`reservations/tests/test_3_*.py`의 주석 끝 ID)로 채웠다. 번호 순서는 「지킬 기능」 표(OK ~ ST1) 다음 「재현 테스트」 표(C1 ~ C4)다. 코드 칸에 공용 파일은 없다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new · reservations/models.py:Reservation · reservations/models.py:Notification · templates/reservations/done.html | T-PICKUP-001-FUNC-001 → test_ok_accepted_saves_one_reservation_and_one_notification | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_hours_until_30_minutes_before_closing | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_after_now | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new · reservations/models.py:DailyCapacity | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_limit_is_rejected_with_remaining | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new | T-PICKUP-007-FUNC-001 → test_prio_only_the_highest_priority_message_is_shown | PRIO |
| F-PICKUP-008 | 휴무가 아닌 화~토요일 픽업은 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting | T-PICKUP-008-FUNC-001 → test_w1_tuesday_to_saturday_are_accepted | W1 |
| F-PICKUP-009 | 휴무 요일이 다른 매장(판교점 화 · 일산점 수)도 휴무가 아닌 요일은 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting | T-PICKUP-009-FUNC-001 → test_m1_other_stores_accept_their_open_days | M1 |
| F-PICKUP-010 | 하루 합계가 한도와 같으면 받고, 다른 날 · 다른 매장 · 다른 상품의 예약은 세지 않는다 | reservations/views.py:reservation_new · reservations/models.py:Reservation · reservations/models.py:DailyCapacity | T-PICKUP-010-FUNC-001 → test_l1_daily_total_equal_to_limit_is_accepted_and_others_are_not_counted | L1 |
| F-PICKUP-011 | 「예약 현황」 표는 날짜 · 매장 · 상품별 예약 합계와 하루 한도를 보여 주고, 합계가 한도를 넘는 줄만 「한도 초과」로 표시한다 | reservations/status.py:daily_status · templates/reservations/_status.html · reservations/views.py:reservation_new(표를 붙이는 곳) | T-PICKUP-011-FUNC-001 → test_st1_status_table_shows_totals_limits_and_flags_only_over_limit | ST1 |
| F-PICKUP-012 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting | T-PICKUP-012-REG-001 → test_c1_closed_weekday_is_rejected_and_other_days_are_accepted | C1 |
| F-PICKUP-013 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new · reservations/models.py:Reservation · reservations/models.py:DailyCapacity | T-PICKUP-013-REG-001 → test_c2_daily_limit_counts_all_times_of_the_day | C2 |
| F-PICKUP-014 | 휴무 요일이 다른 매장(판교점 화 · 일산점 수)은 그 매장의 휴무 요일에 거절한다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting | T-PICKUP-014-REG-001 → test_c3_other_stores_are_closed_on_their_own_weekday | C3 |
| F-PICKUP-015 | 휴무 안내는 영업시간 · 2시간 · 한도 안내보다 먼저 보인다 | reservations/views.py:reservation_new | T-PICKUP-015-REG-001 → test_c4_closed_day_message_comes_before_hours_lead_time_and_limit | C4 |

## 알아 둘 것

- 문제 1 테스트는 베이스라인 뒤로 고치지 않으므로 테스트 주석에 ID를 달지 않았다. 문제 1의 ID는 이 매핑에만 있고, ID 검사는 매핑의 테스트 이름이 실제 테스트 함수로 있는지만 본다.
- F-CATALOG-010(G1)은 「재현 테스트」 표에 있어 TYPE을 REG로 했다. 쿼리 수를 재지만 통과 조건이 있는 테스트라서 PERF(측정)로 보지 않았다.
- 문제 1에는 PRICING 기능이 없어 문제 2의 PRICING 번호를 001부터 매겼다. 문제 1에 PRICING 기능이 나중에 생기면 011부터 잇는다(지운 ID는 다시 쓰지 않는다).
- F-PRICING-004의 코드 칸에는 픽업 예약 화면 파일(`reservations/views.py` · `templates/reservations/*.html`)을 더했다. 배너 테스트가 예약 화면의 머리글을 읽으므로, 문제 3 수정이 그 화면을 바꿀 때도 이 기능의 테스트가 먼저 돈다.
- F-COMMON-001은 검증 기준 표에는 없고 기존 `test_smoke.py`가 지킨다. 모든 화면이 쓰는 코드를 실행하므로 「공용」이다.
