"""Instant answers: common question shapes are answered without the model,
and anything with a filter or an unclear grouping is left to the model."""

import pytest

from app.core.fast_answers import try_fast_answer


@pytest.mark.parametrize(
    "question, code_part",
    [
        ("how many rows are there?", "len(df)"),
        ("How many columns?", "df.shape[1]"),
        ("What is the mean of each numeric column?", "select_dtypes('number').mean()"),
        ("average fare by pclass", "groupby('pclass')['fare'].mean()"),
        ("how many rows per sex", "groupby('sex').size()"),
        ("median age", "df['age'].median()"),
        ("min and max of fare", "agg(['min', 'max'])"),
        ("correlation between fare and age", ".corr(df["),
        ("what correlates with survived", "corr.abs()"),
        ("distribution of sex", "value_counts()"),
        ("missing values per column", "df.isna().sum()"),
        ("how many rows have at least one missing value", "isna().any(axis=1)"),
        ("which columns have missing values", "m[m > 0]"),
        ("how many duplicate rows", "duplicated()"),
        ("describe fare", "describe()"),
    ],
)
def test_common_questions_are_answered_instantly(titanic_df, question, code_part):
    answer = try_fast_answer(titanic_df, question)
    assert answer is not None, question
    assert answer.engine == "rules"
    assert code_part in answer.generated_code


@pytest.mark.parametrize(
    "question",
    [
        "how many passengers are older than 30",
        "average fare where survived is 1",
        "average fare by age group",  # bins, not raw age values
        "top 3 fares",
        "what percentage survived",
        "average income",  # no such column
        "mean of sex",  # not numeric
    ],
)
def test_anything_narrower_goes_to_the_model(titanic_df, question):
    assert try_fast_answer(titanic_df, question) is None


def test_values_come_from_the_data(titanic_df):
    assert try_fast_answer(titanic_df, "how many rows").answer == "7"
    assert try_fast_answer(titanic_df, "max fare").answer == "100"
    table = try_fast_answer(titanic_df, "average fare by pclass").table
    assert table["columns"] == ["pclass", "fare"]
    assert table["rows"][0] == [1, 90.0]
