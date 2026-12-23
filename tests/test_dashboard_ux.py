"""Audience-facing contracts: a translated label is not an analytics key."""
from datetime import datetime

import pandas as pd
import pytest

from app.callbacks import _category_picker
from app.figures import cohort_heatmap
from app.i18n import add_english_terms


def test_accessible_category_picker_keeps_warehouse_key():
    add_english_terms({"perfumaria": "Perfumery"})
    frame = pd.DataFrame({"dimension": ["perfumaria"]})
    details = _category_picker(frame, "category", "en")
    assert details.children[0].children == "Choose a category"
    option = details.children[1].children[0]
    assert option.children == "Perfumery"
    assert option.id == {"type": "category-choice", "key": "perfumaria"}
    assert _category_picker(frame, "product", "en") is None


@pytest.mark.parametrize(("locale", "expected"), [("pt", "0,27%"), ("en", "0.27%")])
def test_cohort_labels_separate_zero_low_and_unobserved(locale, expected):
    first, next_ = datetime(2018, 1, 1), datetime(2018, 2, 1)
    row = lambda month, age, count: (month, age, count, 1500, count / 1500)
    frame = pd.DataFrame(
        [row(first, 0, 1500), row(first, 1, 4), row(first, 2, 0),
         row(next_, 0, 1500), row(next_, 1, 0)],
        columns=["cohort_month", "month_number", "active_customers", "cohort_customers", "retention_rate"],
    )
    heatmap = cohort_heatmap(frame, locale).data[0]
    assert list(heatmap.text[0]) == ["100%", expected, "0%"]
    assert list(heatmap.text[1]) == ["100%", "0%", ""]
    assert list(heatmap.customdata[0][1]) == [4, 1500]
    assert heatmap.hoverongaps is False
