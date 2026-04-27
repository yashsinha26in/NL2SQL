# ── NL2SQL Streamlit App ──────────────────────────────────────────────────────
FROM python:3.11-slim

LABEL maintainer="nl2sql-app"
LABEL description="NL2SQL AI Query Assistant — Streamlit + Ollama"

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./

# Create data directory
RUN mkdir -p /app/data

# Streamlit config
RUN mkdir -p ~/.streamlit && cat > ~/.streamlit/config.toml << 'EOF'
[server]
port = 8501
headless = true
enableCORS = false
enableXsrfProtection = false

[theme]
base = "dark"
primaryColor = "#6366f1"
backgroundColor = "#0a0f1e"
secondaryBackgroundColor = "#111827"
textColor = "#e2e8f0"

[browser]
gatherUsageStats = false
EOF

# Expose port
EXPOSE 8501

# Entrypoint: init DB then launch Streamlit
CMD ["sh", "-c", "python database.py && streamlit run main.py --server.address=0.0.0.0"]
