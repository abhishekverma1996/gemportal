"""
Favorites and notifications routes for GeM Insights API
"""
from fastapi import APIRouter, HTTPException, Request

from services.database import DB_MANAGER
from api.routes.auth import validate_token

router = APIRouter()


def _resolve_user_id(request: Request) -> int:
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]
    else:
        token = auth_header

    user_id = validate_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user_id


def _rows_to_dicts(cursor, rows):
    if not rows:
        return []
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row)) for row in rows]


@router.post("/favorites/{bid_id}")
def add_favorite_by_bid_id(bid_id: int, request: Request):
    user_id = _resolve_user_id(request)

    conn = None
    cursor = None
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "EXEC dbo.AddUserFavoriteBid @user_id = ?, @bid_id = ?",
            (user_id, bid_id),
        )
        conn.commit()
        return {"success": True, "message": "Added to favorites"}
    except Exception as e:
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.post("/favorites/by-bid-no/{bid_no:path}")
def add_favorite_by_bid_no(bid_no: str, request: Request):
    user_id = _resolve_user_id(request)

    conn = None
    cursor = None
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT TOP 1 id FROM dbo.bids WHERE bid_no = ?", (bid_no,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Bid not found")

        bid_id = int(row[0])
        cursor.execute(
            "EXEC dbo.AddUserFavoriteBid @user_id = ?, @bid_id = ?",
            (user_id, bid_id),
        )
        conn.commit()
        return {"success": True, "message": "Added to favorites", "bid_id": bid_id}
    except HTTPException:
        raise
    except Exception as e:
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.delete("/favorites/{bid_id}")
def remove_favorite_by_bid_id(bid_id: int, request: Request):
    user_id = _resolve_user_id(request)

    conn = None
    cursor = None
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "EXEC dbo.RemoveUserFavoriteBid @user_id = ?, @bid_id = ?",
            (user_id, bid_id),
        )
        conn.commit()
        return {"success": True, "message": "Removed from favorites"}
    except Exception as e:
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.delete("/favorites/by-bid-no/{bid_no:path}")
def remove_favorite_by_bid_no(bid_no: str, request: Request):
    user_id = _resolve_user_id(request)

    conn = None
    cursor = None
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT TOP 1 id FROM dbo.bids WHERE bid_no = ?", (bid_no,))
        row = cursor.fetchone()
        if not row:
            return {"success": True, "message": "Bid not found in bids table"}

        bid_id = int(row[0])
        cursor.execute(
            "EXEC dbo.RemoveUserFavoriteBid @user_id = ?, @bid_id = ?",
            (user_id, bid_id),
        )
        conn.commit()
        return {"success": True, "message": "Removed from favorites", "bid_id": bid_id}
    except Exception as e:
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.get("/favorites")
def get_favorites(request: Request, page: int = 1, page_size: int = 20):
    user_id = _resolve_user_id(request)

    conn = None
    cursor = None
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "EXEC dbo.GetUserFavoriteBids @user_id = ?, @page_no = ?, @page_size = ?",
            (user_id, page, page_size),
        )
        rows = cursor.fetchall()
        data = _rows_to_dicts(cursor, rows)
        total_count = data[0]["total_count"] if data else 0

        return {
            "success": True,
            "data": data,
            "count": total_count,
            "page": page,
            "page_size": page_size,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.get("/favorites/ids")
def get_favorite_bid_ids(request: Request):
    user_id = _resolve_user_id(request)

    try:
        rows = DB_MANAGER.connector.execute_query(
            """
            SELECT f.bid_id, b.bid_no
            FROM dbo.user_favorite_bids f
            INNER JOIN dbo.bids b ON b.id = f.bid_id
            WHERE f.user_id = ?
            """,
            (user_id,),
        )
        return {"success": True, "data": rows}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/notifications")
def get_notifications(request: Request, page: int = 1, page_size: int = 20):
    user_id = _resolve_user_id(request)

    conn = None
    cursor = None
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        data = []
        total_count = 0
        try:
            cursor.execute(
                "EXEC dbo.GetUserNotifications @user_id = ?, @page_no = ?, @page_size = ?",
                (user_id, page, page_size),
            )
            rows = cursor.fetchall()
            data = _rows_to_dicts(cursor, rows)
            total_count = data[0]["total_count"] if data else 0
        except Exception:
            offset = max((page - 1) * page_size, 0)
            cursor.execute(
                """
                SELECT COUNT(1)
                FROM dbo.user_bid_notifications
                WHERE user_id = ?
                """,
                (user_id,),
            )
            total_row = cursor.fetchone()
            total_count = int(total_row[0]) if total_row else 0

            cursor.execute(
                """
                SELECT id, bid_id, notif_type, notif_date, score, title, message, is_read, created_at
                FROM dbo.user_bid_notifications
                WHERE user_id = ?
                ORDER BY created_at DESC
                OFFSET ? ROWS FETCH NEXT ? ROWS ONLY
                """,
                (user_id, offset, page_size),
            )
            rows = cursor.fetchall()
            data = _rows_to_dicts(cursor, rows)

        return {
            "success": True,
            "data": data,
            "count": total_count,
            "page": page,
            "page_size": page_size,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, request: Request):
    user_id = _resolve_user_id(request)

    conn = None
    cursor = None
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "EXEC dbo.MarkNotificationRead @user_id = ?, @notification_id = ?",
                (user_id, notification_id),
            )
        except Exception:
            cursor.execute(
                """
                UPDATE dbo.user_bid_notifications
                SET is_read = 1, read_at = GETDATE()
                WHERE user_id = ? AND id = ?
                """,
                (user_id, notification_id),
            )
        conn.commit()
        return {"success": True, "message": "Marked as read"}
    except Exception as e:
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.patch("/notifications/read-all")
def mark_all_notifications_read(request: Request):
    user_id = _resolve_user_id(request)

    conn = None
    cursor = None
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE dbo.user_bid_notifications
            SET is_read = 1, read_at = GETDATE()
            WHERE user_id = ? AND is_read = 0
            """,
            (user_id,),
        )
        conn.commit()
        return {"success": True, "message": "All notifications marked as read"}
    except Exception as e:
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.delete("/notifications/read")
def delete_read_notifications(request: Request):
    user_id = _resolve_user_id(request)

    conn = None
    cursor = None
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            DELETE FROM dbo.user_bid_notifications
            WHERE user_id = ? AND is_read = 1
            """,
            (user_id,),
        )
        conn.commit()
        return {"success": True, "message": "Read notifications deleted"}
    except Exception as e:
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@router.delete("/notifications")
def delete_all_notifications(request: Request):
    user_id = _resolve_user_id(request)

    conn = None
    cursor = None
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            DELETE FROM dbo.user_bid_notifications
            WHERE user_id = ?
            """,
            (user_id,),
        )
        conn.commit()
        return {"success": True, "message": "All notifications deleted"}
    except Exception as e:
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
