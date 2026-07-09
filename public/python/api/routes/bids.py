"""
Bids routes for GeM Insights API
"""
from fastapi import APIRouter, HTTPException, Request
from typing import Optional
import pandas as pd
from datetime import datetime, timedelta
import re
import requests
import os
import json
import hashlib

from services.database import DB_MANAGER
from services.bid_result_parser import (
    fetch_bid_result_html,
    parse_bid_result_html,
    build_participants,
)
from services.ai_bid_analysis import analyze_bid_documents
from api.routes.auth import validate_token

router = APIRouter()


def _attach_pre_bid_details(rows):
    if not rows:
        return rows

    enriched = []
    for row in rows:
        current = dict(row)
        bid_no = str(current.get("bid_no") or "").strip()
        if bid_no and not str(current.get("pre_bid_detail") or "").strip():
            detail_rows = DB_MANAGER.connector.execute_query(
                "SELECT TOP 1 pre_bid_detail FROM bids WHERE bid_no = ?",
                (bid_no,),
            ) or []
            if detail_rows:
                current["pre_bid_detail"] = detail_rows[0].get("pre_bid_detail", "")
        enriched.append(current)
    return enriched

@router.get("/dashboard")
def get_dashboard(request: Request):
    """
    Instant dashboard counters.
    Uses DB stored procedure (GetDashboardSummary_New).
    """
    # Extract token from Authorization header
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]
    
    try:
        user_id = validate_token(token)
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")

        return DB_MANAGER.get_dashboard_summary(user_id)

    except HTTPException:
        raise
    except Exception as e:
        return {
            "relevantBids": 0,
            "newBidsToday": 0,
            "extendedBids": 0,
            "closingSoon": 0,
            "boqBids": 0,
        }




@router.get("/user/{user_id}/all-bids")
def get_all_bids(user_id: int, page: int = 1, page_size: int = 100):
    """Get all bids for user (same logic as original gem_api.py)"""
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "EXEC GetAllBidsByUser @user_id = ?, @page_no = ?, @page_size = ?",
            (user_id, page, page_size)
        )

        rows = cursor.fetchall()
        columns = [column[0] for column in cursor.description]
        results = [dict(zip(columns, row)) for row in rows]

        cursor.close()
        conn.close()

        total_count = results[0]["total_count"] if results else 0

        return {
            "success": True,
            "data": results,
            "page": page,
            "page_size": page_size,
            "count": total_count
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

@router.get("/user/{user_id}/relevant-bids")
def get_relevant_bids(user_id: int, page: int = 1, page_size: int = 100):
    """Get relevant bids for user (same logic as original gem_api.py)"""
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "EXEC GetRelevantBidsByUser @user_id = ?, @page_no = ?, @page_size = ?",
            (user_id, page, page_size)
        )

        rows = cursor.fetchall()
        columns = [column[0] for column in cursor.description]
        results = [dict(zip(columns, row)) for row in rows]

        cursor.close()
        conn.close()

        total_count = results[0]["total_count"] if results else 0

        return {
            "success": True,
            "data": results,
            "page": page,
            "page_size": page_size,
            "count": total_count
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

@router.get("/data/relevant-bids")
def get_data_relevant_bids(request: Request, page: int = 1, limit: int = 10, include_expired: bool = False):
    """Get relevant bids with normalized field names and proper count handling - same as original gem_api.py"""
    
    # Extract token from Authorization header
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]
    
    try:
        # Validate token and get actual user_id
        user_id = validate_token(token)
        
        if not user_id:
            # If token validation fails, try to get user_id from token directly
            if token and token.isdigit():
                user_id = int(token)
            else:
                # Return empty result instead of defaulting to demo user to force proper authentication
                return {
                    "success": True,
                    "data": [],
                    "count": 0,
                    "page": page,
                    "limit": limit
                }
        
        # Use stored procedure just like original gem_api.py
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "EXEC GetRelevantBidsByUser @user_id = ?, @page_no = ?, @page_size = ?, @include_expired = ?",
            (user_id, page, limit, 1 if include_expired else 0)
        )
        
        rows = cursor.fetchall()
        columns = [column[0] for column in cursor.description]
        results = [dict(zip(columns, row)) for row in rows]
        
        cursor.close()
        conn.close()
        
        total_count = results[0]["total_count"] if results else 0
        
        # Include force-relevant rows created by single-bid search (keyword looks like GEM bid no).
        existing_bid_nos = {str(r.get("bid_no", "")).strip().upper() for r in results}
        forced_rows = DB_MANAGER.connector.execute_query(
            """
            SELECT *
            FROM bids
            WHERE user_id = ?
              AND score >= 20
              AND UPPER(LTRIM(RTRIM(keyword))) LIKE 'GEM/%'
              AND (? = 1 OR ISNULL(bid_status, '') <> 'Expired')
            ORDER BY created_date DESC
            """,
            (user_id, 1 if include_expired else 0),
        ) or []

        for row in forced_rows:
            bid_no = str(row.get("bid_no", "")).strip().upper()
            if bid_no and bid_no not in existing_bid_nos:
                results.append(row)
                existing_bid_nos.add(bid_no)

        results = _attach_pre_bid_details(results)

        total_count = max(total_count, len(results))

        # Return raw database results (no field normalization)
        return {
            "success": True,
            "data": results,
            "count": total_count,
            "page": page,
            "limit": limit
        }
        
        return {
            "success": True,
            "data": normalized,
            "count": total_count,
            "page": page,
            "limit": limit
        }
        
    except Exception as e:
        return {
            "success": True,
            "data": [],
            "count": 0,
            "page": page,
            "limit": limit
        }

@router.get("/data/extended-bids")
def get_extended_bids(request: Request):
    """Get extended bids for user"""
    # Extract token from Authorization header
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]
    
    try:
        user_id = validate_token(token)
        
        if not user_id:
            # If token validation fails, try to get user_id from token directly
            if token and token.isdigit():
                user_id = int(token)
            else:
                # Return empty result instead of defaulting to demo user to force proper authentication
                return {
                    "success": True,
                    "data": [],
                    "count": 0
                }
        
        # Get extended bids from database
        query = "SELECT * FROM bids WHERE user_id = ? AND bid_status = 'Extended' ORDER BY created_date DESC"
        results = DB_MANAGER.connector.execute_query(query, (user_id,))
        
        # Normalize field names from snake_case to camelCase
        normalized = []
        for r in results:
            normalized.append({
                "bidNo": r.get("bid_no"),
                "itemCategory": r.get("item_category"),
                "score": r.get("score"),
                "endDate": r.get("bid_end_datetime"),
                "keyword": r.get("keyword"),
                "documentLink": r.get("document_link"),
                "bidStartDate": r.get("bid_start_datetime"),
                "totalQuantity": r.get("total_quantity"),
                "ministryStateName": r.get("ministry_state_name"),
                "departmentName": r.get("department_name"),
                "organisationName": r.get("organisation_name"),
                "officeName": r.get("office_name"),
                "bidStatus": r.get("bid_status"),
                "extensionCount": r.get("extension_count"),
                "lastSeenDate": r.get("last_seen_date"),
            })
        
        return {
            "success": True,
            "data": normalized,
            "count": len(normalized)
        }
        
    except Exception as e:
        return {
            "success": True,
            "data": [],
            "count": 0
        }

@router.get("/data/closing-soon")
def get_closing_soon_bids(request: Request):
    """Get bids closing soon for user"""
    from datetime import datetime, timedelta
    
    # Extract token from Authorization header
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]
    
    try:
        user_id = validate_token(token)
        
        if not user_id:
            # If token validation fails, try to get user_id from token directly
            if token and token.isdigit():
                user_id = int(token)
            else:
                # Return empty result instead of defaulting to demo user to force proper authentication
                return {
                    "success": True,
                    "data": [],
                    "count": 0
                }
        
        # Calculate date 3 days from now
        three_days_later = (datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d')
        
        # Get bids closing soon (within 3 days) from database
        query = """SELECT * FROM bids WHERE user_id = ? 
                   AND bid_status != 'Expired' 
                   AND bid_end_datetime IS NOT NULL 
                   AND bid_end_datetime != ''
                   AND bid_end_datetime != 'N/A'
                   AND bid_end_datetime != 'NAN'
                   AND bid_end_datetime != 'NULL'
                   AND ISDATE(LEFT(bid_end_datetime, 10)) = 1
                   AND CAST(LEFT(bid_end_datetime, 10) AS DATE) <= ?
                   ORDER BY bid_end_datetime ASC"""
        results = DB_MANAGER.connector.execute_query(query, (user_id, three_days_later))
        
        # Normalize field names from snake_case to camelCase
        normalized = []
        for r in results:
            normalized.append({
                "bidNo": r.get("bid_no"),
                "itemCategory": r.get("item_category"),
                "score": r.get("score"),
                "endDate": r.get("bid_end_datetime"),
                "keyword": r.get("keyword"),
                "documentLink": r.get("document_link"),
                "bidStartDate": r.get("bid_start_datetime"),
                "totalQuantity": r.get("total_quantity"),
                "ministryStateName": r.get("ministry_state_name"),
                "departmentName": r.get("department_name"),
                "organisationName": r.get("organisation_name"),
                "officeName": r.get("office_name"),
                "bidStatus": r.get("bid_status"),
                "extensionCount": r.get("extension_count"),
                "lastSeenDate": r.get("last_seen_date"),
            })
        
        return {
            "success": True,
            "data": normalized,
            "count": len(normalized)
        }
        
    except Exception as e:
        return {
            "success": True,
            "data": [],
            "count": 0
        }

@router.get("/data/all-bids")
def get_data_all_bids(request: Request, page: int = 1, limit: int = 10):
    """Get all bids with normalized field names and proper count handling - same as original gem_api.py"""
    
    # Extract token from Authorization header
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]
    
    try:
        # Validate token and get actual user_id
        user_id = validate_token(token)
        
        if not user_id:
            # If token validation fails, try to get user_id from token directly
            if token and token.isdigit():
                user_id = int(token)
            else:
                # Return empty result instead of defaulting to demo user to force proper authentication
                return {
                    "success": True,
                    "data": [],
                    "count": 0,
                    "page": page,
                    "limit": limit
                }
        
        # Use stored procedure just like original gem_api.py
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "EXEC GetAllBidsByUser @user_id = ?, @page_no = ?, @page_size = ?",
            (user_id, page, limit)
        )
        
        rows = cursor.fetchall()
        columns = [column[0] for column in cursor.description]
        results = [dict(zip(columns, row)) for row in rows]
        
        cursor.close()
        conn.close()
        
        total_count = results[0]["total_count"] if results else 0
        
        # Return raw database results like original gem_api.py (no field normalization)
        return {
            "success": True,
            "data": results,
            "count": total_count,
            "page": page,
            "limit": limit
        }
        
        return {
            "success": True,
            "data": normalized,
            "count": total_count,
            "page": page,
            "limit": limit
        }
        
    except Exception as e:
        return {
            "success": True,
            "data": [],
            "count": 0,
            "page": page,
            "limit": limit
        }

@router.get("/data/master")
def get_master_data(request: Request):
    """Get master data with PDF information"""
    # Extract token from Authorization header
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]
    
    try:
        user_id = validate_token(token)
        
        if not user_id:
            # If token validation fails, try to get user_id from token directly
            if token and token.isdigit():
                user_id = int(token)
            else:
                # Return empty result instead of defaulting to demo user to force proper authentication
                return {
                    "all_bids": [],
                    "relevant_bids": [],
                    "master_data": [],
                }
        
        # Get data from database
        all_bids_df = DB_MANAGER.get_all_bids(user_id)
        all_bids = all_bids_df.to_dict(orient="records") if not all_bids_df.empty else []
        
        # Filter relevant bids (score >= 20)
        relevant_bids_df = all_bids_df[all_bids_df['score'] >= 20] if not all_bids_df.empty else pd.DataFrame()
        relevant_bids = relevant_bids_df.to_dict(orient="records") if not relevant_bids_df.empty else []
        
        # Master data would be bids with PDF documents
        master_data = [bid for bid in all_bids 
                      if bid.get('specification_document') or 
                         bid.get('boq_detail_document') or 
                         bid.get('buyer_added_bid_specific_atc')]
        
        return {
            "all_bids": all_bids,
            "relevant_bids": relevant_bids,
            "master_data": master_data,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dashboard/{user_id}/last-7-days")
def get_last_7_days(user_id: int):
    """Get bids from last 7 days for user"""
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "EXEC GetBidsLast7Days @user_id = ?",
            (user_id,)
        )
        
        rows = cursor.fetchall()
        columns = [column[0] for column in cursor.description]
        results = [dict(zip(columns, row)) for row in rows]
        
        cursor.close()
        conn.close()
        
        return {"success": True, "data": results}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/dashboard/{user_id}/top-categories")
def get_top_categories(user_id: int):
    """Get top categories for user"""
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "EXEC GetTopCategories @user_id = ?",
            (user_id,)
        )
        
        rows = cursor.fetchall()
        columns = [column[0] for column in cursor.description]
        results = [dict(zip(columns, row)) for row in rows]
        
        cursor.close()
        conn.close()
        
        return {"success": True, "data": results}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/dashboard/{user_id}/high-priority")
def get_high_priority_bids(user_id: int):
    """Get high priority bids for user"""
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "EXEC GetHighPriorityBids @user_id = ?",
            (user_id,)
        )
        
        rows = cursor.fetchall()
        columns = [column[0] for column in cursor.description]
        results = [dict(zip(columns, row)) for row in rows]
        
        cursor.close()
        conn.close()
        
        return {"success": True, "data": results}
    
    except Exception as e:
        return {"success": False, "error": str(e)}

@router.get("/bid/{bid_no}")
def get_bid_details(bid_no: str, request: Request):
    """Get detailed information for a specific bid"""
    # Extract token from Authorization header
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]
    
    try:
        user_id = validate_token(token)
        
        if not user_id:
            # If token validation fails, try to get user_id from token directly
            if token and token.isdigit():
                user_id = int(token)
            else:
                # Return empty result instead of defaulting to demo user to force proper authentication
                return {"success": False, "message": "Authentication required"}
        
        # Get bid details from database
        bid = DB_MANAGER.get_bid_by_no(bid_no)
        
        if not bid:
            raise HTTPException(status_code=404, detail="Bid not found")
        
        # Normalize field names from snake_case to camelCase
        normalized = {
            "bidNo": bid.get("bid_no"),
            "itemCategory": bid.get("item_category"),
            "score": bid.get("score"),
            "endDate": bid.get("bid_end_datetime"),
            "keyword": bid.get("keyword"),
            "documentLink": bid.get("document_link"),
            "bidStartDate": bid.get("bid_start_datetime"),
            "totalQuantity": bid.get("total_quantity"),
            "ministryStateName": bid.get("ministry_state_name"),
            "departmentName": bid.get("department_name"),
            "organisationName": bid.get("organisation_name"),
            "officeName": bid.get("office_name"),
            "bidStatus": bid.get("bid_status"),
            "extensionCount": bid.get("extension_count"),
            "lastSeenDate": bid.get("last_seen_date"),
            "specificationDocument": bid.get("specification_document"),
            "boqDetailDocument": bid.get("boq_detail_document"),
            "buyerAddedBidSpecificAtc": bid.get("buyer_added_bid_specific_atc"),
            "preBidDetail": bid.get("pre_bid_detail"),
            "emdAdvisoryBank": bid.get("emd_advisory_bank"),
            "emdAmount": bid.get("emd_amount"),
            "epbgAdvisoryBank": bid.get("epbg_advisory_bank"),
            "epbgPercentage": bid.get("epbg_percentage"),
            "bidOfferValidity": bid.get("bid_offer_validity"),
            "gemPrimaryProductCategory": bid.get("gem_primary_product_category"),
            "gemRelevantCategories": bid.get("gem_relevant_categories"),
            "gemSearchKeyword": bid.get("gem_search_keyword"),
            "boqTitle": bid.get("boq_title"),
            "searchedStringsUsedInGEMARPTS": bid.get("searched_strings_used_in_gemarpts"),
            "searchedResultGeneratedInGEMARPTS": bid.get("searched_result_generated_in_gemarpts"),
            "relevantCategoriesSelectedForNotification": bid.get("relevant_categories_selected_for_notification"),
            "minAvgAnnualTurnover": bid.get("min_avg_annual_turnover"),
            "oemAvgTurnover": bid.get("oem_avg_turnover"),
            "yearsOfExperience": bid.get("years_of_experience"),
            "mseRelaxation": bid.get("mse_relaxation"),
            "startupRelaxation": bid.get("startup_relaxation"),
            "documentsRequired": bid.get("documents_required"),
            "showDocumentsToAllBidders": bid.get("show_documents_to_all_bidders"),
            "minBidsToDisableAutoExtension": bid.get("min_bids_to_disable_auto_extension"),
            "autoExtensionDays": bid.get("auto_extension_days"),
            "numberOfAutoExtensionCount": bid.get("number_of_auto_extension_count"),
            "bidToRaEnabled": bid.get("bid_to_ra_enabled"),
            "raQualificationRule": bid.get("ra_qualification_rule"),
            "typeOfBid": bid.get("type_of_bid"),
            "techClarificationTime": bid.get("tech_clarification_time"),
            "inspectionRequired": bid.get("inspection_required"),
            "estimatedBidValue": bid.get("estimated_bid_value"),
            "paymentTimelines": bid.get("payment_timelines"),
            "durationOfEPBG": bid.get("duration_of_epbg"),
            "consigneeCity": bid.get("consignee_city"),
            "eligibleSellerTypes": bid.get("eligible_seller_types"),
            "sellerRestrictionReason": bid.get("seller_restriction_reason"),
            "sellerTypeConfidence": bid.get("seller_type_confidence"),
        }
        
        return {
            "success": True,
            "data": normalized
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/bid-ai-analysis/{bid_no:path}")
def get_bid_ai_analysis(bid_no: str, request: Request):
    """Generate AI analysis for a bid by reading all available linked documents."""
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]

    user_id = validate_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    bid = DB_MANAGER.get_bid_by_no(bid_no)
    if not bid:
        raise HTTPException(status_code=404, detail="Bid not found")

    # Enforce user ownership where available.
    bid_user_id = bid.get("user_id")
    if bid_user_id is not None and str(bid_user_id) != str(user_id):
        raise HTTPException(status_code=403, detail="Not authorized for this bid")

    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENROUTER_API_KEY is not configured")

    model = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini").strip() or "openai/gpt-4o-mini"
    signature_payload = {
        "bid_no": bid.get("bid_no"),
        "document_link": bid.get("document_link"),
        "specification_document": bid.get("specification_document"),
        "boq_detail_document": bid.get("boq_detail_document"),
        "buyer_added_bid_specific_atc": bid.get("buyer_added_bid_specific_atc"),
        "additional_qualification_links": bid.get("additional_qualification_links"),
        "documents_required": bid.get("documents_required"),
        "last_seen_date": bid.get("last_seen_date"),
        "end_date": bid.get("end_date"),
        "bid_end_datetime": bid.get("bid_end_datetime"),
    }
    content_hash = hashlib.sha256(
        json.dumps(signature_payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()

    try:
        cached = DB_MANAGER.get_bid_ai_analysis_cache(bid_no=bid_no, model=model)
        if (
            cached
            and cached.get("analysis_text")
            and str(cached.get("content_hash") or "") == content_hash
        ):
            return {
                "success": True,
                "data": {
                    "analysis": cached.get("analysis_text"),
                    "sources": [],
                    "source_count": int(cached.get("source_count") or 0),
                    "document_chars": int(cached.get("document_chars") or 0),
                    "model": cached.get("model") or model,
                    "cached": True,
                    "cached_at": str(cached.get("updated_at") or ""),
                },
            }

        result = analyze_bid_documents(bid, api_key=api_key, model=model)
        DB_MANAGER.upsert_bid_ai_analysis_cache(
            bid_no=bid_no,
            content_hash=content_hash,
            model=model,
            analysis_text=str(result.get("analysis") or ""),
            source_count=int(result.get("source_count") or 0),
            document_chars=int(result.get("document_chars") or 0),
        )
        result["cached"] = False
        return {"success": True, "data": result}
    except requests.HTTPError as e:
        detail = str(e)
        try:
            detail = e.response.text  # type: ignore[attr-defined]
        except Exception:
            pass
        raise HTTPException(status_code=502, detail=f"AI provider error: {detail}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI analysis failed: {e}")


def _extract_showbid_id(document_link: Optional[str]) -> Optional[str]:
    if not document_link:
        return None
    match = re.search(r"showbidDocument/(\d+)", str(document_link), re.IGNORECASE)
    return match.group(1) if match else None


def _get_company_name_for_user(user_id: int) -> Optional[str]:
    profile = DB_MANAGER.get_company_profile(user_id) or {}
    company_name = profile.get("company_name") or profile.get("company_profile_title")
    return company_name.strip() if isinstance(company_name, str) else None


def _resolve_showbid_from_bid(bid: dict) -> Optional[str]:
    if not bid:
        return None
    if bid.get("showbid_id"):
        return str(bid.get("showbid_id"))
    document_link = bid.get("document_link") or bid.get("Document Link")
    return _extract_showbid_id(document_link)


@router.get("/bid-result")
def get_bid_result_status(request: Request, bid_no: str):
    """
    Fetch bid result details from GeM result view for the given bid_no.
    Stores snapshot in bid_results table and returns structured data.
    """
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]

    user_id = validate_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    bid = DB_MANAGER.get_bid_by_no(bid_no)
    if not bid:
        raise HTTPException(status_code=404, detail="Bid not found")

    showbid_id = _resolve_showbid_from_bid(bid)
    if not showbid_id:
        raise HTTPException(status_code=400, detail="showbidDocument id not found for this bid")

    existing = DB_MANAGER.get_bid_result_by_showbid(showbid_id)
    if existing and existing.get("is_financial_open"):
        participants = DB_MANAGER.get_bid_participants_by_showbid(showbid_id)
        if participants:
            return {
                "success": True,
                "data": {
                    **existing,
                    "participants": participants,
                },
            }

    try:
        html = fetch_bid_result_html(showbid_id)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch bid result view: {e}")

    parsed = parse_bid_result_html(html)
    company_name = _get_company_name_for_user(user_id)
    participants = build_participants(parsed["technical_map"], parsed["financial"], company_name)

    DB_MANAGER.insert_bid_result(
        bid_no=bid_no,
        showbid_id=showbid_id,
        bid_id=bid.get("id"),
        total_applied=parsed["total_applied"],
        total_qualified=parsed["total_qualified"],
        total_disqualified=parsed["total_disqualified"],
        is_financial_open=parsed["is_financial_open"],
        is_result_complete=parsed["is_result_complete"],
        winner_name=parsed["winner_name"],
    )
    DB_MANAGER.insert_bid_participants(showbid_id, participants, bid_id=bid.get("id"))

    return {
        "success": True,
        "data": {
            "bid_no": bid_no,
            "showbid_id": showbid_id,
            "bid_id": bid.get("id"),
            "total_applied": parsed["total_applied"],
            "total_qualified": parsed["total_qualified"],
            "total_disqualified": parsed["total_disqualified"],
            "is_financial_open": parsed["is_financial_open"],
            "is_result_complete": parsed["is_result_complete"],
            "winner_name": parsed["winner_name"],
            "participants": participants,
            "fetched_at": datetime.now().isoformat(),
        },
    }


@router.get("/bid-result/by-showbid/{showbid_id:path}")
def get_bid_result_by_showbid_id(request: Request, showbid_id: str):
    """
    Fetch bid result details directly using ShowBid ID (skips bid_no lookup).
    Stores snapshot in bid_results table and returns structured data.
    """
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]

    user_id = validate_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    # Validate showbid_id format (should be numeric)
    if not showbid_id.isdigit():
        raise HTTPException(status_code=400, detail="Invalid ShowBid ID format. Must be numeric.")

    existing = DB_MANAGER.get_bid_result_by_showbid(showbid_id)
    if existing and existing.get("is_financial_open"):
        participants = DB_MANAGER.get_bid_participants_by_showbid(showbid_id)
        if participants:
            return {
                "success": True,
                "data": {
                    **existing,
                    "participants": participants,
                },
            }

    try:
        html = fetch_bid_result_html(showbid_id)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch bid result view: {e}")

    parsed = parse_bid_result_html(html)
    company_name = _get_company_name_for_user(user_id)
    participants = build_participants(parsed["technical_map"], parsed["financial"], company_name)

    bid = DB_MANAGER.get_bid_by_showbid_id(showbid_id)
    bid_id = bid.get("id") if bid else None
    bid_no = bid.get("bid_no") if bid else None
    if not bid_no:
        bid_no = parsed.get("bid_no") or f"GEM/UNKNOWN/{showbid_id}"
    if not bid_id and bid_no and not bid:
        bid_from_no = DB_MANAGER.get_bid_by_no(bid_no)
        if bid_from_no:
            bid_id = bid_from_no.get("id")
            bid_no = bid_from_no.get("bid_no") or bid_no

    DB_MANAGER.update_bid_result_identity(showbid_id, bid_no, bid_id)

    DB_MANAGER.insert_bid_result(
        bid_no=bid_no,
        showbid_id=showbid_id,
        bid_id=bid_id,
        total_applied=parsed["total_applied"],
        total_qualified=parsed["total_qualified"],
        total_disqualified=parsed["total_disqualified"],
        is_financial_open=parsed["is_financial_open"],
        is_result_complete=parsed["is_result_complete"],
        winner_name=parsed["winner_name"],
    )
    DB_MANAGER.insert_bid_participants(showbid_id, participants, bid_id=bid_id)

    return {
        "success": True,
        "data": {
            "bid_no": bid_no,
            "showbid_id": showbid_id,
            "bid_id": bid_id,
            "total_applied": parsed["total_applied"],
            "total_qualified": parsed["total_qualified"],
            "total_disqualified": parsed["total_disqualified"],
            "is_financial_open": parsed["is_financial_open"],
            "is_result_complete": parsed["is_result_complete"],
            "winner_name": parsed["winner_name"],
            "participants": participants,
            "fetched_at": datetime.now().isoformat(),
        },
    }
