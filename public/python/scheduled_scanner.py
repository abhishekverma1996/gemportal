"""
Scheduled scanner entrypoint.
Used by start_scanner.bat
"""

import os

from automated_scanner import start_automated_scanning


def main():
    schedule_time = os.getenv("AUTO_SCAN_TIME", "02:00")
    run_on_start = os.getenv("AUTO_SCAN_RUN_ON_START", "true").lower() in {"1", "true", "yes"}

    print("Starting GeM automated scanner...")
    print(f"Schedule time: {schedule_time}")
    print(f"Run on startup: {run_on_start}")

    start_automated_scanning(schedule_time=schedule_time, run_on_start=run_on_start)


if __name__ == "__main__":
    main()
