"""Traceability guard: acceptance-criteria.md must list the tests that cover each CA."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "specs" / "acceptance-criteria.md"
# CA-11 to CA-15 and CA-17 need the tracking API (issues #83 and #87).
CA_IDS = [f"CA-{n:02d}" for n in (*range(1, 11), 16)]
_TEST_NAME_CA = re.compile(r"^test_ca_?(\d{2})_")


def _documented() -> dict[str, set[str]]:
    text = DOC.read_text(encoding="utf-8")
    section = text[text.index("## Trazabilidad con pruebas automatizadas") :]
    table: dict[str, set[str]] = {}
    for line in section.splitlines():
        row = re.match(r"^\| (CA-\d{2}) \| (.+) \|$", line)
        if row:
            table[row.group(1)] = set(re.findall(r"`(tests/[^`]+)`", row.group(2)))
    return table


def _in_code() -> dict[str, set[str]]:
    found: dict[str, set[str]] = {ca: set() for ca in CA_IDS}
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        for name in re.findall(r"^def (test_\w+)\(", path.read_text("utf-8"), re.M):
            match = _TEST_NAME_CA.match(name)
            if match:
                found[f"CA-{match.group(1)}"].add(f"tests/{path.name}::{name}")
    return found


def test_every_acceptance_criterion_has_at_least_one_test() -> None:
    in_code = _in_code()
    assert [ca for ca in CA_IDS if not in_code[ca]] == []


def test_traceability_table_matches_the_tests_in_the_code() -> None:
    documented = _documented()
    assert sorted(documented) == CA_IDS
    assert documented == _in_code()
