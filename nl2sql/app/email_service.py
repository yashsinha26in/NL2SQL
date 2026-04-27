"""
email_service.py - Sends query results via SMTP email with an HTML report.
"""
import os
import io
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
from typing import Optional
import pandas as pd

logger = logging.getLogger(__name__)

# SMTP config from environment variables
SMTP_HOST     = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT     = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER     = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM     = os.environ.get("SMTP_FROM", SMTP_USER)


def _build_html_report(
    question: str, sql: str, rows: list[dict], answer: str
) -> str:
    """Build a styled HTML email body."""
    df = pd.DataFrame(rows)
    table_html = df.head(50).to_html(
        index=False,
        classes="data-table",
        border=0,
        na_rep="—",
    )

    timestamp = datetime.now().strftime("%d %b %Y, %I:%M %p")
    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; background:#0f172a; color:#e2e8f0; margin:0; padding:20px; }}
  .card {{ background:#1e293b; border-radius:12px; padding:24px; margin-bottom:16px; }}
  h1 {{ color:#6366f1; font-size:22px; margin:0 0 4px; }}
  .sub {{ color:#94a3b8; font-size:13px; }}
  .label {{ color:#6366f1; font-weight:600; font-size:13px; text-transform:uppercase; letter-spacing:.05em; }}
  .question {{ font-size:16px; color:#f1f5f9; margin:8px 0; }}
  .sql {{ background:#0f172a; border:1px solid #334155; border-radius:8px; padding:12px;
           font-family:monospace; font-size:13px; color:#38bdf8; white-space:pre-wrap; }}
  .answer {{ font-size:15px; line-height:1.6; color:#cbd5e1; }}
  .data-table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  .data-table th {{ background:#334155; color:#6366f1; padding:10px 12px; text-align:left; }}
  .data-table td {{ padding:8px 12px; border-bottom:1px solid #1e293b; color:#e2e8f0; }}
  .data-table tr:hover td {{ background:#273548; }}
  .footer {{ color:#475569; font-size:12px; text-align:center; margin-top:20px; }}
</style>
</head>
<body>
  <div class="card">
    <h1>📊 NL2SQL Query Report</h1>
    <p class="sub">Generated on {timestamp}</p>
  </div>

  <div class="card">
    <p class="label">Question</p>
    <p class="question">{question}</p>
  </div>

  <div class="card">
    <p class="label">Answer</p>
    <p class="answer">{answer.replace(chr(10), "<br>")}</p>
  </div>

  <div class="card">
    <p class="label">SQL Query</p>
    <div class="sql">{sql}</div>
  </div>

  <div class="card">
    <p class="label">Data ({len(rows)} rows{", showing first 50" if len(rows)>50 else ""})</p>
    {table_html}
  </div>

  <p class="footer">Sent by NL2SQL Automation System • This is an automated report.</p>
</body>
</html>
"""


def send_report(
    recipients: list[str],
    subject: str,
    question: str,
    sql: str,
    rows: list[dict],
    answer: str,
    attach_csv: bool = True,
) -> tuple[bool, str]:
    """
    Send the query results as an HTML email with optional CSV attachment.

    Returns (success: bool, message: str)
    """
    if not SMTP_USER or not SMTP_PASSWORD:
        return False, (
            "SMTP credentials not configured. "
            "Set SMTP_USER and SMTP_PASSWORD in your .env file."
        )

    if not recipients:
        return False, "No recipients specified."

    try:
        msg = MIMEMultipart("mixed")
        msg["From"]    = SMTP_FROM or SMTP_USER
        msg["To"]      = ", ".join(recipients)
        msg["Subject"] = subject

        html_body = _build_html_report(question, sql, rows, answer)
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        if attach_csv and rows:
            df = pd.DataFrame(rows)
            csv_buf = io.StringIO()
            df.to_csv(csv_buf, index=False)
            csv_data = csv_buf.getvalue().encode("utf-8")
            attachment = MIMEBase("application", "octet-stream")
            attachment.set_payload(csv_data)
            encoders.encode_base64(attachment)
            fname = f"query_results_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
            attachment.add_header("Content-Disposition", f'attachment; filename="{fname}"')
            msg.attach(attachment)

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_FROM or SMTP_USER, recipients, msg.as_string())

        logger.info("Email sent to: %s | Subject: %s", recipients, subject)
        return True, f"✅ Email sent successfully to: {', '.join(recipients)}"

    except smtplib.SMTPAuthenticationError:
        return False, "❌ SMTP authentication failed. Check your credentials."
    except smtplib.SMTPException as e:
        return False, f"❌ SMTP error: {e}"
    except Exception as e:
        logger.exception("Email sending failed")
        return False, f"❌ Unexpected error: {e}"
