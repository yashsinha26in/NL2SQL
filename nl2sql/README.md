# 🧠 NL2SQL — AI Query Assistant

> Ask questions in plain English. Get SQL queries, charts, and automated email reports.
> 100% local, 100% private — powered by Ollama + llama3.2.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Docker Network                          │
│                                                                 │
│  ┌──────────────────┐       ┌───────────────────────────────┐  │
│  │   Ollama Service │◄──────│      Streamlit App            │  │
│  │   (llama3.2)     │       │                               │  │
│  │   Port: 11434    │       │  ┌─────────────────────────┐  │  │
│  └──────────────────┘       │  │  NL → SQL Generation    │  │  │
│                             │  │  SQL Execution (SQLite) │  │  │
│  ┌──────────────────┐       │  │  Chart Generation       │  │  │
│  │  SQLite Database │◄──────│  │  Email Service (SMTP)   │  │  │
│  │  (retail demo)   │       │  │  APScheduler            │  │  │
│  └──────────────────┘       │  └─────────────────────────┘  │  │
│                             │   Port: 8501                   │  │
│                             └───────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed
- **RAM**: ≥ 8 GB (16 GB recommended for smooth llama3.2 inference)
- **Disk**: ~4 GB for the llama3.2 model
- **CPU**: Any modern x86-64 (Apple M-series also works)

### 1. Clone / Download
```bash
git clone <repo-url>  # or unzip the project folder
cd nl2sql
```

### 2. Configure Email (Optional)
```bash
cp .env.example .env
# Edit .env with your SMTP credentials (Gmail App Password recommended)
```

### 3. Start Everything
```bash
docker compose up --build
```

> **First run** will download the llama3.2 model (~2 GB). This is a one-time step.
> Subsequent starts are instant.

### 4. Open the App
Navigate to **http://localhost:8501** in your browser.

---

## 📁 Project Structure

```
nl2sql/
├── docker-compose.yml       # Orchestrates Ollama + App containers
├── Dockerfile               # Streamlit app image
├── requirements.txt         # Python dependencies
├── .env.example             # Environment variable template
├── README.md
└── app/
    ├── main.py              # Streamlit UI (all tabs)
    ├── database.py          # SQLite schema + sample data generator
    ├── llm_service.py       # Ollama API client (text-to-SQL + answers)
    ├── sql_executor.py      # Safe SQL execution with guards
    ├── chart_service.py     # Plotly chart generation
    ├── email_service.py     # SMTP email with HTML reports
    └── scheduler.py         # APScheduler for automated jobs
```

---

## 🗄️ Sample Database

The app ships with a **Retail Demo Database** (SQLite) populated with ~1,800 orders:

| Table         | Description                              |
|---------------|------------------------------------------|
| `customers`   | 15 customers with tier, city, region     |
| `products`    | 15 products across 6 categories          |
| `categories`  | Electronics, Clothing, Furniture, etc.   |
| `orders`      | 365 days of order data                   |
| `order_items` | Line items per order (qty, price, disc.) |
| `regions`     | North, South, East, West, Central India  |

---

## 🔍 Example Questions

| Question | What it does |
|----------|-------------|
| *Top 5 products by revenue this year?* | Aggregates order_items by product |
| *Monthly sales trend for last 6 months?* | Time-series with line chart |
| *Which customers spent more than ₹50,000?* | Filters high-value customers |
| *Revenue breakdown by region?* | Pie/bar chart by region |
| *How many orders were cancelled last month?* | Status filter + date filter |
| *Average order value by customer tier?* | GROUP BY with JOIN |

---

## ⚙️ Features

### 🔍 Query Tab
1. Type a question → LLM generates SQL → Executes on SQLite
2. View AI-generated natural language **answer**
3. See the generated **SQL** (expandable)
4. Browse **data table** with CSV download
5. Generate **interactive charts** (bar, line, pie, scatter)
6. **Send results by email** instantly

### ⏰ Schedule Tab
- Schedule any query to run at a specific time (e.g., 9 AM Mon–Fri)
- Results automatically emailed to configured recipients
- View, pause, and delete active jobs
- Jobs persist across container restarts (stored in SQLite)

### 📜 History Tab
- All queries from the current session
- Re-run any previous query with one click
- View SQL and answers from past queries

---

## 🤖 LLM Model

| Model | Size | RAM needed | Speed (CPU) |
|-------|------|-----------|-------------|
| **llama3.2** (default) | ~2 GB | 8 GB | ~5–15s/query |
| codellama:7b-instruct | ~4 GB | 8 GB | ~10–20s/query |
| llama3.1:8b | ~5 GB | 16 GB | ~15–30s/query |

To change the model, edit `OLLAMA_MODEL` in `app/llm_service.py`.

To pull a different model manually:
```bash
docker exec nl2sql-ollama ollama pull codellama:7b-instruct
```

---

## 🔧 Connecting Your Own Database

1. Edit `app/database.py` — replace `initialize_database()` with your schema
2. Update `DB_PATH` in `docker-compose.yml` to point to your `.db` file
3. Or switch to PostgreSQL/MySQL by updating `get_connection()` in `database.py`

For PostgreSQL, install `psycopg2` and replace:
```python
import psycopg2
conn = psycopg2.connect(os.environ["DATABASE_URL"])
```

---

## 📧 Email Setup (Gmail)

1. Enable **2-Factor Authentication** on your Google account
2. Go to: https://myaccount.google.com/apppasswords
3. Create an App Password for "Mail"
4. Add to `.env`:
```
SMTP_USER=yourname@gmail.com
SMTP_PASSWORD=xxxx xxxx xxxx xxxx   # 16-char app password
```

---

## 🛑 Stopping the App

```bash
docker compose down          # Stop containers (keep data)
docker compose down -v       # Stop + delete all data/models
```

---

## 🐛 Troubleshooting

| Issue | Fix |
|-------|-----|
| "Ollama not reachable" | Wait 30s after `docker compose up`, or check `docker logs nl2sql-ollama` |
| "Model not pulled" | Run `docker exec nl2sql-ollama ollama pull llama3.2` |
| Slow responses | Normal on CPU — first query warms up the model cache |
| Email not sending | Check SMTP credentials in `.env`, use Gmail App Password |
| Port 8501 in use | Change port in `docker-compose.yml` and re-run |

---

## 📈 Roadmap / Extensions

- [ ] PostgreSQL / MySQL connector support
- [ ] Multi-database selection in UI
- [ ] Export charts as PNG/PDF
- [ ] Slack / Teams notification integration
- [ ] Query templates library
- [ ] Role-based access control

---

*Built with ❤️ using Streamlit, Ollama, SQLite, Plotly, and APScheduler*
