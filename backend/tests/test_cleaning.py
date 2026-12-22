import pytest

from app.core.cleaning import CleaningError, apply_cleaning_method


def test_mean_fills_missing_and_counts_rows(titanic_df):
    result = apply_cleaning_method(titanic_df, "age", "mean")
    assert result.affected_rows == 2
    assert result.df["age"].isna().sum() == 0
    assert result.df.loc[2, "age"] == pytest.approx(titanic_df["age"].mean())


def test_median_fill(titanic_df):
    result = apply_cleaning_method(titanic_df, "age", "median")
    assert result.df.loc[5, "age"] == titanic_df["age"].median()


def test_input_dataframe_is_never_mutated(titanic_df):
    before = titanic_df.copy()
    apply_cleaning_method(titanic_df, "age", "mean")
    apply_cleaning_method(titanic_df, "sex", "drop_rows")
    assert titanic_df.equals(before)


def test_knn_fills_only_target_column(titanic_df):
    result = apply_cleaning_method(titanic_df, "age", "knn")
    assert result.df["age"].isna().sum() == 0
    assert result.df["fare"].equals(titanic_df["fare"])


def test_constant_numeric_requires_number(titanic_df):
    assert apply_cleaning_method(titanic_df, "age", "constant", "0").df.loc[2, "age"] == 0
    with pytest.raises(CleaningError) as exc:
        apply_cleaning_method(titanic_df, "age", "constant", "abc")
    assert exc.value.code == "invalid_value"


def test_constant_requires_value(titanic_df):
    with pytest.raises(CleaningError) as exc:
        apply_cleaning_method(titanic_df, "sex", "constant", "")
    assert exc.value.code == "missing_value"


def test_mode_on_categorical(titanic_df):
    result = apply_cleaning_method(titanic_df, "sex", "mode")
    assert result.affected_rows == 1
    assert result.df.loc[3, "sex"] in {"male", "female"}


def test_drop_rows_resets_index(titanic_df):
    result = apply_cleaning_method(titanic_df, "age", "drop_rows")
    assert len(result.df) == 5
    assert list(result.df.index) == list(range(5))


@pytest.mark.parametrize(
    ("column", "method", "code"),
    [
        ("missing_col", "mean", "column_not_found"),
        ("age", "magic", "invalid_method"),
        ("sex", "mean", "invalid_method_for_dtype"),
        ("age", "mode", "invalid_method_for_dtype"),
    ],
)
def test_invalid_requests(titanic_df, column, method, code):
    with pytest.raises(CleaningError) as exc:
        apply_cleaning_method(titanic_df, column, method)
    assert exc.value.code == code
