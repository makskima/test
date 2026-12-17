# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

고치지 않고 원인까지만 찾았다. 앞서 한 분석(이 파일의 이전 판 · CONTRACT-2.md 추천안)을 믿지 않고, 코드를 요청 주소 → 뷰 → 템플릿 순서로 다시 열어 근거(파일:줄)를 새로 확인했다. 앞 분석과 달라진 점은 없다(같은 줄 번호, 같은 결론). 맞다고 볼 값은 `docs/rules-2.md` P1~P4다. 잰 값은 `harness/results/2/measure-repro.json`(골드 · 호두 깜빠뉴 4,350원 · 2개)이다. 측정 명령은 다시 돌리지 않았다(문제 3 담당과 `db.sqlite3` 공유). 수정 방법은 사람이 방법 A로 확정했다. (담당 서브에이전트가 보고로 낸 본문을 메인 대화가 옮겨 적었다.)

## 1. 요청이 지나가는 길

| 화면 | 주소 → 뷰 | 금액을 만드는 곳 | 파일:줄 |
|---|---|---|---|
| 목록 | `catalog/urls.py:9` → `views.product_list` | 템플릿 필터 `member_price` | `templates/catalog/product_list.html:22` → `catalog/templatetags/member.py:14-18` |
| 상세 | `catalog/urls.py:10` → `shop_views.product_detail` | 뷰 안의 식 | `catalog/shop_views.py:16-19` → `product_detail.html:9` |
| 장바구니 | `catalog/urls.py:12` → `shop_views.cart_view` | 뷰 안의 식 | `catalog/shop_views.py:68-73` → `cart.html:13,15,20` |
| 주문 완료 | `catalog/urls.py:15-16` → `shop_views.order_create`(저장) → `order_complete` | 뷰 안의 식 → 저장한 값을 읽는다 | `catalog/shop_views.py:91-99` → `order_complete.html:12,14,19` |
| 헤더 배너 | `templates/base.html:57` 포함 → `partials/header_extra.html` | 템플릿에 적힌 문구 | `templates/partials/header_extra.html:11` |

금액을 정하는 식이 화면마다 따로 있다. 목록 · 상세는 설정을 읽는 같은 식 두 벌이고, 장바구니 · 주문은 `0.9`를 적은 서로 다른 식이며, 배너는 문구다. 설정(`MEMBER_DISCOUNT_RATES`)을 읽는 곳은 두 곳뿐이다(`shop_views.py:17`, `templatetags/member.py:16`). 설정 값은 `bakery/settings.py:69` `{"basic": 0, "gold": 10}`다.

## 2. 원인

회원가를 계산하는 식이 화면마다 따로 복사되어 있다.

- 장바구니 식(`shop_views.py:70`)은 10원 단위 **반올림**이라 규칙 P2(버림)와 다르다(3,915 → 3,920).
- 장바구니(`:70`) · 주문(`:92`) · 배너(`header_extra.html:11`)는 설정을 읽지 않고 `0.9` · 「10%」를 직접 적는다(제약 1 · 2 위반).
- 주문의 식은 값이 우연히 규칙과 같을 뿐이다.

### 원인의 기준 — 두 금액(3,910 / 3,920)이 이 계산으로 나오는가

정가 4,350원 · 설정 할인율 10%(골드)다.

| 화면 | 코드(파일:줄) | 식을 풀어 쓴 계산 | 나오는 금액 | 잰 값 |
|---|---|---|---|---|
| 상세 (그리고 목록) | `shop_views.py:17-19`, `member.py:16-18` | rate = 10 → `4350 × (100−10) // 100` = 391500 // 100 = **3,915** → `3915 − 3915 % 10` = 3915 − 5 = **3,910** (일의 자리 버림) | **3,910원** | 3,910원 (같다) |
| 장바구니 단가 | `shop_views.py:70` | `product.price * 0.9` = 4350 × 0.9 = 3915.0 → `Decimal(3915.0).quantize(Decimal("1E1"), ROUND_HALF_UP)` = 10원 단위(지수 1E1)로 **반올림**: 3915는 3910과 3920의 한가운데이므로 HALF_UP이 올려 **3,920** | **3,920원** | 3,920원 (같다) |
| 장바구니 합계 | `shop_views.py:73-74` | 3,920 × 2 = 7,840 | 7,840원 | 7,840원 (같다) |
| 주문 단가 · 합계 | `shop_views.py:92,95-98` | `int(4350 * 0.9)` = int(3915.0) = 3915 → `// 10 * 10` = 391 × 10 = 3,910 → 3,910 × 2 = 7,820 | 7,820원 | 7,820원 (같다) |
| 규칙(P2 · P3) | `docs/rules-2.md` | 4,350 × 90 ÷ 100 = 3,915 → 10원 미만 버림 3,910 → 3,910 × 2 = 7,820 | 3,910 / 7,820원 | — |

따라서 두 금액의 차이는 **같은 3,915를 상세는 버림(3,910), 장바구니는 10원 단위 반올림(3,920)으로 처리해서** 생긴다. 일의 자리가 5면 반올림은 올리고 버림은 내리므로, 끝이 5로 떨어지는 정가(4,350 × 0.9 = 3,915)에서 10원이 벌어진다. 주문(7,820)은 버림이라 규칙과 우연히 같고, 그래서 장바구니 합계(7,840)와 주문 완료(7,820)가 어긋난다.

15%로 덮어썼을 때를 코드로 계산하면:

- 목록 · 상세: 4,350 × 85 // 100 = 3,697 → **3,690**(설정을 읽는다)
- 장바구니: `0.9` 고정 → **3,920**
- 주문: `0.9` 고정 → **3,910**
- 배너: **「골드 회원 10% 할인」** 고정

잰 값(`measure-repro.json` `screens_15`: 3,690 · 3,690 · 3,920 · 3,910 · 「골드 회원 10% 할인」, 설정 반영 2/5)과 다섯 화면 모두 맞는다.

## 3. 거른 후보

| 후보 | 코드에서 읽은 값 | 잰 값 | 판단 |
|---|---|---|---|
| ① 장바구니가 반올림, 나머지는 버림 | `shop_views.py:70` → 3,920 → 합계 7,840 | 3,920 · 7,840 | 맞다 → **원인** |
| ② 주문에 `0.9`가 박혀 있다 | `shop_views.py:92` → 3,910 → 7,820 | 7,820 | 맞다(값은 규칙과 같으나 설정을 안 읽음) → **원인** |
| ③ 배너 문구가 박혀 있다 | `header_extra.html:11` 「골드 회원 10% 할인」 | 15%로 덮어도 「10%」 | 맞다 → **원인** |
| ④ 목록 · 상세가 틀렸다 | `member.py:16-18` · `shop_views.py:17-19` → 3,910 | 3,910 | 규칙대로다. 뺀다 |
| ⑤ 세션 등급이 화면마다 다르게 읽힌다 | 네 곳 모두 `request.session.get("member_tier", "basic")`(`context_processors.py:7`, `shop_views.py:16,60,80`) | 다섯 화면 모두 골드 | 같다. 뺀다 |
| ⑥ 주문 완료가 다시 계산한다 | `order_complete.html:12,14,19`는 저장된 `unit_price` · `line_total` · `order.total`을 읽을 뿐(`shop_views.py:96-99`) | 주문 완료 7,820 = 저장값 | 다시 계산하지 않는다. 원인은 ②다 |
| ⑦ 시드 데이터 · 정가가 다르다 | 정가는 `Product.price` 하나를 모든 화면이 읽는다 | 모든 화면 정가 4,350 | 뺀다 |

## 4. 15%로 바꾸려면 몇 곳을 고쳐야 하나

**지금 코드: 4곳** — 설정 1곳(`bakery/settings.py:69`, 운영팀이 바꾸는 값) + 설정을 따르지 않는 곳 3곳.

센 방법(앱 코드: `catalog/` `.py` · `templates/` `.html`, 테스트 · 마이그레이션 제외 — `harness/problems/p2_member_price.py:43,57-62`와 같은 범위):

| 검색어 | 찾은 곳 | 뜻 |
|---|---|---|
| `MEMBER_DISCOUNT_RATES` | 정의 `bakery/settings.py:69` / 읽기 `shop_views.py:17` · `templatetags/member.py:16` | 설정을 읽는 곳 2곳(15%를 따른다) |
| `0\.9` | `shop_views.py:70` · `shop_views.py:92` | 장바구니 · 주문 하드코딩 2곳 |
| `10%` | `templates/partials/header_extra.html:11` | 배너 하드코딩 1곳. 파이썬 주석의 「10%」(`shop_views.py:69`, `:92` 줄 끝)는 코드가 아니라 세지 않는다(`p2_member_price.py:71`) |

- 15%를 적용하려면: 설정 1곳 + 하드코딩 3곳(70 · 92 · 배너) = **4곳**. 측정값 `15%로 바꿀 곳 4`(`measure-repro.json`: 설정 참조 2 · 하드코딩 3 · 설정 반영 2/5)와 일치한다.
- 설정을 읽는 두 곳(`:17` · `member.py:16`)은 식이 한 벌씩 더 있는 중복이지만 15%를 따라가므로 「바꿀 곳」에는 넣지 않았다.

**방법 A 뒤: 1곳** — 설정 `bakery/settings.py:69`뿐이다. 식 · 할인율 조회는 `catalog/pricing.py` 한 곳이고(설정 참조 1 · 하드코딩 0), 배너는 변수로 받는다. (G2 `설정 참조 1곳 · 하드코딩 0곳`, G1 `5/5`가 이 숫자의 검사다.)

## 5. 두 방법 견주기

| | 방법 A: 새 `catalog/pricing.py`에 모은다(확정) | 방법 B: 새 파일 없이 기존 필터를 공용으로 삼는다 |
|---|---|---|
| 내용 | `pricing.py`에 `member_price(price, tier)` · `discount_rate(tier)`를 두고 설정은 거기서만 읽는다. 상세 · 장바구니 · 주문 · 목록 필터가 부르고, 컨텍스트 프로세서가 할인율을 넘겨 배너가 변수로 쓴다 | `templatetags/member.py`의 필터를 뷰가 import해 쓴다. 할인율 함수도 같은 파일에 더한다 |
| 바꾸는 파일 | 5개(새 1 + 기존 4) | 4개 |
| 화면 값 | 장바구니 단가 · 합계만 바뀐다(3,920 → 3,910 · 7,840 → 7,820) | 같다 |
| 제약 | 제약 1 · 2 충족(설정 참조 1 · 하드코딩 0), 3 · 4 그대로 | 설정 참조 1곳으로 줄 수 있어 같이 충족 |
| 위험 | 일반 등급은 정가 그대로여야 한다(P1) | 뷰 · 컨텍스트 프로세서가 템플릿 태그 모듈을 import하는 방향이 거꾸로이고, 계산을 화면 부품 안에 두어 다음에 또 복사가 생기기 쉽다 |

**추천: 방법 A**(사람이 확정). 새 파일은 기존 동작을 안 바꾸는 순수 함수이고, 바뀌는 기존 파일은 B와 같은 4개다.

방법 A를 쓸 때 지킬 것:

1. 일반 등급(할인율 0)은 정가 그대로다(P1). 공용 함수가 할인율 0에도 「10원 미만 버림」을 적용하면 4,355원이 4,350원이 된다. 현재 장바구니 · 주문은 `tier == "gold"`가 아니면 정가를 쓴다(`shop_views.py:71-72,93-94`).
2. 계산은 정수 식 `price * (100 - rate) // 100`에서 일의 자리를 버린다. `0.9` · `Decimal` · 반올림은 쓰지 않는다(P2).
3. 설정 접근(`settings.MEMBER_DISCOUNT_RATES`)은 `pricing.py` 코드 한 곳뿐이다. 뷰 · 템플릿 · 컨텍스트 프로세서는 직접 읽지 않는다.
4. 검사는 파이썬 **독스트링**을 주석으로 보지 않는다(`#` 뒤만 뺀다, `p2_member_price.py:71`). `pricing.py` 독스트링에 `settings.MEMBER_DISCOUNT_RATES` · 「10%」 · `0.9`를 적으면 G2가 센다. `.html`은 주석까지 센다.
5. 배너 문구는 「골드 회원 {{ 할인율 }}% 할인」으로 숫자만 변수로 바꾼다. 형식 · 모양 · 일반 등급 배너 없음은 그대로(제약 4). 숫자 뒤 `%`는 `{{ }}` 바로 뒤라 「10%」 패턴에 안 걸린다.
6. 주문은 주문할 때의 단가를 `OrderLine`에 저장한다(`shop_views.py:96`). 이미 저장된 주문은 바꾸지 않는다. `order_complete.html`은 저장값을 읽으므로 손대지 않는다.
7. 설정 값(`bakery/settings.py:69`)은 바꾸지 않는다(제약 3).
8. 새 파일 이름은 `catalog/pricing.py`여야 한다. 검사 도구의 `APP_CODE` 목록이 이 이름을 이미 담고 있다(`harness/problems/p2_member_price.py:26-27`). 단 설정 참조 · 하드코딩 센 범위(`SCAN`, `:43`)는 `catalog/*.py` 전체라 이름과 상관없이 새 파일도 센다.

## 6. 어디까지 영향이 가나

### 수정 파일 · 건드리지 않을 파일

| 구분 | 파일 | 이유 |
|---|---|---|
| 수정(새로 만듦) | `catalog/pricing.py` | 회원가 · 할인율 계산의 한 곳. 설정을 읽는 유일한 곳 |
| 수정 | `catalog/shop_views.py` | `product_detail`(`:16-19`) · `cart_view`(`:68-73`) · `order_create`(`:91-94`)의 식 세 벌을 함수 호출로. `settings` · `Decimal` import 정리 |
| 수정 | `catalog/templatetags/member.py` | 목록 회원가 필터(`:14-18`)가 같은 함수를 부른다 |
| 수정 | `catalog/context_processors.py` | 배너가 쓸 할인율을 모든 화면에 넘긴다(`:6-13`) |
| 수정 | `templates/partials/header_extra.html` | 배너 문구의 숫자를 변수로(`:11`) |
| 건드리지 않음 | `bakery/settings.py` | 할인율 값은 운영팀이 바꾼다(제약 3) |
| 건드리지 않음 | `templates/catalog/cart.html` · `order_complete.html` · `product_detail.html` · `product_list.html` | `{{ … \|won }}`으로 보여 주기만 한다 |
| 건드리지 않음 | `catalog/models.py` · `catalog/urls.py` · `catalog/templatetags/bakery_format.py` | `Order` · `OrderLine`은 값만 저장, `won`은 3,910원 형식(제약 4) |
| 건드리지 않음 | `catalog/views.py` · `reservations/` | 회원가를 쓰지 않는다(검색 결과 없음). `reservations`는 머리글 배너만 받는다 |
| 건드리지 않음 | `harness/` · 제공 테스트 도구 · seed · `bakery/diagnostics.py` | 폴더 규칙 |

### 함께 영향받는 화면 (검색: `member_price`, `member_tier`, `show_member_price`, `header_extra`, `extends`)

| 바꿀 코드 | 쓰는 곳 | 화면 |
|---|---|---|
| `member.py:member_price` | `product_list.html:2`(load) · `:22` | 상품 목록의 회원가 칸 |
| `shop_views.product_detail` | `urls.py:10`, `product_detail.html:9` | 상품 상세의 회원가 |
| `shop_views.cart_view` | `urls.py:12`, `cart.html:13,15,20` | 장바구니 단가 · 금액 · 합계 |
| `shop_views.order_create` | `urls.py:15`, `cart.html:21`, 저장값을 `order_complete.html:12,14,19`가 읽음 | 주문 완료 단가 · 금액 · 주문 금액, 저장되는 주문 |
| `context_processors.member` | `bakery/settings.py:43`(모든 템플릿), `base.html:57`이 `header_extra.html` 포함. `base.html`을 extends하는 화면: 홈 · 목록 · 상세 · 장바구니 · 주문 완료 · `reservations/new.html` · `done.html` | 모든 화면 머리글 배너. 기존 값(`member_tier` · `member_tier_label` · `show_member_price` · `cart_count`)은 그대로 둔다 |
| `header_extra.html` | `base.html:57`뿐 | 모든 화면 머리글: 배너 + 회원 등급 선택(`set_tier` 폼 `:2-10`) |

- 골드가 아닌 일반 회원의 금액은 바뀌지 않는다.
- 픽업 예약 화면(`reservations/new.html` · `done.html`)에도 배너가 나온다. 문제 3의 화면이나 파일은 건드리지 않는다.

### 지킬 기능 후보

`harness/CONTRACT-2.md` 「지킬 기능」 · 「재현 테스트」 표의 번호와 맞춘다. `notes/keep-2.md` 체크리스트에 모두 있다(F-PRICING-001~007 = P1~P7). 새로 알릴 기능은 없다.

- ★ P1 일반 등급 정가 / P2 골드 회원가 / P3 줄 금액 · 합계 / P4 배너 할인율
- P5 회원 등급 선택 · P6 저장되는 주문과 장바구니 비움 · P7 일반 등급에서 회원가 칸 숨김 (영향을 받는 기능이지만 지금 틀린 것이 아니라 회귀로 지킨다)
- 재현 C1 · G1 · G2: 고쳐서 통과시킬 목표

## 7. 추측 (직접 확인하지 못한 것)

- 고친 뒤의 값(장바구니 3,910 · 7,820, 15%에서 5/5, 15% 곳 수 1)은 코드에서 계산한 값이다. 실행해 확인하지 않았다.
- 주문의 `int(price*0.9)`는 부동소수점 곱이라 다른 정가에서 `…99999`로 1단계 낮게 버려질 수 있다. 4,350원에서는 3915.0이라 영향이 없었고, 다른 정가는 실행하지 않았다. 정수 식으로 바꾸면 없어진다.
- 시드 상품의 정가가 모두 10원 단위인지는 확인하지 않았다. 아니라면 위 「지킬 것」 1(일반은 정가 그대로)이 실제로 중요해진다. (제공 테스트의 4,355원 정가가 이 경계를 지킨다.)
