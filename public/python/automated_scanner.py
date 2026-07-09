"""
Automated Global Keyword Scanner (SQL Server based)
Scans all keywords from global_keywords table and runs scan for active users.
"""

import threading
import time
import os
from datetime import datetime
from typing import List

import schedule

from services.database import DB_CONNECTOR
from services.scanner import run_scan


global_scan_state = {
    "status": "idle",  # idle, running, completed, error
    "message": "",
    "progress": "",
    "keywords": [],
    "started_at": None,
    "completed_at": None,
    "processed_users": 0,
    "total_users": 0,
    "automation_user_id": None,
    "next_run": None,
}
global_scan_lock = threading.Lock()
global_stop_event = threading.Event()


def get_all_global_keywords() -> List[str]:
    """Get all unique keywords from global_keywords table."""
    query = """
        SELECT DISTINCT LTRIM(RTRIM(keyword_text)) AS keyword_text
        FROM global_keywords
        WHERE keyword_text IS NOT NULL AND LTRIM(RTRIM(keyword_text)) <> ''
        ORDER BY LTRIM(RTRIM(keyword_text))
    """
    try:
        rows = DB_CONNECTOR.execute_query(query)
        return [str(r["keyword_text"]).strip().lower() for r in rows if r.get("keyword_text")]
    except Exception as e:
        print(f"Error getting global keywords: {e}")
        return []


def get_all_users() -> List[int]:
    """Get all active users."""
    query = """
        SELECT UserID
        FROM users
        WHERE ISNULL(IsActive, 1) = 1
        ORDER BY UserID
    """
    try:
        rows = DB_CONNECTOR.execute_query(query)
        return [int(r["UserID"]) for r in rows if r.get("UserID") is not None]
    except Exception as e:
        print(f"Error getting users: {e}")
        return []

def _get_automation_user_id() -> int:
    """
    Resolve a single user context for automation persistence.
    Priority:
    1) AUTO_SCAN_USER_ID env var
    2) Smallest active user id from DB
    """
    configured = os.getenv("AUTO_SCAN_USER_ID")
    if configured and configured.isdigit():
        return int(configured)

    users = get_all_users()
    if not users:
        raise Exception("No active users found for automation context")
    return min(users)


def _set_state(**kwargs):
    with global_scan_lock:
        global_scan_state.update(kwargs)


def run_global_scan():
    """Run global scan for all keywords in global_keywords table."""
    if global_stop_event.is_set():
        global_stop_event.clear()

    all_keywords = get_all_global_keywords()
    users = get_all_users()

    if not all_keywords:
        _set_state(
            status="completed",
            message="No global keywords found.",
            progress="No work to process.",
            keywords=[],
            started_at=datetime.now().isoformat(),
            completed_at=datetime.now().isoformat(),
            processed_users=0,
            total_users=0,
            automation_user_id=None,
        )
        return

    if not users:
        _set_state(
            status="error",
            message="No active users found for automation.",
            progress="Failed",
            keywords=all_keywords,
            started_at=datetime.now().isoformat(),
            completed_at=datetime.now().isoformat(),
            processed_users=0,
            total_users=0,
            automation_user_id=None,
        )
        return

    _set_state(
        status="running",
        message="Global scan started",
        progress=f"Preparing scan for {len(all_keywords)} global keywords across {len(users)} users",
        keywords=all_keywords,
        started_at=datetime.now().isoformat(),
        completed_at=None,
        processed_users=0,
        total_users=len(users),
        automation_user_id=None,
    )

    try:
        processed = 0
        for idx, automation_user_id in enumerate(users, start=1):
            if global_stop_event.is_set():
                _set_state(
                    status="idle",
                    message="Global scan stopped by user",
                    progress=f"Stopped after processing {processed}/{len(users)} users",
                    completed_at=datetime.now().isoformat(),
                    processed_users=processed,
                    automation_user_id=automation_user_id,
                )
                return

            _set_state(
                progress=(
                    f"Scanning {len(all_keywords)} global keywords for user "
                    f"{automation_user_id} ({idx}/{len(users)})"
                ),
                processed_users=processed,
                automation_user_id=automation_user_id,
            )

            # Isolated state for scanner internals
            user_scan_state = {
                "status": "running",
                "message": "",
                "progress": "",
                "keywords": all_keywords,
                "started_at": datetime.now().isoformat(),
                "completed_at": None,
            }
            user_scan_lock = threading.Lock()
            user_stop_event = threading.Event()

            run_scan(
                all_keywords,
                automation_user_id,
                False,
                user_stop_event,
                user_scan_state,
                user_scan_lock,
            )

            processed += 1
            _set_state(processed_users=processed)

        _set_state(
            status="completed",
            message=f"Global scan completed for {processed} users.",
            progress="Completed successfully",
            completed_at=datetime.now().isoformat(),
            processed_users=processed,
        )
    except Exception as e:
        _set_state(
            status="error",
            message=f"Global scan failed: {str(e)}",
            progress="Failed",
            completed_at=datetime.now().isoformat(),
        )
        print(f"Global scan error: {e}")


def stop_global_scan():
    global_stop_event.set()


def _compute_next_run(schedule_time: str) -> str:
    now = datetime.now()
    hh, mm = [int(x) for x in schedule_time.split(":")]
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target <= now:
        from datetime import timedelta
        target = target + timedelta(days=1)
    return target.isoformat()


def start_automated_scanning(schedule_time: str = "02:00", run_on_start: bool = True):
    """Start scheduler loop for automated scan."""
    schedule.clear()
    schedule.every().day.at(schedule_time).do(run_global_scan)
    _set_state(next_run=_compute_next_run(schedule_time))

    print(f"Automated global scanner started. Daily run at {schedule_time}.")

    if run_on_start:
        run_global_scan()
        _set_state(next_run=_compute_next_run(schedule_time))

    while True:
        schedule.run_pending()
        time.sleep(30)
