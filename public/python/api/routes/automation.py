"""
Automated Scanner API Routes
Management interface for global keyword scanning
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
import json
from automated_scanner import global_scan_state, global_scan_lock, run_global_scan, get_all_global_keywords

router = APIRouter(prefix="/api/automation", tags=["automation"])

@router.get("/status")
async def get_automation_status():
    """Get current automated scanning status"""
    with global_scan_lock:
        return {
            "status": global_scan_state["status"],
            "message": global_scan_state["message"],
            "progress": global_scan_state["progress"],
            "keywords": global_scan_state["keywords"],
            "started_at": global_scan_state["started_at"],
            "completed_at": global_scan_state["completed_at"]
        }

@router.post("/start")
async def start_global_scan(background_tasks: BackgroundTasks):
    """Start global keyword scanning process"""
    with global_scan_lock:
        if global_scan_state["status"] == "running":
            raise HTTPException(status_code=400, detail="Global scan is already running")
        
        # Get all keywords for response
        keywords = get_all_global_keywords()
        
        if not keywords:
            return {"message": "No keywords found to scan", "keywords": []}
    
    # Start background scanning
    background_tasks.add_task(run_global_scan)
    
    return {
        "message": "Global scan started successfully",
        "keywords_count": len(keywords),
        "keywords": keywords[:10]  # Show first 10 keywords
    }

@router.get("/keywords")
async def get_all_keywords():
    """Get all keywords being tracked"""
    keywords = get_all_global_keywords()
    return {
        "total_keywords": len(keywords),
        "keywords": keywords
    }

@router.get("/users")
async def get_all_users():
    """Get all users with their keyword counts"""
    from automated_scanner import get_all_users
    from services.database import DB_CONNECTOR
    
    users = get_all_users()
    user_data = []
    
    for user_id in users:
        try:
            keyword_count_query = """
                SELECT COUNT(DISTINCT uk.keyword_id) AS keyword_count
                FROM user_keywords uk
                WHERE uk.user_id = ?
            """
            bid_count_query = """
                SELECT COUNT(*) AS bid_count
                FROM all_bids
                WHERE user_id = ?
            """
            keyword_result = DB_CONNECTOR.execute_query(keyword_count_query, (user_id,))
            bid_result = DB_CONNECTOR.execute_query(bid_count_query, (user_id,))
            keyword_count = int(keyword_result[0]["keyword_count"]) if keyword_result else 0
            bid_count = int(bid_result[0]["bid_count"]) if bid_result else 0
            
            user_data.append({
                "user_id": user_id,
                "keywords_count": keyword_count,
                "bids_count": bid_count
            })
        except Exception as e:
            print(f"Error getting user data for {user_id}: {e}")
            continue
    
    return {
        "total_users": len(users),
        "users": user_data
    }

@router.post("/settings")
async def update_automation_settings(settings: dict):
    """Update automation settings (scheduling, intervals, etc.)"""
    # In a real implementation, this would:
    # - Store settings in database
    # - Update scheduling configuration
    # - Control which features are enabled
    # - Manage resource usage limits
    
    try:
        # Save settings to a JSON file
        with open('automation_settings.json', 'w') as f:
            json.dump(settings, f, indent=2)
        
        return {"message": "Automation settings updated successfully", "settings": settings}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update settings: {str(e)}")

@router.get("/settings")
async def get_automation_settings():
    """Get current automation settings"""
    try:
        with open('automation_settings.json', 'r') as f:
            settings = json.load(f)
        return settings
    except FileNotFoundError:
        # Return default settings
        return {
            "scan_schedule": "02:00",
            "enabled": True,
            "max_concurrent_scans": 1,
            "rate_limit_delay": 4
        }
