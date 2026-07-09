"""
Scan routes for GeM Insights API
"""
from fastapi import APIRouter, HTTPException, BackgroundTasks, Header
from pydantic import BaseModel
from typing import Optional, List
import threading
from datetime import datetime

from services.scanner import run_scan
from api.routes.keywords import get_all_keywords_from_database

# Import validate_token function from auth routes
from .auth import validate_token

router = APIRouter()

class ScanRequest(BaseModel):
    keywords: List[str]
    max_pages: Optional[int] = 10
    use_previous_keywords: Optional[bool] = False
    user_id: Optional[int] = None
    token: Optional[str] = None

def _default_scan_state():
    return {
        "status": "idle",
        "message": "",
        "progress": "",
        "keywords": [],
        "started_at": None,
        "completed_at": None,
    }


# Per-user scan registries to allow concurrent scans for different users
scan_registry_lock = threading.Lock()
scan_states = {}
scan_locks = {}
scan_stop_events = {}


def _resolve_user_id(token: Optional[str], authorization: Optional[str]) -> Optional[int]:
    auth_token = token or authorization
    if not auth_token:
        return None
    return validate_token(auth_token)


def _get_user_scan_resources(user_id: int):
    with scan_registry_lock:
        if user_id not in scan_states:
            scan_states[user_id] = _default_scan_state()
        if user_id not in scan_locks:
            scan_locks[user_id] = threading.Lock()
        if user_id not in scan_stop_events:
            scan_stop_events[user_id] = threading.Event()
        return scan_states[user_id], scan_locks[user_id], scan_stop_events[user_id]

@router.post("/scan/start")
def start_scan(request: ScanRequest, background_tasks: BackgroundTasks, Authorization: str = Header(None)):
    """Start bid scanning process"""
    # Extract user_id from token - REQUIRED for authentication
    user_id = _resolve_user_id(request.token, Authorization)

    # Require valid authentication
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required. Please login first.")
    
    # Get all user's bids to check which ones need updating
    # We'll scan ALL keywords - the scanner will decide which bids need processing
    # based on their individual last_seen_date
    keywords_to_scan = request.keywords if request.keywords else []
    
    if not request.use_previous_keywords and not keywords_to_scan:
        # No keywords provided
        return {
            "message": "No keywords provided",
            "keywords": [],
            "user_id": user_id,
            "needs_scan": False
        }
    
    # When using previous keywords, get all user keywords
    if request.use_previous_keywords:
        keywords_to_scan = get_all_keywords_from_database(user_id)
    
    # Always scan - let the scanner decide which bids need processing
    # based on individual bid's last_seen_date
    if not keywords_to_scan:
        return {
            "message": "No keywords found for this user",
            "keywords": [],
            "user_id": user_id,
            "needs_scan": False
        }
    
    user_scan_state, user_scan_lock, user_stop_event = _get_user_scan_resources(user_id)

    with user_scan_lock:
        if user_scan_state["status"] == "running":
            raise HTTPException(status_code=400, detail="A scan is already running for this user")

        user_stop_event.clear()
        user_scan_state.update({
            "status": "running",
            "message": "",
            "progress": "Starting scan...",
            "keywords": keywords_to_scan,  # Only scan keywords that need it
            "started_at": datetime.now().isoformat(),
            "completed_at": None,
        })
    
    # Use a wrapper function to ensure proper argument passing
    def scan_wrapper():
        run_scan(
            keywords_to_scan,
            user_id,
            request.use_previous_keywords,
            user_stop_event,
            user_scan_state,
            user_scan_lock,
        )
    
    background_tasks.add_task(scan_wrapper)
    return {"message": "Scan started", "keywords": keywords_to_scan, "user_id": user_id, "needs_scan": True}

@router.get("/scan/status")
def get_scan_status(token: Optional[str] = None, Authorization: str = Header(None)):
    """Get current user scan status"""
    user_id = _resolve_user_id(token, Authorization)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required. Please login first.")

    user_scan_state, user_scan_lock, _ = _get_user_scan_resources(user_id)
    with user_scan_lock:
        return user_scan_state.copy()

@router.post("/scan/stop")
def stop_scan(token: Optional[str] = None, Authorization: str = Header(None)):
    """Stop current user scan"""
    user_id = _resolve_user_id(token, Authorization)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required. Please login first.")

    user_scan_state, user_scan_lock, user_stop_event = _get_user_scan_resources(user_id)

    with user_scan_lock:
        if user_scan_state["status"] == "running":
            user_stop_event.set()  # Signal the scan to stop
            user_scan_state.update({
                "status": "idle",
                "message": "Scan stopped by user",
                "progress": "",
                "keywords": [],
                "started_at": user_scan_state["started_at"],
                "completed_at": datetime.now().isoformat(),
            })
            return {"message": "Scan stopped successfully"}
        else:
            return {"message": "No scan is currently running"}
