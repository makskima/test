"""ID 검사의 공통 로직 — `notes/FEATURE_MAP.md`의 기능 · 테스트 ID가 CLAUDE.md 「ID 규칙」을 지키는지 본다.

`catalog/tests/test_2_ids.py` · `reservations/tests/test_3_ids.py`가 이 모듈을 쓴다. 각 검사 함수는 문제 목록(문자열)을
돌려주고, 비어 있으면 통과다. 텍스트를 받는 함수라 파일 없이도 시험할 수 있다.

잡는 것: ID 형식 · 중복 · 매핑과 테스트 주석이 어긋나는 곳.
건너뛰는 것: 테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능).
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings

BASE = Path(settings.BASE_DIR)
MAP_PATH = BASE / "notes" / "FEATURE_MAP.md"
TEST_DIRS = [BASE / "catalog" / "tests", BASE / "reservations" / "tests"]

DOMAINS = {"CATALOG", "PRICING", "PICKUP", "COMMON"}
TYPES = {"FUNC", "REG", "INT", "PERF"}

F_RE = re.compile(r"^F-([A-Z]+)-(\d{3})$")
T_RE = re.compile(r"^T-([A-Z]+)-(\d{3})-([A-Z]+)-(\d{3})$")
# 주석 · 체크리스트에서 ID처럼 보이는 낱말을 느슨하게 찾아 형식을 따로 검사한다.
F_TOKEN = re.compile(r"(?<![\w-])F-[\w-]+")
T_TOKEN = re.compile(r"(?<![\w-])T-[\w-]+")
SECTION = re.compile(r"^##\s+문제\s+(\d+)")
FEATURE_HEADER = "기능 ID"


@dataclass
class Row:
    section: int
    line: int
    fid: str
    name: str
    code: str
    tests: list = field(default_factory=list)  # [(테스트 ID, 테스트 함수 이름)]
    standard: str = ""
    errors: list = field(default_factory=list)


@dataclass
class TestFn:
    name: str
    path: str
    line: int
    comment: str


def parse_map(text):
    """매핑 문서의 「문제 N」 절 표를 행으로 읽는다. 표 모양이 틀린 줄은 Row.errors에 남긴다."""
    rows, section, in_table = [], None, False
    for lineno, raw in enumerate(text.splitlines(), 1):
        m = SECTION.match(raw)
        if m:
            section, in_table = int(m.group(1)), False
            continue
        if raw.startswith("## "):
            section, in_table = None, False
            continue
        if section is None or not raw.startswith("|"):
            continue
        cells = [c.strip() for c in raw.strip().strip("|").split("|")]
        if cells and cells[0] == FEATURE_HEADER:
            in_table = True
            continue
        if not in_table or set("".join(cells)) <= set("-: "):
            continue
        row = Row(section, lineno, cells[0], "", "")
        if len(cells) != 5:
            row.errors.append(f"{lineno}줄: 열이 {len(cells)}개다(5개여야 한다: 기능 ID | 기능 | 코드 | 테스트 | 검증 기준 번호)")
            rows.append(row)
            continue
        row.name, row.code, tests_cell, row.standard = cells[1], cells[2], cells[3], cells[4]
        for part in filter(None, (p.strip() for p in re.split(r"<br\s*/?>", tests_cell))):
            if "→" not in part:
                row.errors.append(f"{lineno}줄: 테스트 칸 항목에 「→」가 없다: {part}")
                continue
            tid, _, tname = (s.strip() for s in part.partition("→"))
            row.tests.append((tid, tname))
        rows.append(row)
    return rows


def scan_source(source, path="<memory>"):
    """테스트 파일 하나에서 `def test_…`와 바로 위 주석을 읽는다(데코레이터는 건너뛴다)."""
    found, lines = [], source.splitlines()
    for i, raw in enumerate(lines):
        m = re.match(r"\s*def (test_\w+)\(", raw)
        if not m:
            continue
        j = i - 1
        while j >= 0 and lines[j].lstrip().startswith("@"):
            j -= 1
        comment = lines[j].strip() if j >= 0 and lines[j].lstrip().startswith("#") else ""
        found.append(TestFn(m.group(1), path, i + 1, comment))
    return found


def scan_tests(dirs=TEST_DIRS):
    tests = []
    for d in dirs:
        for p in sorted(Path(d).glob("test_*.py")):
            tests += scan_source(p.read_text(encoding="utf-8"), str(p.relative_to(BASE)))
    return tests


def load_map():
    return parse_map(MAP_PATH.read_text(encoding="utf-8"))


# ---- 검사 -------------------------------------------------------------------------------------------------------


def check_format(rows):
    """기능 · 테스트 ID가 형식을 지키고, 테스트 ID의 영역 · 기능 번호가 그 행의 기능 ID와 같은가."""
    problems = []
    for r in rows:
        problems += r.errors
        fm = F_RE.match(r.fid)
        if not fm:
            problems.append(f"{r.line}줄: 기능 ID 형식이 틀렸다(F-{{DOMAIN}}-{{NNN}}): {r.fid!r}")
        elif fm.group(1) not in DOMAINS:
            problems.append(f"{r.line}줄: {r.fid}의 DOMAIN이 목록({sorted(DOMAINS)})에 없다")
        for tid, tname in r.tests:
            tm = T_RE.match(tid)
            if not tm:
                problems.append(f"{r.line}줄: 테스트 ID 형식이 틀렸다(T-{{DOMAIN}}-{{NNN}}-{{TYPE}}-{{NNN}}): {tid!r}")
                continue
            if tm.group(1) not in DOMAINS:
                problems.append(f"{r.line}줄: {tid}의 DOMAIN이 목록에 없다")
            if tm.group(3) not in TYPES:
                problems.append(f"{r.line}줄: {tid}의 TYPE이 목록({sorted(TYPES)})에 없다")
            if fm and (tm.group(1), tm.group(2)) != (fm.group(1), fm.group(2)):
                problems.append(f"{r.line}줄: {tid}는 {r.fid}의 테스트가 아니다(DOMAIN · 기능 번호가 다르다)")
            if not tname.startswith("test"):
                problems.append(f"{r.line}줄: {tid}의 테스트 이름이 test로 시작하지 않는다: {tname!r}")
    return problems


def check_duplicates(rows):
    """기능 ID · 테스트 ID가 저장소 안에서 한 번씩만 나오는가."""
    problems = []
    for kind, ids in (("기능", [(r.fid, r.line) for r in rows]), ("테스트", [(t, r.line) for r in rows for t, _ in r.tests])):
        seen = {}
        for ident, line in ids:
            if ident in seen:
                problems.append(f"{kind} ID {ident}가 {seen[ident]}줄과 {line}줄에 두 번 나온다")
            seen.setdefault(ident, line)
    return problems


def comment_ids(comment):
    return F_TOKEN.findall(comment), T_TOKEN.findall(comment)


def check_map_vs_tests(rows, tests, required_section=None):
    """매핑의 테스트가 실제 함수로 있고, 함수 위 주석의 ID가 매핑과 같은가.

    required_section 절의 행은 주석에 ID가 꼭 있어야 하고, 다른 절은 주석에 ID가 있을 때만 같은지 본다
    (베이스라인 뒤로 고치지 않는 문제 1 테스트에는 주석 ID가 없다). 테스트 칸이 빈 행은 건너뛴다."""
    by_name = {}
    for t in tests:
        by_name.setdefault(t.name, []).append(t)
    problems = []
    for r in rows:
        required = r.section == required_section
        for tid, tname in r.tests:  # 테스트 칸이 비면 이 반복이 돌지 않는다
            cands = by_name.get(tname)
            if not cands:
                problems.append(f"{r.line}줄: {tid} → {tname}: 이런 테스트 함수가 없다(이름이 바뀌었나?)")
                continue
            f_ids = [f for c in cands for f in comment_ids(c.comment)[0]]
            t_ids = [t for c in cands for t in comment_ids(c.comment)[1]]
            where = ", ".join(f"{c.path}:{c.line}" for c in cands)
            if required and tid not in t_ids:
                problems.append(f"{r.line}줄: {tid} → {tname}: 테스트 위 주석 끝에 {tid}가 없다({where}). 주석의 ID: {t_ids or '없음'}")
            elif t_ids and tid not in t_ids:
                problems.append(f"{r.line}줄: {tid} → {tname}: 테스트 위 주석의 ID {t_ids}가 매핑과 다르다({where})")
            if f_ids and r.fid not in f_ids:
                problems.append(f"{r.line}줄: {tid} → {tname}: 테스트 위 주석의 기능 ID {f_ids}가 매핑의 {r.fid}와 다르다({where})")
    return problems


def check_comments_in_map(rows, tests):
    """테스트 위 주석에 적힌 ID가 매핑에 있고, 매핑이 가리키는 테스트 이름과 같은가."""
    mapped = {tid: (tname, r.fid) for r in rows for tid, tname in r.tests}
    fids = {r.fid for r in rows}
    problems = []
    for t in tests:
        f_ids, t_ids = comment_ids(t.comment)
        for f in f_ids:
            if not F_RE.match(f):
                problems.append(f"{t.path}:{t.line} {t.name}: 주석의 기능 ID 형식이 틀렸다: {f}")
            elif f not in fids:
                problems.append(f"{t.path}:{t.line} {t.name}: 주석의 기능 ID {f}가 매핑에 없다")
        for tid in t_ids:
            if not T_RE.match(tid):
                problems.append(f"{t.path}:{t.line} {t.name}: 주석의 테스트 ID 형식이 틀렸다: {tid}")
            elif tid not in mapped:
                problems.append(f"{t.path}:{t.line} {t.name}: 주석의 테스트 ID {tid}가 매핑에 없다")
            elif mapped[tid][0] != t.name:
                problems.append(f"{t.path}:{t.line} {t.name}: 주석의 {tid}는 매핑에서 {mapped[tid][0]}의 ID다")
    return problems


def check_checklist(text, name="체크리스트"):
    """체크리스트(notes/keep-N.md) 줄에 붙은 기능 ID의 형식 · 중복. ID가 없는 줄은 건너뛴다."""
    problems, seen = [], {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        if not raw.lstrip().startswith("- ★") and not raw.lstrip().startswith("- F-"):
            continue
        for f in F_TOKEN.findall(raw):
            fm = F_RE.match(f)
            if not fm or fm.group(1) not in DOMAINS:
                problems.append(f"{name} {lineno}줄: 기능 ID 형식이 틀렸다: {f}")
            elif f in seen:
                problems.append(f"{name}: 기능 ID {f}가 {seen[f]}줄과 {lineno}줄에 두 번 나온다")
            else:
                seen[f] = lineno
    return problems


def check_all(section, keep_path=None):
    """한 문제(절)의 ID 검사를 모두 돌려 (이름, 문제 목록) 쌍으로 돌려준다."""
    rows, tests = load_map(), scan_tests()
    results = [
        ("ID 형식", check_format(rows)),
        ("ID 중복", check_duplicates(rows)),
        ("매핑 ↔ 테스트 주석", check_map_vs_tests(rows, tests, required_section=section)),
        ("테스트 주석 ↔ 매핑", check_comments_in_map(rows, tests)),
    ]
    if keep_path and Path(keep_path).exists():
        results.append(("체크리스트 ID", check_checklist(Path(keep_path).read_text(encoding="utf-8"), Path(keep_path).name)))
    return results
