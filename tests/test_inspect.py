"""A deliberately modified set of forwards, not a measurement of OCR accuracy."""

import pytest

from inspection import inspect

BASE = "Budaun classes 1 to 8 24 and 27 January 2024 holiday"
HI = "बदायूँ कक्षा १ से ८ तक २४ व २७ जनवरी २०२४ को छुट्टी।"


@pytest.mark.parametrize(
    "text,flag",
    [
        ("Tomorrow off", "missing_district"),
        ("Kanpur Nagar classes 1 to 8 24 January 2024 holiday", "district_mismatch"),
        (BASE.replace("2024", "2023"), "year_mismatch"),
        (BASE.replace("24 and 27", "25"), "check_dates"),
        (BASE.replace("24 and 27", "24 to 27"), "check_dates"),
        (BASE.replace("24 and 27", "31 to 32"), "invalid_date"),
        ("Budaun 29/02/2025", "invalid_date"),
        ("Budaun 10-12-2026", "year_mismatch"),
        ("Budaun 22 December 2025", "year_mismatch"),
        ("Budaun classes 9 to 1", "invalid_classes"),
        ("Budaun classes 1 to 13", "invalid_classes"),
        ("Budaun classes 0 to 8", "invalid_classes"),
        ("Budaun १–८", "missing_classes"),
        (BASE.replace("2024", ""), "missing_date"),
        (BASE + " but 26 January 2024 open", "multiple_date"),
        (BASE + " and Kanpur Nagar", "multiple_district"),
        (BASE + " plus classes 9 to 12", "multiple_classes"),
        (HI.replace("२०२४", "२०२६"), "year_mismatch"),
        (HI.replace("२४ व २७", "२५"), "check_dates"),
        (HI.replace("बदायूँ", "कानपुर नगर"), "district_mismatch"),
        (HI.replace("जनवरी", ""), "missing_date"),
        ("कक्षा ६ से ८ का अवकाश 24/01/2024", "missing_district"),
        ("बदायूँ १० से १२ जनवरी २०२४", "check_dates"),
        ("Budaun classes 1 to 8 24.01.2024", "manual_review"),
    ],
)
def test_modified_forward(text, flag):
    result = inspect(text, "bd24")
    assert flag in result["flags"]
    assert result["verified"] is False
    for item in result["fields"]:
        assert text[item["start"] : item["end"]] == item["quote"]


@pytest.mark.parametrize(
    "suffix",
    [
        "not closed",
        "except exams",
        "no holiday",
        "cancelled",
        "revised",
        "revoked",
        "withdrawn",
        "reopen",
        "unless",
        "नहीं",
        "निरस्त",
        "संशोधित",
        "अपवाद",
        "स्थगित",
    ],
)
def test_exception_never_silently_shortened(suffix):
    result = inspect(BASE + " " + suffix, "bd24")
    assert "exception_or_correction" in result["flags"]
    assert result["candidate"] is None


@pytest.mark.parametrize(
    "text", [BASE, HI, BASE.replace("to", "-"), HI.replace(" व ", " और "), BASE.upper()]
)
def test_supported_formats(text):
    result = inspect(text, "bd24")
    assert result["candidate"]["kind"] == "pair"
    assert not result["verified"] and not result["flags"]
    assert inspect(text, "bd24", True)["candidate"] is None


def test_times_and_evidence():
    r = inspect("बदायूँ २४.०१.२०२४ सुबह १०:०० बजे से 3:00 PM", "bd24")
    assert [f["quote"] for f in r["fields"] if f["field"] == "Time"] == [
        "१०:००",
        "3:00 PM",
    ]


@pytest.mark.parametrize("bad", ["", False, {}, [], None, "a" * 6001])
def test_bounds(bad):
    with pytest.raises(ValueError):
        inspect(bad, "bd24")
