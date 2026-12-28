"""End-to-end API flow through FastAPI's TestClient (no LLM involved,
except /query, where the engine is replaced by a stub)."""

import io

import pandas as pd

from app.core.llm import LLMStatus
from app.core.nl_query_agent import QueryAnswer


def _upload(client, data: bytes, name: str):
    return client.post("/upload", files={"file": (name, data)})


def test_csv_upload_clean_reset_export_delete(client, csv_bytes):
    body = _upload(client, csv_bytes, "titanic.csv").json()
    dataset_id = body["dataset_id"]
    assert body["needs_sheet_selection"] is False
    assert body["rows"] == 7
    assert body["eda"]["is_cleaned"] is False

    cleaned = client.post(f"/clean/apply/{dataset_id}", json={"column": "age", "method": "median"})
    assert cleaned.status_code == 200
    assert cleaned.json()["applied"]["affected_rows"] == 2
    assert cleaned.json()["eda"]["is_cleaned"] is True

    exported = client.get(f"/export/{dataset_id}")
    assert exported.status_code == 200
    assert 'filename="titanic_cleaned.csv"' in exported.headers["content-disposition"]
    assert pd.read_csv(io.BytesIO(exported.content))["age"].isna().sum() == 0

    reset = client.post(f"/reset/{dataset_id}").json()
    assert reset["eda"]["is_cleaned"] is False
    missing = {m["column"]: m["missing_count"] for m in reset["eda"]["missing_values"]}
    assert missing["age"] == 2

    assert client.delete(f"/dataset/{dataset_id}").status_code == 200
    gone = client.get(f"/eda/{dataset_id}")
    assert gone.status_code == 404
    assert gone.json()["error"] == "dataset_not_found"


def test_multi_sheet_xlsx_requires_selection(client, multi_sheet_xlsx):
    body = _upload(client, multi_sheet_xlsx, "book.xlsx").json()
    dataset_id = body["dataset_id"]
    assert body["needs_sheet_selection"] is True
    assert body["sheets"] == ["passengers", "other"]

    blocked = client.get(f"/eda/{dataset_id}")
    assert blocked.status_code == 400
    assert blocked.json()["error"] == "sheet_selection_required"

    bad = client.post(f"/select-sheet/{dataset_id}", json={"sheet_name": "nope"})
    assert bad.json()["error"] == "invalid_sheet_name"

    ok = client.post(f"/select-sheet/{dataset_id}", json={"sheet_name": "passengers"})
    assert ok.status_code == 200
    assert ok.json()["rows"] == 7


def test_unsupported_file_type(client):
    response = _upload(client, b"hello", "notes.txt")
    assert response.status_code == 400
    assert response.json()["error"] == "unsupported_file_type"


def test_invalid_cleaning_returns_400(client, csv_bytes):
    dataset_id = _upload(client, csv_bytes, "t.csv").json()["dataset_id"]
    response = client.post(f"/clean/apply/{dataset_id}", json={"column": "sex", "method": "mean"})
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_method_for_dtype"


def test_query_route_uses_current_working_df(client, csv_bytes, monkeypatch):
    dataset_id = _upload(client, csv_bytes, "t.csv").json()["dataset_id"]
    client.post(f"/clean/apply/{dataset_id}", json={"column": "age", "method": "drop_rows"})

    seen = {}

    def fake_answer(df, question, engine="cloud"):
        seen["rows"] = len(df)
        return QueryAnswer(answer="5", result_type="number", generated_code="result = len(df)", attempts=1)

    monkeypatch.setattr("app.routers.query.answer_question", fake_answer)
    # A filtered question needs the model (the instant rules step aside).
    response = client.post(f"/query/{dataset_id}", json={"question": "how many rows have age above 30?"})
    assert response.status_code == 200
    assert response.json()["answer"] == "5"
    assert response.json()["engine"] == "cloud"
    assert seen["rows"] == 5


def test_common_questions_skip_the_model_and_repeat_from_cache(client, csv_bytes, monkeypatch):
    dataset_id = _upload(client, csv_bytes, "t.csv").json()["dataset_id"]

    def no_model(*args, **kwargs):
        raise AssertionError("the model must not be called")

    monkeypatch.setattr("app.routers.query.answer_question", no_model)
    monkeypatch.setattr("app.routers.query.build_chat_model", no_model)

    first = client.post(f"/query/{dataset_id}", json={"question": "How many rows?"}).json()
    assert first["engine"] == "rules" and first["answer"] == "7"

    again = client.post(f"/query/{dataset_id}", json={"question": "how many rows"}).json()
    assert again["engine"] == "cache" and again["answer"] == "7"

    # Cleaning changes the data, so the cached answer must not be reused.
    client.post(f"/clean/apply/{dataset_id}", json={"column": "age", "method": "drop_rows"})
    after = client.post(f"/query/{dataset_id}", json={"question": "how many rows"}).json()
    assert after["engine"] == "rules" and after["answer"] == "5"


def test_questions_that_differ_only_in_a_symbol_are_not_mixed_up(client, csv_bytes, monkeypatch):
    dataset_id = _upload(client, csv_bytes, "t.csv").json()["dataset_id"]
    monkeypatch.setattr(
        "app.routers.query.answer_question",
        lambda df, question, engine: QueryAnswer(answer=f"answer to: {question}", result_type="text"),
    )

    for symbol in (">", "<", ">=", "!=", "="):
        question = f"how many rows have age {symbol} 30?"
        reply = client.post(f"/query/{dataset_id}", json={"question": question}).json()
        assert reply["engine"] == "cloud" and reply["answer"] == f"answer to: {question}"

    # Upper case, extra spaces and the question mark still make no difference.
    again = client.post(f"/query/{dataset_id}", json={"question": "How many  rows have Age > 30"}).json()
    assert again["engine"] == "cache" and again["answer"] == "answer to: how many rows have age > 30?"


def test_llm_status_and_warmup_routes(client, monkeypatch):
    loaded = LLMStatus(cloud_configured=True, ollama_running=True, model_installed=True, model_loaded=True)
    monkeypatch.setattr("app.routers.llm.get_status", lambda: loaded)
    monkeypatch.setattr("app.routers.llm.warmup_model", lambda: loaded)

    assert client.get("/llm/status").json()["model_loaded"] is True
    assert client.post("/llm/warmup").json()["model_loaded"] is True


def test_cloud_failure_is_reported_so_the_ui_can_offer_local(client, csv_bytes, monkeypatch):
    from app.core.llm import CloudLLMError

    dataset_id = _upload(client, csv_bytes, "t.csv").json()["dataset_id"]

    def failing(df, question, engine="cloud"):
        raise CloudLLMError("The cloud API key was rejected.")

    monkeypatch.setattr("app.routers.query.answer_question", failing)
    response = client.post(f"/query/{dataset_id}", json={"question": "how many rows have age above 30?"})
    assert response.status_code == 503
    assert response.json() == {"error": "cloud_failed", "message": "The cloud API key was rejected."}


def test_local_engine_is_used_only_when_asked(client, csv_bytes, monkeypatch):
    dataset_id = _upload(client, csv_bytes, "t.csv").json()["dataset_id"]
    seen = {}

    def fake_answer(df, question, engine="cloud"):
        seen["engine"] = engine
        return QueryAnswer(answer="3", result_type="number", generated_code="result = 3", attempts=1)

    monkeypatch.setattr("app.routers.query.answer_question", fake_answer)
    body = {"question": "how many rows have age above 30?", "engine": "local"}
    response = client.post(f"/query/{dataset_id}", json=body).json()
    assert seen["engine"] == "local"
    assert response["engine"] == "local"


def test_missing_cloud_key_raises_cloud_error(monkeypatch):
    import pytest

    from app.core import llm

    monkeypatch.setattr(llm, "CLOUD_API_KEY", "")
    with pytest.raises(llm.CloudLLMError):
        llm.build_chat_model("cloud")
