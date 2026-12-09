import csv
from pathlib import Path

import config
import main
import pytest


def test_reads_utf8_csv(tmp_path):
    csv_path = tmp_path / "기록.csv"
    csv_path.write_text(
        "날짜,구분,시간\n2026-03-04,밤잠,8\n",
        encoding="utf-8",
    )

    assert main.읽기(csv_path) == [
        {"날짜": "2026-03-04", "구분": "밤잠", "시간": "8"}
    ]


def test_parses_integer_and_time_ranges():
    settings = config.설정()
    rows = [
        {"날짜": "d1", "구분": "밤잠", "시간": "8"},
        {"날짜": "d2", "구분": "밤잠", "시간": "23:30~05:30"},
        {"날짜": "d3", "구분": "낮잠", "시간": "14:30~17:30"},
        {"날짜": "d4", "구분": "낮잠", "시간": "22:30~01:30"},
    ]

    cleaned, rejected = main.정제(rows, settings)

    assert [row[2] for row in cleaned] == [8, 6.0, 3.0, 3.0]
    assert rejected == {
        "수치가 비어 있음": 0,
        "숫자가 아님": 0,
        "범위 밖": 0,
    }


def test_keeps_maximum_and_rejects_invalid_values():
    settings = config.설정()
    rows = [
        {"날짜": "d1", "구분": "밤잠", "시간": "24"},
        {"날짜": "d2", "구분": "밤잠", "시간": "25"},
        {"날짜": "d3", "구분": "밤잠", "시간": "-1"},
        {"날짜": "d4", "구분": "밤잠", "시간": "25:00~26:00"},
        {"날짜": "d5", "구분": "밤잠", "시간": ""},
        {"날짜": "d6", "구분": "밤잠", "시간": "모름"},
    ]

    cleaned, rejected = main.정제(rows, settings)

    assert [row[2] for row in cleaned] == [24]
    assert rejected == {
        "수치가 비어 있음": 1,
        "숫자가 아님": 1,
        "범위 밖": 3,
    }


def test_parses_only_well_grouped_thousands():
    settings = config.설정().copy()
    settings["최댓값"] = 50000
    values = [
        "35,366",
        "19,389",
        "1,793",
        "1234",
        "1,23",
        "1,5",
        "12,34,567",
        "1,234.5",
    ]
    rows = [
        {"날짜": str(index), "구분": "항목", "시간": value}
        for index, value in enumerate(values)
    ]

    cleaned, rejected = main.정제(rows, settings)

    assert [row[2] for row in cleaned] == [35366, 19389, 1793, 1234]
    assert rejected == {
        "수치가 비어 있음": 0,
        "숫자가 아님": 4,
        "범위 밖": 0,
    }


def test_reading_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        main.읽기(tmp_path / "missing.csv")


def test_sleep_csv_regression():
    settings = config.설정()
    csv_path = Path(__file__).parent / settings["파일"]
    rows = main.읽기(csv_path)

    cleaned, rejected = main.정제(rows, settings)

    assert len(rows) == 96
    assert len(cleaned) == 92
    assert rejected == {
        "수치가 비어 있음": 4,
        "숫자가 아님": 0,
        "범위 밖": 0,
    }


def test_analysis_exports_csv_and_png(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    rows = [
        ("d1", "낮잠", 1.5),
        ("d2", "밤잠", 6),
        ("d3", "낮잠", 2),
    ]

    main.분석하고_출력하기(rows, config.설정())

    output_path = tmp_path / "결과.csv"
    assert output_path.read_bytes().startswith(b"\xef\xbb\xbf")
    with output_path.open(encoding="utf-8-sig", newline="") as f:
        assert list(csv.reader(f)) == [
            ["분류", "합계"],
            ["밤잠", "6"],
            ["낮잠", "3.5"],
        ]
    assert (tmp_path / "결과.png").read_bytes().startswith(
        b"\x89PNG\r\n\x1a\n"
    )
