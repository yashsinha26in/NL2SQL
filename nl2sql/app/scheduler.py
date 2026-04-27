"""
scheduler.py - Manages scheduled query jobs using APScheduler.
Jobs persist in a SQLite database so they survive container restarts.
"""
import os
import json
import logging
from datetime import datetime
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)

JOBS_DB = os.environ.get("JOBS_DB", "/app/data/jobs.db")
os.makedirs(os.path.dirname(JOBS_DB), exist_ok=True)

_scheduler: Optional[BackgroundScheduler] = None


def _get_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is None or not _scheduler.running:
        jobstores  = {"default": SQLAlchemyJobStore(url=f"sqlite:///{JOBS_DB}")}
        executors  = {"default": ThreadPoolExecutor(4)}
        _scheduler = BackgroundScheduler(
            jobstores=jobstores,
            executors=executors,
            timezone="Asia/Kolkata",   # IST — change as needed
        )
        _scheduler.start()
        logger.info("Scheduler started with jobstore at %s", JOBS_DB)
    return _scheduler


def _run_scheduled_job(
    question: str,
    sql: str,
    recipients: list[str],
    subject: str,
    job_name: str,
):
    """Callback executed by APScheduler on each trigger."""
    logger.info("Running scheduled job: %s", job_name)
    try:
        from sql_executor import execute_query
        from email_service import send_report
        from llm_service import generate_answer

        result = execute_query(sql)
        if not result["success"]:
            logger.error("Scheduled job SQL error: %s", result["error"])
            return

        answer = generate_answer(question, sql, result["rows"])
        ok, msg = send_report(recipients, subject, question, sql, result["rows"], answer)
        logger.info("Scheduled job '%s' done. Email result: %s", job_name, msg)
    except Exception as e:
        logger.exception("Scheduled job '%s' failed: %s", job_name, e)


def add_job(
    job_id: str,
    job_name: str,
    question: str,
    sql: str,
    recipients: list[str],
    email_subject: str,
    hour: int,
    minute: int,
    days_of_week: str = "mon-sun",   # e.g. "mon-fri"
) -> tuple[bool, str]:
    """
    Schedule a query to run at a specific time.

    days_of_week: APScheduler day-of-week string like "mon", "mon-fri", "mon,wed,fri"
    """
    scheduler = _get_scheduler()
    try:
        trigger = CronTrigger(
            day_of_week=days_of_week,
            hour=hour,
            minute=minute,
            timezone="Asia/Kolkata",
        )
        scheduler.add_job(
            func=_run_scheduled_job,
            trigger=trigger,
            id=job_id,
            name=job_name,
            replace_existing=True,
            kwargs={
                "question": question,
                "sql": sql,
                "recipients": recipients,
                "subject": email_subject,
                "job_name": job_name,
            },
        )
        next_run = scheduler.get_job(job_id).next_run_time
        return True, f"✅ Job '{job_name}' scheduled. Next run: {next_run.strftime('%d %b %Y %I:%M %p IST')}"
    except Exception as e:
        logger.exception("Failed to add job")
        return False, f"❌ Could not schedule job: {e}"


def remove_job(job_id: str) -> tuple[bool, str]:
    scheduler = _get_scheduler()
    job = scheduler.get_job(job_id)
    if not job:
        return False, f"Job '{job_id}' not found."
    scheduler.remove_job(job_id)
    return True, f"✅ Job '{job_id}' removed."


def list_jobs() -> list[dict]:
    """Return all scheduled jobs with metadata."""
    scheduler = _get_scheduler()
    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({
            "id":       job.id,
            "name":     job.name,
            "next_run": job.next_run_time.strftime("%d %b %Y %I:%M %p") if job.next_run_time else "Paused",
            "trigger":  str(job.trigger),
        })
    return jobs


def pause_job(job_id: str) -> tuple[bool, str]:
    scheduler = _get_scheduler()
    try:
        scheduler.pause_job(job_id)
        return True, f"⏸ Job '{job_id}' paused."
    except Exception as e:
        return False, str(e)


def resume_job(job_id: str) -> tuple[bool, str]:
    scheduler = _get_scheduler()
    try:
        scheduler.resume_job(job_id)
        return True, f"▶️ Job '{job_id}' resumed."
    except Exception as e:
        return False, str(e)
