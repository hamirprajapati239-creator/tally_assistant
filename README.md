# TallyAI — AI-Powered Accounting Assistant

A Django web app that lets you upload Tally exports (CSV/Excel) and ask plain English questions about your business data — no formulas, no pivot tables.

---

## Setup

**Requirements:** Python 3.9+

```bash
# 1. Clone / navigate to project folder
cd tally_assistant

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run database migrations
python manage.py migrate

# 5. Start the server
python manage.py runserver
```

Open http://127.0.0.1:8000 in your browser.

---

## How to use

1. Click **Upload New File** and select a CSV or Excel file (use `sample_data/sales_data.csv` to try it out)
2. Click **Ask AI** on any uploaded file
3. Type a question or click one of the suggestion chips

### Example questions that work well

- `Total sales`
- `Top customers`
- `Outstanding invoices`
- `Monthly trends`
- `GST payable`
- `Best selling products`
- `Sales for last month`
- `Data summary`

---

## Project structure

```
tally_assistant/
├── core/
│   ├── ai_engine.py      # Natural language → pandas query engine
│   ├── views.py          # Django views
│   ├── models.py         # DataFile, QueryLog
│   ├── forms.py          # Upload form
│   └── templates/core/   # HTML templates
├── tally_assistant/
│   ├── settings.py
│   └── urls.py
├── sample_data/
│   └── sales_data.csv    # Test data — 30 sample invoices
├── product_thinking.md   # Part 1, 2, 4 + Bonus
└── requirements.txt
```

---

## Architecture decisions

**Rule-based AI engine** — Instead of calling an LLM for every query, the engine maps keywords to pandas operations. This means it works offline, has zero per-query cost, and is deterministic (same question always gives the same answer). The tradeoff is it handles only known query patterns — an LLM layer can be added later for open-ended questions.

**Column auto-detection** — Tally exports have no standard column naming. The engine scans each uploaded file and matches columns using a candidate list (e.g., "amount", "total", "invoice_amount" all map to the same concept). This makes it work with real exports without any configuration.

**File storage + pandas on demand** — Raw data is kept as files on disk. The engine reads and processes with pandas on each query. For prototype scale (files under 50k rows), this is fast enough. A caching layer (Redis) or a columnar store (DuckDB) would be the natural next step.

**SQLite** — Fine for local development and small deployments. The only database state is file metadata and query history, not the raw financial data itself.
