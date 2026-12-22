import json

import numpy as np
import pandas as pd

from app.core.eda import profile_dataframe


def test_shape_types_and_missing(titanic_df):
    report = profile_dataframe(titanic_df)
    assert report["shape"] == {"rows": 7, "columns": 5}
    assert set(report["column_types"]["numeric"]) == {"pclass", "fare", "age", "survived"}
    assert report["column_types"]["categorical"] == ["sex"]

    missing = {m["column"]: m["missing_count"] for m in report["missing_values"]}
    assert missing["age"] == 2
    assert missing["sex"] == 1


def test_numeric_summary_values(titanic_df):
    report = profile_dataframe(titanic_df)
    fare = next(s for s in report["numeric_summary"] if s["column"] == "fare")
    assert fare["max"] == 100.0
    assert fare["min"] == 7.0
    assert sum(fare["histogram"]["counts"]) == 7


def test_report_is_strict_json_even_with_nan_and_constant_columns():
    df = pd.DataFrame({"constant": [1.0, 1.0, 1.0], "x": [1.0, np.nan, 3.0], "empty": [np.nan] * 3})
    report = profile_dataframe(df)
    json.dumps(report, allow_nan=False)  # raises if any NaN/inf leaked through


def test_datetime_strings_are_detected():
    df = pd.DataFrame({"when": ["2024-01-01", "2024-02-15", "2024-03-30"], "v": [1, 2, 3]})
    assert profile_dataframe(df)["column_types"]["datetime"] == ["when"]


def test_duplicates_and_bool_as_categorical():
    df = pd.DataFrame({"flag": [True, False, True], "n": [1, 2, 3]})
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    report = profile_dataframe(df)
    assert report["duplicate_rows"] == 1
    assert "flag" in report["column_types"]["categorical"]


def test_profile_does_not_mutate(titanic_df):
    before = titanic_df.copy()
    profile_dataframe(titanic_df)
    assert titanic_df.equals(before)
