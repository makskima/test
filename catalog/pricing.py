"""회원가 계산: 할인율 조회와 회원가 식을 이 파일 한 곳에 둔다."""

from django.conf import settings


def discount_rate(tier):
    """등급의 할인율(%). 운영 설정에 없는 등급은 0이다."""
    return settings.MEMBER_DISCOUNT_RATES.get(tier, 0)


def member_price(price, tier):
    """정가와 등급으로 화면에 보일 단가(원). 할인이 없으면 정가 그대로, 있으면 10원 미만을 버린다."""
    rate = discount_rate(tier)
    if rate == 0:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10
