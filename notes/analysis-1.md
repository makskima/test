# 문제 1 원인 분석 — 상품 목록이 상품 수에 비례해 느려진다

고치지 않고 원인까지만 찾았다. 코드는 요청 주소 → 뷰 → 템플릿 → 모델 순서로 읽었다. 쿼리 수는 코드에서 계산해 `harness/CONTRACT-1.md` 「재현」 표의 측정값과 맞춰 보았다.

## 1. 요청이 지나가는 길

| 순서 | 파일:줄 | 하는 일 |
|---|---|---|
| 주소 | `catalog/urls.py:9` | `products/` → `views.product_list` |
| 뷰 | `catalog/views.py:29` | `Product.objects.filter(is_active=True).order_by("category__display_order", "name")` — 지연 쿼리셋 하나(R1 · R2) |
| 뷰 | `catalog/views.py:31-34` | `?category=`가 있으면 `get_object_or_404(Category, …)` 1회 + `.filter(category=selected)` |
| 뷰 | `catalog/views.py:37` | `category_nav()` — 종류 필터용 집계 쿼리 1회 |
| 템플릿 | `templates/catalog/product_list.html:5` | `{{ products|length }}`가 쿼리셋을 한 번 읽어 온다(상품 쿼리 1회). 이 결과는 아래 반복문이 다시 쓴다 |
| 템플릿 | `templates/catalog/product_list.html:17-28` | 상품마다 한 줄. 줄 안에서 아래 표의 값을 꺼낸다 |
| 모델 | `catalog/models.py:51-72` | 줄 안에서 부르는 속성(property)이 각자 DB를 다시 묻는다 |

## 2. 왜 느린가 — 상품 한 줄마다 쿼리 5개

상품 쿼리셋에는 `select_related` · `prefetch_related`가 없다(`catalog/views.py:29`). 그래서 줄마다 관련 데이터를 따로 가져온다(N+1).

| 줄 안의 칸 | 템플릿 | 모델 | 쿼리 수 |
|---|---|---|---|
| 종류 | `product_list.html:20` `product.category.name` | `Product.category` 외래키를 처음 읽을 때 `SELECT … FROM catalog_category` | 1 |
| 주요 재료 | `product_list.html:23` `product.ingredient_names` | `models.py:54` `self.ingredients.order_by("name")` — 호출마다 새 쿼리 | 1 |
| 재고 | `product_list.html:24` `product.stock_total` (`{% with %}`로 한 번만 부름) | `models.py:62` `self.stocks.filter(store__is_open=True).aggregate(...)` | 1 |
| 별점 | `product_list.html:27` `product.rating_summary`를 **두 번** 씀 — `{% if … == '리뷰 없음' %}`와 `{{ … }}` | `models.py:68` `self.reviews.filter(is_hidden=False).aggregate(...)` — 호출마다 새 쿼리 | 2 |
| 합계 | | | **5** |

줄 밖의 쿼리는 상품 수와 상관없다.

| 쿼리 | 근거 | 전체 `/products/` | `?category=` 있음 |
|---|---|---|---|
| 상품 목록 | `views.py:29` · `product_list.html:5` | 1 | 1 |
| 종류 필터 | `views.py:37` (`category_nav`) | 1 | 1 |
| 고른 종류 찾기 | `views.py:33` | 0 | 1 |
| 합계 | | 2 | 3 |

세션은 `SESSION_ENGINE = signed_cookies`(`bakery/settings.py:31`)라서 DB를 쓰지 않는다. 회원 등급 칸(`show_member_price`)은 일반 등급이면 나오지 않으므로 이번 측정에 들어 있지 않다.

### 계산한 쿼리 수와 잰 숫자

공식: **쿼리 수 = 상품 수 × 5 + 줄 밖 쿼리 수**

| 화면 | 상품 수 | 계산 | 계산한 값 | 잰 값 (`harness\results\1\measure-repro.json`) | 맞나 |
|---|---|---|---|---|---|
| 케이크 `?category=cake` | 20 | 20 × 5 + 3 | 103 | 103 | 맞다 |
| 식빵·하드빵 `?category=bread` | 120 | 120 × 5 + 3 | 603 | 603 | 맞다 |
| 전체 `/products/` | 600 | 600 × 5 + 2 | 3,002 | 3,002 | 맞다 |

세 값이 모두 맞고 「쿼리 ÷ 상품」이 5.15 → 5.03 → 5.00으로 5에 가까워지므로 원인으로 본다. 시간(126.4ms → 697.4ms → 4,012.2ms)이 상품 수와 함께 늘어나는 것도 같은 설명이다(시간은 참고값).

## 3. 어떻게 고칠까 — 두 방법

| | 방법 A: 한꺼번에 미리 읽고(prefetch), 속성이 그 결과를 쓴다 | 방법 B: DB에서 계산해 칸마다 주석(annotate)으로 가져온다 |
|---|---|---|
| 내용 | 뷰에서 `select_related("category")` + 재료 · 재고(+매장) · 리뷰를 `prefetch_related`로 한 번씩 읽는다. 모델 속성 세 개는 `.order_by` · `.filter` · `.aggregate`(DB를 다시 묻는 호출) 대신 `.all()`로 읽은 결과를 파이썬에서 정렬 · 합산한다 | 재고 합계 · 별점 합계 · 리뷰 수를 `Subquery`로 계산해 쿼리셋에 붙이고, 재료만 `prefetch_related` |
| 바꾸는 파일 | `catalog/views.py` · `catalog/models.py` (2개) | `catalog/views.py` · `catalog/models.py` · `templates/catalog/product_list.html` (3개) |
| 쿼리 수 | 상품 수와 무관하게 5개(상품+종류 1, 재료 1, 재고 1, 리뷰 1, 종류 필터 1). 종류를 고르면 6개 — 계산한 값이다. 실행해 확인하지는 않았다 | 상품 수와 무관하게 3~4개 |
| 화면 값 | 속성의 계산식을 그대로 둔다. 파이썬에서 정렬 · 합산 · 반올림(`ROUND_HALF_UP`)만 한다 | 칸의 값이 템플릿 · 속성 밖의 새 이름이 되어 반올림 · 「리뷰 없음」 · 「외 N개」를 다시 써야 한다 |
| 위험 | 속성이 prefetch 없이 불리면(예: 다른 화면) 줄마다 쿼리가 다시 난다. 지금은 `stock_total` · `ingredient_names`를 목록만 쓰고, `rating_summary`는 상세도 쓴다 | 재고 · 리뷰 두 집계를 한 번에 조인하면 행이 곱해져 값이 틀린다(그래서 `Subquery`가 필요하다). 같은 이름의 속성과 주석 이름이 부딪힌다 |

### 추천: 방법 A

- 화면에 보이는 값을 만드는 식(R3 · R4 · R5)을 속성 안에 그대로 둔 채 읽어 오는 방법만 바꾸므로 값이 바뀔 여지가 적다.
- 바꾸는 파일이 2개로 적고, 템플릿은 그대로다(`product_list.html`의 `product.rating_summary` 두 번 부름도 미리 읽은 결과로 읽으니 쿼리가 늘지 않는다).
- 제약을 지킨다: 페이지를 나누지 않는다(제약 1). 요청 하나 안에서만 미리 읽고 요청이 끝나면 버리므로 저장해 두었다 보여 주는 것이 아니다(제약 2, R7).

방법 A를 쓸 때 지킬 것:

1. 속성은 **미리 읽은 결과가 있을 때도 없을 때도** 같은 값을 내야 한다. 상품 상세(`templates/catalog/product_detail.html:21`)가 `rating_summary`를 미리 읽은 결과 없이 부른다.
2. 숨김 리뷰(`is_hidden=True`)는 **속성 안에서** 뺀다. 미리 읽을 때만 빼면 상세에서 숨김 리뷰가 평균에 들어간다(R5).
3. 재고는 매장이 영업 중인지(`store.is_open`)를 읽을 때 매장도 함께 읽어야 한다(`Prefetch`에 `select_related("store")`). 안 그러면 재고 한 줄마다 매장 쿼리가 다시 난다(R4).
4. 재료 이름 정렬은 DB의 `order_by("name")`과 같은 가나다순이어야 한다(R3). 한글은 코드 값 순서가 DB의 비교와 같지만, 테스트로 확인한다.
5. 평균은 `Decimal` + `ROUND_HALF_UP`을 그대로 쓴다. `round()`를 쓰면 4.25가 4.2가 된다(`docs/rules-1.md` 용어 · 참고).

## 4. 어디까지 영향이 가나

### 수정 파일 · 건드리지 않을 파일

| 구분 | 파일 | 이유 |
|---|---|---|
| 수정 | `catalog/views.py` | `product_list`의 쿼리셋에 미리 읽기를 더한다(`:29`) |
| 수정 | `catalog/models.py` | `Product.ingredient_names` · `stock_total` · `rating_summary`(`:51-72`)가 미리 읽은 결과를 쓰게 한다 |
| 건드리지 않음 | `templates/catalog/product_list.html` | 칸 · 순서 · 문구가 그대로다. 방법 A는 템플릿을 고치지 않는다 |
| 건드리지 않음 | `catalog/shop_views.py` · `templates/catalog/product_detail.html` | 상세는 자기 쿼리로 재고 · 리뷰 목록을 읽는다(`shop_views.py:23-26`). 단 별점 머리글은 모델 속성을 쓴다(아래) |
| 건드리지 않음 | `catalog/views.py`의 `category_nav` · `home` | 종류 필터는 이미 쿼리 1회다. 홈과 같이 쓴다 |
| 건드리지 않음 | `reservations/` · `bakery/` · `catalog/seeding.py` · `bakery/diagnostics.py` · `harness/` · `catalog/tests/factories.py` 등 | 다른 문제와 제공 도구 |

### 함께 영향받는 화면

바꿀 코드를 쓰는 곳을 검색한 결과(`stock_total` · `ingredient_names` · `rating_summary` · `product_list`)다.

| 바꿀 코드 | 쓰는 곳 | 화면 |
|---|---|---|
| `views.product_list` | `catalog/urls.py:9`. 링크: `templates/base.html:54` · `templates/catalog/home.html:11,13` · `templates/catalog/order_complete.html:20` · `templates/catalog/product_detail.html:5` | 상품 목록 `/products/` · `?category=` (홈의 종류 링크와 상세의 「← 목록」 링크가 같은 화면으로 온다) |
| `Product.ingredient_names` | `templates/catalog/product_list.html:23`만 | 상품 목록의 「주요 재료」 칸 |
| `Product.stock_total` | `templates/catalog/product_list.html:24`만 | 상품 목록의 「재고(영업 매장)」 칸 |
| `Product.rating_summary` | `templates/catalog/product_list.html:27`(두 번) · **`templates/catalog/product_detail.html:21`** | 상품 목록의 「평균 별점(리뷰 수)」 칸 · **상품 상세의 리뷰 머리글 별점** |

- `reservations/views.py:21`의 상품 쿼리는 자기 `select_related("category")`를 쓰고 위 세 속성을 쓰지 않는다. 영향 없다.
- 상품 상세에서 `rating_summary`가 바뀌면 같은 별점이 목록과 상세에서 다르게 나올 수 있다. 하네스의 「표 해시」가 상세 별점(케이크 20개)을 목록과 같이 비교하는 이유다(`harness/problems/p1_product_list.py` 안내).

### 지킬 기능 — 테스트로 지킬 목록

`harness/CONTRACT-1.md` 「지킬 기능」 표의 번호와 맞춘다.

| 번호 | 기능 | 이번 수정과의 관계 |
|---|---|---|
| R1 | 판매 중인 상품만 목록에 보인다 | 같은 쿼리셋 줄을 고친다(`views.py:29`) ★ |
| R2 | 종류 순서 · 상품명 가나다순 | 같은 쿼리셋 줄(정렬을 건드리지 않는다는 것을 확인) ★ |
| R3 | 주요 재료 3개까지, 「외 N개」 | `ingredient_names`를 바꾼다 ★ |
| R4 | 영업 매장 재고만 더한다, 0이면 「품절」 | `stock_total`을 바꾼다 ★ |
| R5 | 숨김 리뷰를 뺀 평균 · 리뷰 수, 없으면 「리뷰 없음」 | `rating_summary`를 바꾼다 ★ |
| R6 | 상품명 링크 → 상세 | 템플릿을 안 바꾼다. 줄이 만들어지는지는 같이 본다 |
| R7 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | 미리 읽기가 요청 안에서만 쓰이는지 확인한다(제약 2) ★ |
| 새 기능 | **상품 상세의 리뷰 머리글 별점** | `rating_summary`를 상세도 쓴다. `notes/keep-1.md`에 없다 |
| 새 기능 | 상품 목록의 「종류」 칸(상품마다 종류 이름) | `select_related`로 읽는 방법이 바뀐다. `notes/keep-1.md`에 없다 |
| 재현 G1 | 상품 5개 → 25개일 때 쿼리 수가 같고 8개 이하 | 고쳐서 통과시킬 목표 |

`notes/keep-1.md`에는 아직 예시 한 줄뿐이다. **상품 상세의 별점**과 **목록의 종류 칸**은 체크리스트에도 검증 기준 「지킬 기능」 표에도 없으므로, 같은 요령으로 적어 테스트로 지켜야 한다.

### 한 줄 요약

파일 2개(`catalog/views.py` · `catalog/models.py`)를 바꾸면 상품 목록의 재료 · 재고 · 별점 · 종류 칸과, 같은 `rating_summary`를 쓰는 상품 상세의 별점 머리글이 영향을 받는다.

## 4-1. 왜 이 두 파일인가 — 검색한 결과

검색어 두 묶음으로 찾았다: ① 바꿀 속성 `stock_total|ingredient_names|rating_summary`, ② 상품 쿼리와 목록 뷰 `product_list` · `Product.objects` · `.ingredients` · `.stocks` · `.reviews`(`catalog` · `reservations` · `bakery` · `templates`).

| 검색 | 결과 | 뜻 |
|---|---|---|
| ① 속성 정의 | `catalog/models.py:52,60,66`뿐 | 속성을 고칠 곳은 `models.py` 하나다 |
| ① 속성을 쓰는 곳 | `templates/catalog/product_list.html:23`(재료) · `:24`(재고) · `:27`(별점 두 번), `templates/catalog/product_detail.html:21`(별점) | `.py`에서 부르는 곳은 없다. 재료 · 재고는 목록만, 별점은 목록과 상세가 쓴다 |
| ② 속성 안의 쿼리 | `catalog/models.py:54` `self.ingredients.order_by("name")` · `:62` `self.stocks.filter(store__is_open=True).aggregate(…)` · `:68` `self.reviews.filter(is_hidden=False).aggregate(…)` | 호출마다 새 쿼리가 나간다. 뷰에서 미리 읽어도 `.order_by` · `.filter` · `.aggregate`는 그 결과를 쓰지 못한다 → **속성을 고쳐야 쿼리가 준다** |
| ② 목록 뷰 연결 | `catalog/urls.py:9`(`views.product_list`)뿐. 나머지 `product_list`는 `{% url %}` 링크: `templates/base.html:54` · `templates/catalog/home.html:11,13` · `order_complete.html:20` · `product_detail.html:5` · `product_list.html:7,9` | 목록 화면을 만드는 뷰는 하나다 |
| ② 목록의 상품 쿼리 | `catalog/views.py:29` 한 줄 | 미리 읽기를 넣을 곳이다 → **뷰를 고쳐야 미리 읽는다** |
| ② 그 밖의 상품 쿼리 | `catalog/views.py:18`(홈의 개수) · `catalog/shop_views.py:62,82`(장바구니 · 주문 `in_bulk`) · `reservations/views.py:21`(자기 `select_related("category")`) · `:32` | ①의 세 속성을 쓰지 않는다. 건드리지 않는다 |
| ② 상세의 재료 · 재고 · 리뷰 | `catalog/shop_views.py:24-26`의 자기 쿼리 | 모델 속성을 쓰지 않는다. 건드리지 않는다 |

결론:

- `catalog/models.py` — 쿼리를 내는 속성 세 개가 여기 있다. 여기를 안 고치면 뷰에서 미리 읽어도 쿼리가 줄지 않는다.
- `catalog/views.py` — 목록의 상품 쿼리셋을 만드는 곳이 여기 한 줄이다. 여기를 안 고치면 미리 읽는 곳이 없어 줄마다 `.all()`이 새 쿼리를 낸다(종류 이름도 `select_related`가 없어 줄마다 1개).
- `templates/catalog/product_list.html` — 속성을 부르기만 하고 쿼리를 만들지 않는다. 안 고쳐도 된다.
- 파일 하나로 줄이려고 `Product`의 기본 매니저에 미리 읽기를 넣으면 위 「그 밖의 상품 쿼리」 5곳이 모두 영향을 받는다. 그래서 뷰에서 미리 읽는다.

## 5. 확인하지 못한 것 (추측)

- 방법 A를 적용한 뒤의 쿼리 수(5개 · 종류 선택 시 6개)는 코드에서 센 값이다. 실행해서 확인하지 않았다(고치지 않는 단계).
- 한글 정렬이 DB 정렬과 파이썬 정렬에서 같은지는 SQLite의 기본 비교(바이트 순서)로 같다고 보지만 확인하지 않았다. 테스트 데이터에 한글 재료를 넣어 확인한다.
- 미리 읽기가 600개 상품의 재고 · 리뷰를 `IN (…)`으로 읽는다. 현재 데이터(상품 615 · 재고 2,792 · 리뷰 2,093)에서는 문제없을 것으로 보지만 더 큰 데이터는 확인하지 않았다.
