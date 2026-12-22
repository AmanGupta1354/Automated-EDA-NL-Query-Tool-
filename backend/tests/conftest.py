from __future__ import annotations

import io

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def titanic_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "pclass": [1, 1, 2, 2, 3, 3, 3],
            "sex": ["female", "male", "female", None, "male", "female", "male"],
            "fare": [80.0, 100.0, 20.0, 30.0, 7.0, 8.0, 9.0],
            "age": [38.0, 35.0, np.nan, 27.0, 22.0, np.nan, 4.0],
            "survived": [1, 0, 1, 0, 0, 1, 0],
        }
    )


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def csv_bytes(titanic_df) -> bytes:
    return titanic_df.to_csv(index=False).encode("utf-8")


@pytest.fixture
def multi_sheet_xlsx(titanic_df) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        titanic_df.to_excel(writer, index=False, sheet_name="passengers")
        pd.DataFrame({"a": [1, 2]}).to_excel(writer, index=False, sheet_name="other")
    return buffer.getvalue()


class FakeLLM:
    """Stands in for ChatOllama: returns canned replies in order and
    records the messages it was sent."""

    def __init__(self, *replies: str):
        self.replies = list(replies)
        self.calls: list[list] = []

    def invoke(self, messages):
        self.calls.append(list(messages))
        if not self.replies:
            raise AssertionError("FakeLLM ran out of replies")

        class Reply:
            content = self.replies.pop(0)

        return Reply()


@pytest.fixture
def fake_llm():
    return FakeLLM
