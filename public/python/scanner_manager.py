"""
GeM Bid Scanner Manager
Utility script to start/stop/check the automated scanner process.
"""

import os
import subprocess
import sys
from datetime import datetime


SCANNER_SCRIPT = "scheduled_scanner.py"
SCANNER_CWD = "public/python"
SCANNER_MARKER = "scheduled_scanner.py"


def _get_running_scanner_pids():
    """Return scanner process IDs."""
    pids = []
    try:
        if os.name == "nt":
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_Process | "
                "Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*scheduled_scanner.py*' } | "
                "Select-Object -ExpandProperty ProcessId",
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
            for line in result.stdout.splitlines():
                line = line.strip()
                if line.isdigit():
                    pids.append(int(line))
        else:
            result = subprocess.run(["pgrep", "-f", SCANNER_MARKER], capture_output=True, text=True, check=False)
            for line in result.stdout.splitlines():
                line = line.strip()
                if line.isdigit():
                    pids.append(int(line))
    except Exception:
        return []
    return pids


def start_scanner():
    """Start the automated scanner in background."""
    print("Starting GeM Bid Automated Scanner...")
    try:
        process = subprocess.Popen([sys.executable, SCANNER_SCRIPT], cwd=SCANNER_CWD)
        print(f"Scanner started with PID: {process.pid}")
        return process.pid
    except Exception as e:
        print(f"Failed to start scanner: {e}")
        return None


def stop_scanner():
    """Stop running scanner process(es)."""
    print("Stopping scanner processes...")
    pids = _get_running_scanner_pids()
    if not pids:
        print("No running scanner process found.")
        return

    for pid in pids:
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, text=True, check=False)
            else:
                subprocess.run(["kill", "-9", str(pid)], capture_output=True, text=True, check=False)
        except Exception as e:
            print(f"Error stopping PID {pid}: {e}")
    print(f"Stopped scanner processes: {pids}")


def check_status():
    """Check if scanner is running."""
    pids = _get_running_scanner_pids()
    if pids:
        print(f"Scanner is running. PIDs: {pids}")
        return True
    print("Scanner is not running.")
    return False


def run_manual_scan():
    """Run scanner in foreground once."""
    print("Running manual scanner execution...")
    try:
        process = subprocess.run(
            [sys.executable, SCANNER_SCRIPT],
            cwd=SCANNER_CWD,
            capture_output=True,
            text=True,
            timeout=3600,
        )
        if process.returncode == 0:
            print("Manual scan completed successfully.")
            if process.stdout:
                print(process.stdout)
        else:
            print("Manual scan failed.")
            if process.stderr:
                print(process.stderr)
    except subprocess.TimeoutExpired:
        print("Manual scan timed out (over 1 hour).")
    except Exception as e:
        print(f"Error running manual scan: {e}")


def show_menu():
    print("\n" + "=" * 50)
    print(" GeM Bid Automated Scanner Manager")
    print("=" * 50)
    print("1. Start Automated Scanner (runs continuously)")
    print("2. Stop Automated Scanner")
    print("3. Check Scanner Status")
    print("4. Run Manual Scan")
    print("5. Exit")
    print("=" * 50)


def main():
    print("Welcome to GeM Bid Scanner Manager")
    print(f"Current time: {datetime.now()}")

    while True:
        show_menu()
        choice = input("\nEnter your choice (1-5): ").strip()

        if choice == "1":
            pid = start_scanner()
            if pid:
                print(f"Scanner started successfully (PID: {pid})")
        elif choice == "2":
            stop_scanner()
        elif choice == "3":
            check_status()
        elif choice == "4":
            run_manual_scan()
        elif choice == "5":
            print("Exiting.")
            break
        else:
            print("Invalid choice. Please enter 1-5.")

        input("\nPress Enter to continue...")


if __name__ == "__main__":
    main()
