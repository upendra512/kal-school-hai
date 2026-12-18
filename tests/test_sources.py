from datetime import date
from urllib.parse import urlparse

import pytest

from engine import CALENDARS, DOCS, order


def test_distinct_source_pins():
    files = [*DOCS.values(), *CALENDARS.values()]
    assert (
        len(files)
        == 20
        == len({d["sha256"] for d in files})
        == len({d["url"] for d in files})
    )
    for d in files:
        url = urlparse(d["url"])
        assert url.scheme == "https" and url.hostname.endswith(".s3waas.gov.in")
        assert len(bytes.fromhex(d["sha256"])) == 32


@pytest.mark.parametrize("row", CALENDARS.values(), ids=CALENDARS)
def test_calendar_scope(row):
    assert row["scope"] in {"region", "school"}
    assert row["page"] > 0
    assert (date.fromisoformat(row["end"]) - date.fromisoformat(row["start"])).days in (
        9,
        19,
    )
    with pytest.raises(ValueError):
        order(row["id"])


def test_orders_have_evidence():
    for d in DOCS.values():
        assert d["evidence"]["holiday"] and d["evidence"]["senior"]
        if d["senior"] == "prefer":
            assert d["evidence"]["exception"]
