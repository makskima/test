"""문제 2 ID 검사 — `notes/FEATURE_MAP.md`의 ID 형식 · 중복 · 테스트 주석과의 어긋남을 본다.

공통 로직은 `catalog/tests/ids.py`다. 이 파일은 (1) 문제 2 절의 매핑을 실제로 검사하고, (2) 검사 로직이 잘못된 매핑을
정말 잡는지 작은 예로 확인한다. 테스트 칸이 빈 행(테스트를 만들기 전인 기능)은 건너뛴다.
검사 도구(check.py)는 이 파일을 찾지 않는다 — `manage.py test catalog.tests.test_2_ids`로 돌린다.
"""

from pathlib import Path

from django.test import SimpleTestCase

from catalog.tests import ids

HEADER = "| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |\n|---|---|---|---|---|\n"


def table(*rows, section=2):
    return f"## 문제 {section} — 시험\n\n{HEADER}" + "".join(f"| {r} |\n" for r in rows)


def fn(name, comment=""):
    """테스트 함수 한 개짜리 소스. 위 주석은 comment다(이 파일 자신이 테스트 함수로 오인되지 않게 조립한다)."""
    return (f"    {comment}\n" if comment else "") + f"    def {name}(self):\n        pass\n"


class FeatureMapIdsTest(SimpleTestCase):
    """문제 2 절 — 실제 매핑 · 테스트 주석 · 체크리스트를 검사한다."""

    def test_feature_map_ids_follow_the_rule(self):
        for label, problems in ids.check_all(2, ids.BASE / "notes" / "keep-2.md"):
            with self.subTest(check=label):
                self.assertEqual(problems, [], f"{label}: 매핑과 테스트가 어긋난다\n" + "\n".join(problems))

    def test_feature_map_can_be_parsed(self):
        # 표를 하나도 못 읽으면 위 검사가 빈 매핑을 「문제 없음」으로 통과시키므로, 읽은 행이 있는지 따로 본다
        rows = ids.load_map() if Path(ids.MAP_PATH).exists() else []
        self.assertTrue(rows, "매핑에서 「문제 N」 절의 표 행을 하나도 읽지 못했다(절 제목 `## 문제 N`과 표 머리글 `기능 ID`를 확인한다)")


class IdCheckerCatchesMistakesTest(SimpleTestCase):
    """검사 로직 자체의 시험 — 잘못된 예를 정말 잡고, 올바른 예와 빈 칸은 통과시킨다."""

    GOOD = table(
        "F-PRICING-001 | 정가 | pricing.py:price | T-PRICING-001-FUNC-001 → test_a<br>T-PRICING-001-FUNC-002 → test_b | P1",
        "F-PRICING-002 | 아직 테스트 없음 | pricing.py:cart |  | P2",
    )
    GOOD_SRC = fn("test_a", "# 기능: 정가 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001") + fn(
        "test_b", "# 기능: 정가 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-002"
    )

    def run_checks(self, map_text, source, section=2):
        rows, tests = ids.parse_map(map_text), ids.scan_source(source)
        return (
            ids.check_format(rows)
            + ids.check_duplicates(rows)
            + ids.check_map_vs_tests(rows, tests, required_section=section)
            + ids.check_comments_in_map(rows, tests)
        )

    def test_good_map_passes_and_empty_test_cell_is_skipped(self):
        self.assertEqual(self.run_checks(self.GOOD, self.GOOD_SRC), [])

    def test_bad_id_format_is_caught(self):
        bad = table("F-PRICING-1 | x | a.py:f | T-PRICING-001-FUNC-001 → test_a | P1")
        self.assertTrue(any("기능 ID 형식" in p for p in self.run_checks(bad, self.GOOD_SRC)))
        bad = table("F-PRICING-001 | x | a.py:f | T-PRICING-001-FUNC-1 → test_a | P1")
        self.assertTrue(any("테스트 ID 형식" in p for p in self.run_checks(bad, self.GOOD_SRC)))

    def test_unknown_domain_or_type_is_caught(self):
        bad = table("F-SHOP-001 | x | a.py:f |  | P1")
        self.assertTrue(any("DOMAIN" in p for p in ids.check_format(ids.parse_map(bad))))
        bad = table("F-PRICING-001 | x | a.py:f | T-PRICING-001-SMOKE-001 → test_a | P1")
        self.assertTrue(any("TYPE" in p for p in ids.check_format(ids.parse_map(bad))))

    def test_test_id_of_another_feature_is_caught(self):
        bad = table("F-PRICING-001 | x | a.py:f | T-PRICING-002-FUNC-001 → test_a | P1")
        self.assertTrue(any("테스트가 아니다" in p for p in ids.check_format(ids.parse_map(bad))))

    def test_duplicate_ids_are_caught(self):
        dup_f = table("F-PRICING-001 | x | a.py:f |  | P1", "F-PRICING-001 | y | a.py:g |  | P2")
        self.assertTrue(any("기능 ID F-PRICING-001" in p for p in ids.check_duplicates(ids.parse_map(dup_f))))
        dup_t = table(
            "F-PRICING-001 | x | a.py:f | T-PRICING-001-FUNC-001 → test_a<br>T-PRICING-001-FUNC-001 → test_b | P1"
        )
        self.assertTrue(any("테스트 ID T-PRICING-001-FUNC-001" in p for p in ids.check_duplicates(ids.parse_map(dup_t))))

    def test_mapped_test_that_does_not_exist_is_caught(self):
        problems = self.run_checks(self.GOOD, fn("test_a", "# 기능: x · F-PRICING-001 · T-PRICING-001-FUNC-001"))
        self.assertTrue(any("test_b" in p and "함수가 없다" in p for p in problems))

    def test_comment_without_id_is_caught_in_required_section_only(self):
        src = fn("test_a", "# 기능: 정가 (P1)") + fn("test_b", "# 기능: 정가 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-002")
        self.assertTrue(any("주석 끝에" in p for p in self.run_checks(self.GOOD, src, section=2)))
        # 다른 문제의 절(베이스라인 뒤로 고치지 않는 테스트)은 주석에 ID가 없어도 된다
        self.assertEqual([p for p in self.run_checks(self.GOOD, src, section=3) if "주석 끝에" in p], [])

    def test_comment_id_that_disagrees_with_the_map_is_caught(self):
        src = fn("test_a", "# 기능: 정가 · F-PRICING-001 · T-PRICING-001-FUNC-002") + fn(
            "test_b", "# 기능: 정가 · F-PRICING-001 · T-PRICING-001-FUNC-002"
        )
        problems = self.run_checks(self.GOOD, src)
        self.assertTrue(any("test_a" in p for p in problems), problems)

    def test_comment_id_missing_from_the_map_is_caught(self):
        src = self.GOOD_SRC + fn("test_c", "# 기능: 새 기능 · F-PRICING-009 · T-PRICING-009-FUNC-001")
        problems = self.run_checks(self.GOOD, src)
        self.assertTrue(any("F-PRICING-009" in p for p in problems))
        self.assertTrue(any("T-PRICING-009-FUNC-001" in p for p in problems))

    def test_checklist_duplicates_and_bad_format_are_caught(self):
        text = "- ★ F-PRICING-001 정가\n- ★ F-PRICING-001 또 정가\n- ★ F-PRICING-X 틀린 ID\n- 줄 앞에 ID를 붙인다\n"
        problems = ids.check_checklist(text)
        self.assertEqual(len(problems), 2, problems)

    def test_malformed_row_is_reported(self):
        bad = table("F-PRICING-001 | 열이 모자란다 | a.py:f")
        self.assertTrue(any("열이" in p for p in ids.check_format(ids.parse_map(bad))))
