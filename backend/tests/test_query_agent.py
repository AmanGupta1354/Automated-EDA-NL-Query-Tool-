"""NL-Query engine tests. The LLM is faked, so these check the engine's
own logic: guards, safety, self-correction and result formatting."""

import json

import pandas as pd
import pytest

from app.core.code_safety import CodeExecutionError, UnsafeCodeError, referenced_columns, run_code, validate_code
from app.core.nl_query_agent import NLQueryError, answer_question, describe_schema


def plan(code="", answerable=True, columns=(), explanation="", reason=""):
    return json.dumps(
        {
            "answerable": answerable,
            "columns_used": list(columns),
            "code": code,
            "explanation": explanation,
            "reason": reason,
        }
    )


def review(**verdicts):
    """Reviewer reply: review(fare="stand_in:income", pclass="asked")."""
    columns = []
    for column, verdict in verdicts.items():
        kind, _, missing = verdict.partition(":")
        columns.append({"column": column, "verdict": kind, "missing": missing})
    return json.dumps({"columns": columns})


# ---- happy paths and result types ------------------------------------------


def test_number_answer_comes_from_executed_code(titanic_df, fake_llm):
    llm = fake_llm(plan("result = df['fare'].max()", columns=["fare"], explanation="Max fare."))
    answer = answer_question(titanic_df, "max fare?", llm=llm)
    assert answer.result_type == "number"
    assert answer.answer == "100"
    assert answer.explanation == "Max fare."
    assert answer.columns_used == ["fare"]
    assert answer.attempts == 1


def test_grouped_answer_is_a_structured_table(titanic_df, fake_llm):
    llm = fake_llm(plan("result = df.groupby('pclass')['fare'].mean()", columns=["pclass", "fare"]))
    answer = answer_question(titanic_df, "avg fare by pclass", llm=llm)
    assert answer.result_type == "table"
    assert answer.table["columns"] == ["pclass", "fare"]
    assert answer.table["rows"] == [[1, 90.0], [2, 25.0], [3, 8.0]]
    assert answer.table["truncated"] is False


def test_float_formatting(titanic_df, fake_llm):
    llm = fake_llm(plan("result = df['fare'].mean()", columns=["fare"]))
    assert answer_question(titanic_df, "mean fare", llm=llm).answer == "36.29"


def test_large_table_is_truncated(fake_llm):
    import pandas as pd

    df = pd.DataFrame({"x": range(250)})
    llm = fake_llm(plan("result = df", columns=["x"]))
    table = answer_question(df, "show all", llm=llm).table
    assert table["total_rows"] == 250
    assert len(table["rows"]) == 100
    assert table["truncated"] is True


# ---- hallucination guards ----------------------------------------------------


def test_model_can_decline(titanic_df, fake_llm):
    llm = fake_llm(plan(answerable=False, reason="There is no salary column."))
    answer = answer_question(titanic_df, "average salary?", llm=llm)
    assert answer.result_type == "unanswerable"
    assert "salary" in answer.answer
    assert answer.generated_code is None


def test_stand_in_column_is_caught_by_reviewer(titanic_df, fake_llm):
    # The planner answers "average income" with the fare column; the
    # reviewer flags it, and the code is never run.
    llm = fake_llm(
        plan("result = df['fare'].mean()", columns=["fare"]),
        review(fare="stand_in:income"),
    )
    answer = answer_question(titanic_df, "What is the average income?", llm=llm)
    assert answer.result_type == "unanswerable"
    assert "'income'" in answer.answer and "'fare'" in answer.answer
    assert "pclass" in answer.answer  # lists what IS available
    assert "income" in llm.calls[1][0].content  # reviewer saw the question


def test_synonym_column_passes_review(titanic_df, fake_llm):
    llm = fake_llm(
        plan("result = df.groupby('sex')['fare'].mean()", columns=["sex", "fare"]),
        review(sex="asked", fare="asked"),
    )
    answer = answer_question(titanic_df, "average ticket price by gender", llm=llm)
    assert answer.result_type == "table"
    assert len(llm.calls) == 2


def test_columns_named_in_question_skip_review(titanic_df, fake_llm):
    llm = fake_llm(plan("result = df.groupby('sex')['fare'].mean()", columns=["sex", "fare"]))
    answer_question(titanic_df, "mean fare by sex", llm=llm)
    assert len(llm.calls) == 1  # no reviewer call


def test_unreadable_review_fails_open(titanic_df, fake_llm):
    llm = fake_llm(plan("result = df['fare'].max()", columns=["fare"]), "not json")
    assert answer_question(titanic_df, "most expensive ticket", llm=llm).answer == "100"


def test_review_selection():
    from app.core.nl_query_agent import columns_needing_review

    cols = ["pclass", "fare", "PassengerId", "home_dest"]
    assert columns_needing_review("max fare per class", cols) == ["pclass", "PassengerId", "home_dest"]
    assert columns_needing_review("count by passenger id and destination", cols) == ["pclass", "fare"]
    assert columns_needing_review("total fares", cols)[1:] == ["PassengerId", "home_dest"]
    # "average" contains "age" but does not name the age column.
    assert columns_needing_review("average height", ["age"]) == ["age"]


def test_boolean_mask_is_sent_back_for_aggregation(titanic_df, fake_llm):
    llm = fake_llm(
        plan("result = (df['sex'] == 'female') & (df['survived'] == 1)", columns=["sex", "survived"]),
        plan("result = int(((df['sex'] == 'female') & (df['survived'] == 1)).sum())", columns=["sex", "survived"]),
    )
    answer = answer_question(titanic_df, "how many with sex female survived", llm=llm)
    assert answer.answer == "3"
    assert answer.attempts == 2
    assert "True/False" in llm.calls[1][-1].content


def test_positional_index_is_not_shown_as_a_column(titanic_df, fake_llm):
    llm = fake_llm(plan("result = df.nlargest(2, 'fare')[['fare']]", columns=["fare"]))
    table = answer_question(titanic_df, "top 2 fares", llm=llm).table
    assert table["columns"] == ["fare"]
    assert table["rows"] == [[100.0], [80.0]]


def test_unknown_column_is_sent_back_then_declined(titanic_df, fake_llm):
    llm = fake_llm(
        plan("result = df['salary'].mean()", columns=["salary"]),
        plan(answerable=False, reason="No salary column."),
    )
    answer = answer_question(titanic_df, "average salary?", llm=llm)
    assert answer.result_type == "unanswerable"
    feedback = llm.calls[1][-1].content
    assert "salary" in feedback and "do not exist" in feedback


def test_column_read_in_code_but_not_declared_is_caught(titanic_df, fake_llm):
    llm = fake_llm(
        plan("result = df['height'].mean()", columns=["age"]),
        plan("result = df['age'].mean()", columns=["age"]),
    )
    answer = answer_question(titanic_df, "mean age", llm=llm)
    assert answer.attempts == 2
    assert answer.result_type == "number"


# ---- self-correction ----------------------------------------------------------


def test_runtime_error_is_fed_back_and_fixed(titanic_df, fake_llm):
    llm = fake_llm(
        plan("result = df['fare'].average()", columns=["fare"]),
        plan("result = df['fare'].mean()", columns=["fare"]),
    )
    answer = answer_question(titanic_df, "mean fare", llm=llm)
    assert answer.attempts == 2
    assert "AttributeError" in llm.calls[1][-1].content


def test_invalid_json_is_retried(titanic_df, fake_llm):
    llm = fake_llm("Sure! The answer is 7.", plan("result = len(df)"))
    assert answer_question(titanic_df, "rows?", llm=llm).answer == "7"


def test_gives_up_after_max_attempts(titanic_df, fake_llm):
    bad = plan("result = 1 / 0")
    with pytest.raises(NLQueryError, match="3 attempts"):
        answer_question(titanic_df, "x", llm=fake_llm(bad, bad, bad))


def test_empty_question(titanic_df, fake_llm):
    with pytest.raises(NLQueryError):
        answer_question(titanic_df, "   ", llm=fake_llm())


# ---- safety ---------------------------------------------------------------------


def test_generated_code_cannot_mutate_working_df(titanic_df, fake_llm):
    before = titanic_df.copy()
    llm = fake_llm(plan("df['fare'] = 0\nresult = df['fare'].sum()", columns=["fare"]))
    assert answer_question(titanic_df, "x", llm=llm).answer == "0"
    assert titanic_df.equals(before)


@pytest.mark.parametrize(
    "code",
    [
        "import os\nresult = 1",
        "result = __import__('os')",
        "result = open('x.txt').read()",
        "df.to_csv('out.csv')\nresult = 1",
        "result = pd.read_csv('secret.csv')",
        "result = df.__class__",
        "result = eval('1+1')",
        "result = getattr(df, 'to_csv')",
        "while True:\n    pass",
    ],
)
def test_unsafe_code_is_rejected(code):
    with pytest.raises(UnsafeCodeError):
        validate_code(code)


@pytest.mark.parametrize(
    "code",
    [
        # Modules inside pandas and numpy lead to os, or run code from a string.
        "result = pd.io.common.os.getcwd()",
        "result = np.f2py.os.getcwd()",
        "np.testing.runstring('x = 1', {})\nresult = 1",
        "p = pd\nresult = p.DataFrame()",
        "for m in [np]:\n    result = m.testing",
        # These read a string as code, or as the path to an attribute.
        "result = df.eval('@pd.io')",
        "result = df.query('@pd.io.common.os.getcwd() != 1')",
        "result = '{0.__init__.__globals__}'.format(df)",
        "result = '{0[a]}'.format(df)",
        "result = '{:{0.size}}'.format(df)",
        "result = str.format('{0.size}', df)",
        "text = '{0.size}'\nresult = text.format(df)",
        # pandas looks up a function given by name, so the name needs the same check.
        "result = df.agg('to_csv', path_or_buf='x.csv')",
        "result = df.agg(['mean', 'eval'])",
        "result = df.agg({'age': 'to_csv'})",
        "result = df.agg('__getattribute__', 0, '__class__')",
        "result = df.agg('ev' + 'al', expr='1')",
        "name = 'eval'\nresult = df.agg(name, expr='1')",
        "f = df.agg\nresult = f('eval', expr='1')",
        "result = df.apply(pd.Series.agg, func='eval')",
        "result = df.groupby('sex')['age'].filter('to_csv', True, 'x.csv')",
        "result = df.pivot_table(index='sex', aggfunc='to_csv')",
        "result = df.pivot_table('age', 'sex', None, 'to_csv')",
        # Reading an attribute without a dot.
        "match df:\n    case pd.DataFrame(eval=f):\n        result = f('1')",
        "g = (1 for _ in [1])\nresult = g.gi_frame.f_back.f_globals",
        # Other ways to write a file.
        "result = pd.ExcelWriter('x.xlsx')",
        "np.savez('x.npz', a=1)\nresult = 1",
        "result = np.memmap('x.bin', mode='w+', shape=2)",
        "df.to_string('x.txt')\nresult = 1",
        "df['age'].values.dump('x.pkl')\nresult = 1",
    ],
)
def test_ways_around_the_check_are_rejected(code):
    with pytest.raises(UnsafeCodeError):
        validate_code(code)


@pytest.mark.parametrize(
    "code",
    [
        "result = df.groupby('sex')['age'].agg(['mean', 'max'])",
        "result = df.groupby('sex').agg(oldest=('age', 'max'), rows=('age', 'count'))",
        "result = df.groupby('sex').agg({'age': ['mean', 'std'], 'fare': np.mean})",
        "result = df.agg({c: 'mean' for c in ['age', 'fare']})",
        "result = df.pivot_table(index='sex', columns='survived', values='fare', aggfunc='mean')",
        "result = df[['age', 'fare']].apply(pd.to_numeric, errors='coerce').mean()",
        "result = df['sex'].dropna().apply(str.upper).value_counts()",
        "result = df['sex'].dropna().apply(len).max()",
        "result = df[['age', 'fare']].apply(sum, axis=0)",
        "result = df['fare'].map('{:,.2f}'.format)",
        "result = df.groupby('sex')['age'].transform('mean')",
        "result = df.filter(['age', 'fare']).mean()",
        "result = df.filter(like='a').shape[1]",
        "result = df.groupby(pd.cut(df['age'], [0, 18, 100]), observed=True)['survived'].mean()",
        "result = pd.crosstab(df['sex'], df['survived'], normalize='index')",
        "result = float(np.percentile(df['fare'].dropna(), 90))",
        "result = np.where(df['age'] > 30, 'old', 'young').tolist()",
        "result = float(np.sqrt(np.log1p(df['fare']).var()))",
        "result = df.select_dtypes(include=np.number).corr().round(2)",
        "low, high = df['fare'].quantile([0.25, 0.75])\nresult = int(((df['fare'] > low) & (df['fare'] < high)).sum())",
        "total = 0\nfor value in df['fare'].dropna():\n    if value > 10:\n        total += value\nresult = total",
        "best = df.loc[df['fare'].idxmax()]\nresult = f\"{best['sex']} paid {best['fare']:.2f}\"",
    ],
)
def test_ordinary_analysis_still_runs(code, titanic_df):
    run_code(code, titanic_df)


def test_unsafe_code_from_model_is_never_executed(titanic_df, fake_llm, tmp_path):
    target = tmp_path / "leak.csv"
    llm = fake_llm(
        plan(f"df.to_csv({str(target)!r})\nresult = 1"),
        plan("result = len(df)"),
    )
    answer_question(titanic_df, "x", llm=llm)
    assert not target.exists()


def test_allowed_pandas_helpers_pass_validation():
    validate_code("result = pd.to_datetime(df['d']).dt.year.value_counts().to_dict()")


def test_timeout(titanic_df):
    with pytest.raises(CodeExecutionError, match="longer than"):
        run_code("result = sum(i for i in range(10**12))", titanic_df, timeout=0.2)


def test_missing_result_variable(titanic_df):
    with pytest.raises(CodeExecutionError, match="result"):
        run_code("x = 1", titanic_df)


def test_referenced_columns_ignores_non_df_keys():
    tree = validate_code(
        "s = df.groupby('sex')['survived'].mean()\nresult = s['male']"
    )
    assert referenced_columns(tree) == {"sex", "survived"}


def test_schema_lists_columns_types_and_missing(titanic_df):
    schema = describe_schema(titanic_df)
    assert "'age' (float64, 2 missing)" in schema
    assert "'sex'" in schema


def test_per_column_series_keeps_column_names():
    from app.core.nl_query_agent import format_result

    df = pd.DataFrame({"a": [1.0, 3.0], "b": [10.0, 20.0]})
    result_type, _, table = format_result(df.mean())
    assert result_type == "table"
    assert table["columns"] == ["label", "value"]
    assert [row[0] for row in table["rows"]] == ["a", "b"]


def test_filtered_rows_drop_positional_index():
    from app.core.nl_query_agent import format_result

    df = pd.DataFrame({"a": [1, 5, 9]})
    _, _, table = format_result(df[df["a"] > 2])
    assert table["columns"] == ["a"]
