# Automated EDA + NL-Query Tool for Tabular Datasets

Built for people starting out in machine learning who open a dataset and wonder *what is this data, what's wrong with it, and which model should I use?* Upload a CSV or Excel file and you get:
- an instant statistical profile;
- an **ML Guide** that names the problem type, flags data traps, lays out the preparation steps and trains baseline models to show which one works on *your* data;
- guided cleaning;
- plain-English questions about the data. Common questions (counts, averages, group-bys, correlations, missing values) are answered instantly by rules, with no model call. Everything else goes to a **fast cloud model** (Groq API) that writes pandas code, which is checked, run in a restricted runner and returned as a number or a table. The data itself stays on the server: the model only sees the question, column names and a few sample values. If the cloud model fails, the app offers a **local model (Ollama)** and loads it only if you say yes.

---
[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/AmanGupta1354/Automated-EDA-NL-Query-Tool-)
## Features

- **Automated EDA** — on upload: column type detection, summary stats, missing values, correlation matrix, histograms, top categorical values.
- **ML Guide** — pick the column to predict (one is suggested) and get:
  - **the problem type**: binary or multiclass classification, or regression, with the class balance;
  - **data checks, most important first**, each with what to do about it. They cover beginner traps a normal EDA misses: zeros that really mean "missing" (Glucose = 0 in the Pima diabetes data), class imbalance, possible target leakage, ID columns, duplicates, skew, outliers, collinear features and too few rows per feature;
  - **an ordered preprocessing plan** and **which metric to judge by**, and why (ROC-AUC instead of accuracy on imbalanced data);
  - **models to try**, each with a reason and a "watch out";
  - **real cross-validated baseline scores** for Logistic/Linear Regression, Random Forest and Gradient Boosting against a do-nothing dummy model, computed on your data;
  - **runnable scikit-learn starter code** reproducing the best baseline;
  - **"Explain this in plain English"**: the model rewrites the analysis for a beginner, streamed as it writes. It is given only the computed facts, so it can't invent numbers.
  - **an encoder / scaler for every column**: StandardScaler, RobustScaler (outliers), log + scale (long tails), one-hot, ordinal (ordered categories like Low < Medium < High) or target encoding (many categories), each with the reason. The baselines and starter code use exactly this plan.
- **Guided cleaning with suggestions** — each column with gaps (or zeros that mean "missing") gets a suggested method and why: mark zeros as missing, median for skewed data, mean for symmetric data, KNN when the column is related to others, "Unknown" for categories with many gaps, drop rows or drop the column. Every alternative says when it would be the better choice. Nothing changes until you confirm.
- **A chat limited to your data and ML**. Each question is routed:
  | Question | Answered by |
  |---|---|
  | "average Glucose by Outcome" | NL-Query engine (pandas code, run safely) |
  | "which model should I use?" | ML Guide baselines |
  | "which encoder / scaler for City?" | ML Guide encoding plan |
  | "how should I fill missing Insulin?", "mean or median for Age?" | clean advisor |
  | "what is the median?", "one-hot vs label encoding?" | built-in ML notes (about 50 topics, instant, with an "in your data" example) |
  | other ML / statistics questions | the model as a tutor |
  | anything else | politely declined |

  Most questions are routed by rules, at no LLM cost. Only questions the rules can't place cost one classifier call.
- **Guided cleaning** — per-column mean, median, KNN, mode, constant fill or row drop. Nothing is cleaned automatically; every action is confirmed first.
- **NL-Query** — plain-English questions answered by generated pandas code:
  - **Grounded answers.** The answer is the return value of the executed code, never the model's prose. Grouped results come back as real tables.
  - **Refuses instead of guessing.** The planner must declare whether the question is answerable. A second, narrow *reviewer* call then checks every column whose name does not appear in the question. It catches stand-ins, such as "average income" answered with a `fare` column, and the engine replies "can't answer from this dataset" with the columns that do exist.
  - **Self-correction.** Unknown columns, invalid JSON and runtime errors are sent back to the model, which gets up to 3 attempts.
  - **Restricted execution.** A static AST check blocks imports, dunder access, `eval`/`open` and pandas file I/O, and only allows a fixed list of pandas and NumPy functions. Code runs on a copy of the data, with a builtin whitelist and an enforced timeout.
  - **Transparent.** Every answer shows the generated code, the columns used, the time taken and the number of attempts.
- **Cloud first, local on request** — if the cloud model fails (no key, rate limit, no internet), Sprout asks whether to switch to the local model, shows a loader while it loads, and re-runs your question. Nothing local is loaded before you agree.
- **Multi-sheet Excel**, **full reset** to the original upload, and **export** in the uploaded format.

NL-Query is not semantic search: no embeddings or vector similarity are involved.

---

## Tech Stack

| Layer      | Technology |
|------------|------------|
| Frontend   | React 19 (JavaScript), Vite, Tailwind CSS v4, Recharts |
| Backend    | FastAPI, Uvicorn, Pandas, scikit-learn (KNN imputation) |
| LLM        | Cloud: Groq (`CLOUD_MODEL`, default `openai/gpt-oss-120b`) via `langchain-groq`. Fallback: Ollama via `langchain-ollama`. JSON-mode structured output for both |
| Tests      | pytest, FastAPI TestClient, a fake LLM for deterministic agent tests |
| File types | CSV, Excel (`.xlsx`), including multi-sheet files |

---

## How NL-Query works

```
question + dataframe schema (column names, dtypes, missing counts, sample values)
   │
   ▼
planner LLM (JSON mode) ──► {answerable, columns_used, code, explanation}
   │
   ├─ answerable = false ───────────────────────► "can't answer" + reason
   ├─ unknown column / bad JSON / unsafe code ──► error fed back to the LLM (max 3 attempts)
   ▼
reviewer LLM, only for columns not named in the question
   ├─ column is a stand-in ─────────────────────► "can't answer" + available columns
   ▼
AST safety check ─► restricted exec on a copy of df (builtin whitelist, timeout)
   │
   ▼
result object ─► number | table {columns, rows} | text
```

Code: [`nl_query_agent.py`](backend/app/core/nl_query_agent.py), [`code_safety.py`](backend/app/core/code_safety.py), [`llm.py`](backend/app/core/llm.py).

---

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js 20+
- A free [Groq](https://console.groq.com) API key
- Optional, for the local fallback: [Ollama](https://ollama.com)

### 1. Add the API key

Create `backend/.env`:

```env
GROQ_API_KEY=gsk_...
```

(`grok_api_key` is also accepted.) For the optional local fallback, run `ollama pull llama3.1`; any Ollama model works, set `NL_QUERY_MODEL` to switch.

### 2. Backend

```bash
cd backend
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

### Configuration (optional)

Create `backend/.env` to override the defaults:

```env
CLOUD_MODEL=openai/gpt-oss-120b   # any chat model your Groq key can use
CLOUD_REASONING_EFFORT=low        # empty for models without a reasoning setting
NL_QUERY_MODEL=llama3.1           # local fallback
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_KEEP_ALIVE=30m        # how long the model stays loaded after the last question
OLLAMA_NUM_CTX=8192          # context window used by both warm-up and queries
FRONTEND_ORIGINS=http://localhost:5173
```

### Tests

```bash
cd backend
pytest
```

The agent tests use a fake LLM, so they run without Ollama (and in CI).

### Evaluation

[`evals/run_eval.py`](backend/evals/run_eval.py) scores the engine against a real model on 18 questions with known answers. The categories are table facts, aggregation, filtering, grouping, synonyms and refusals (questions about data the table does not have). It reports accuracy per category and latency, so you can compare models:

```bash
cd backend
python -m evals.run_eval                    # cloud model
python -m evals.run_eval --engine local     # local fallback
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/upload` | Upload a CSV/XLSX file; returns `dataset_id`, sheet list (multi-sheet XLSX) or the EDA report |
| `POST` | `/select-sheet/{dataset_id}` | (XLSX only) Pick the active sheet; returns the EDA report |
| `GET`  | `/eda/{dataset_id}` | EDA report for the current working data |
| `POST` | `/clean/apply/{dataset_id}` | Apply a confirmed cleaning action; returns the updated EDA |
| `POST` | `/reset/{dataset_id}` | Restore the original upload |
| `POST` | `/query/{dataset_id}` | Ask an NL-Query question; returns `answer`, `result_type` (`number`/`table`/`text`/`unanswerable`), `table`, `generated_code`, `columns_used`, `attempts`, `duration_ms` |
| `GET`  | `/export/{dataset_id}` | Download the current data in the uploaded format |
| `DELETE` | `/dataset/{dataset_id}` | Clear the session |
| `POST` | `/guide/{dataset_id}` | ML Guide report for `{"target": "<column>"}` (or the suggested target); cached until the data changes |
| `GET`  | `/clean/suggest/{dataset_id}` | Suggested cleaning method, reason and alternatives per column |
| `POST` | `/guide/{dataset_id}/explain` | Plain-English explanation of the report, streamed as text |
| `GET`  | `/llm/status` | Is a cloud key set; is the local fallback running, installed, loaded |
| `POST` | `/llm/warmup` | Load the model into memory |

Errors use one shape: `{"error": "<code>", "message": "<text>"}`. A cloud model failure is a 503 with `cloud_failed` (the UI then offers the local model); a local model problem is a 503 with `llm_unavailable`.

---

## Project Structure

```
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, routers
│   │   ├── config.py            # settings from env / .env
│   │   ├── models.py            # Pydantic request/response schemas
│   │   ├── exceptions.py        # exception -> {error, message} handlers
│   │   ├── session_store.py     # in-memory original_df / working_df per dataset
│   │   ├── core/
│   │   │   ├── eda.py           # profiling engine
│   │   │   ├── cleaning.py      # guided cleaning methods
│   │   │   ├── file_io.py       # CSV/XLSX read and export
│   │   │   ├── ml_guide.py      # problem type, data checks, baselines, starter code
│   │   │   ├── feature_plan.py  # encoder / scaler per column
│   │   │   ├── clean_advisor.py # suggested cleaning method per column
│   │   │   ├── chat_router.py   # routes chat questions, keeps them on topic
│   │   │   ├── ml_knowledge.py  # built-in notes on ML / statistics concepts
│   │   │   ├── guide_explainer.py # plain-English explanation, "which model?" routing
│   │   │   ├── nl_query_agent.py# NL-Query pipeline
│   │   │   ├── code_safety.py   # AST checks + restricted runner
│   │   │   └── llm.py           # cloud + local engines, status, warm-up
│   │   └── routers/             # upload, eda, cleaning, guide, query, export, session, llm
│   ├── tests/                   # pytest suite (fake LLM, no Ollama needed)
│   ├── evals/run_eval.py        # accuracy eval against a real model
│   ├── requirements.txt
│   └── requirements-dev.txt
└── frontend/
    └── src/
        ├── api/client.js        # fetch wrappers
        ├── hooks/               # useDatasetSession, useMlGuide, useModelStatus
        └── components/          # upload, eda, guide, cleaning, query, shared
```

---

## Design Decisions

- **Single dataset per session, in memory.** `original_df` is kept untouched for reset; `working_df` is what cleaning changes and what EDA and NL-Query read.
- **No per-step undo.** Only a full reset.
- **Cleaning is never automatic.** Every change needs explicit confirmation.
- **A custom pipeline instead of LangChain's pandas agent.** The deprecated `create_pandas_dataframe_agent` let the model answer in prose, so result types had to be guessed, and small local models used it to answer about columns that don't exist. The structured plan → validate → review → execute → self-correct pipeline fixes both problems. It needs one planner call (plus a short reviewer call only when a column isn't named in the question) instead of a multi-step ReAct loop.
- **The ML Guide's facts are deterministic.** Problem type, checks, scores and code come from pandas and scikit-learn. The LLM only rephrases them, so a beginner never gets a hallucinated accuracy number.
- **Why a separate reviewer.** Asked to plan, map columns and write code in one reply, an 8B model still swapped in similar columns. A focused yes/no review per column is a much easier task for a small model, and it only runs when needed.

## Security Notes

NL-Query executes model-written Python. The AST check, builtin whitelist, data copy and timeout remove the realistic failure modes (writing files, imports, infinite loops, mutating your data), but a CPython `exec` is not a true sandbox. For anything beyond local, single-user use, run the code in a separate process or container with resource limits.

---

## License

MIT
