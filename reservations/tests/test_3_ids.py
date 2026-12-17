"""문제 3 ID 검사 — `notes/FEATURE_MAP.md`의 문제 3 절 ID 형식 · 중복 · 테스트 주석과의 어긋남을 본다.

공통 로직은 `catalog/tests/ids.py`(읽기만 한다)다. 테스트 칸이 빈 행(테스트를 만들기 전인 기능)은 건너뛴다.
검사 로직 자체의 시험은 `catalog/tests/test_2_ids.py`에 있다.
검사 도구(check.py)는 이 파일을 찾지 않는다 — `manage.py test reservations.tests.test_3_ids`로 돌린다.
"""

from django.test import SimpleTestCase

from catalog.tests import ids


class FeatureMapIdsTest(SimpleTestCase):
    """문제 3 절 — 실제 매핑 · 테스트 주석 · 체크리스트를 검사한다."""

    def test_feature_map_ids_follow_the_rule(self):
        for label, problems in ids.check_all(3, ids.BASE / "notes" / "keep-3.md"):
            with self.subTest(check=label):
                self.assertEqual(problems, [], f"{label}: 매핑과 테스트가 어긋난다\n" + "\n".join(problems))
