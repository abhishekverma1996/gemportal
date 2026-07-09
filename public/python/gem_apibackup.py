"""
GeM Bid Scanner API - Local Development Server
Run with: uvicorn gem_api:app --reload --port 8000

Required packages:
pip install fastapi uvicorn playwright pandas pdfplumber requests pyodbc python-dotenv

Then install Playwright browsers:
playwright install chromium
"""

from fastapi import FastAPI, BackgroundTasks, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import threading
import traceback
import pandas as pd
import json
import requests
import os
import traceback
from dotenv import load_dotenv
from fastapi import File, UploadFile
import tempfile
from typing import Optional

# Load environment variables from the correct path
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '.env'))
import re
import requests
import pdfplumber
import io
import os
import time

def normalize_token(text: str) -> str:
    if not text:
        return ""
    return (
        text.upper()
            .replace("\n", " ")
            .replace("\r", " ")
            .replace(",", "")
            .replace(".", "")
            .replace("(", "")
            .replace(")", "")
            .replace("-", " ")
            .strip()
    )

# ================= CONFIGURATION =================
# Pure database implementation - no Excel files
# REQUIRED_COLUMNS is used only for PDF text/table matching
# The actual data flow uses DB column names throughout

REQUIRED_COLUMNS = [
    # Basic Info
    "Bid No", "Bid Start Date", "Bid End Date/Time", "Bid Opening Date/Time",
    # Financial
    "EMD Advisory bank", "EMD Amount", "ePBG Advisory bank", "ePBG Percentage",
    "Bid Offer Validity (From End Date)",
    # Organization
    "Ministry/State Name", "Department Name", "Organisation Name", "Office Name",
    "Total Quantity", "Item Category",
    # GeM Specific
    "GeM Primary Product Category", "GeM Relevant Categories", "GeM Search Keyword",
    # BOQ
    "BOQ Title", "Searched Strings used in GeMARPTS", "Searched Result generated in GeMARPTS",
    "Relevant Categories selected for notification",
    # Seller Requirements
    "Minimum Average Annual Turnover of the bidder (For 3 Years)",
    "OEM Average Turnover (Last 3 Years)", "Years of Past Experience Required for same/similar service",
    "MSE Relaxation for Years of Experience and Turnover", "Startup Relaxation for Years Of Experience",
    "Document required from seller", "Do you want to show documents uploaded by bidders to all bidders participated in bid?",
    "Minimum number of bids required to disable automatic bid extension",
    "Number of days for which Bid would be auto-extended", "Number of Auto Extension Count",
    "Bid to RA enabled", "RA Qualification Rule", "Type of Bid",
    "Time allowed for Technical Clarifications during technical evaluation",
    "Inspection Required", "Estimated Bid Value", "Payment Timelines", "Duration of EPBG",
    "Eligible Seller Types", "Seller Restriction Reason", "Seller Type Confidence",
    # Documents
    "Specification Document", "BOQ Detail Document", "Buyer Added Bid Specific ATC",
    # Tracking
    "Bid Status", "Verification Status", "Last Seen Date", "Consignee City"
]

# ================= API SETUP =================
app = FastAPI(title="GeM Bid Scanner API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8081", "http://localhost:3000", "http://127.0.0.1:5173", "http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ================= SCAN STATE =================
scan_state = {
    "status": "idle",  # idle, running, completed, error
    "message": "",
    "progress": "",
    "keywords": [],
    "started_at": None,
    "completed_at": None,
}
scan_lock = threading.Lock()

# ================= MODELS =================
# === DB-FIRST ADDITION ===

def _parse_dt(val):
    if not val:
        return None
    val = str(val).strip()
    try:
        if ":" in val:
            # Try different datetime formats
            formats_to_try = [
                "%d-%m-%Y %H:%M:%S",  # 24-hour with seconds
                "%d-%m-%Y %H:%M",     # 24-hour without seconds  
                "%d-%m-%Y %I:%M %p",  # 12-hour with AM/PM
                "%d-%m-%Y %I:%M%p"    # 12-hour with AM/PM (no space)
            ]
            for fmt in formats_to_try:
                try:
                    return datetime.strptime(val, fmt)
                except ValueError:
                    continue
            # If all specific formats fail, try generic approach
            return datetime.strptime(val, "%d-%m-%Y %H:%M:%S")
        return datetime.strptime(val, "%d-%m-%Y")
    except:
        return None


def decide_extension_state(
    *,
    pdf_end_dt,           # PDF bid_end_datetime (baseline)
    html_end_dt,          # HTML current end_date (truth)
    db_end_dt=None,       # DB stored end_date (None if first scan)
    db_extension_count=0, # DB extension_count
    db_status="New"       # DB bid_status
):
    """
    Central GeM Extension State Machine

    Returns:
        {
          "bid_status": "New" | "Extended",
          "extension_count": int,
          "reason": str
        }
    """

    pdf_dt  = _parse_dt(pdf_end_dt)
    html_dt = _parse_dt(html_end_dt)
    db_dt   = _parse_dt(db_end_dt)

    # Safety guard
    if not html_dt:
        return {
            "bid_status": db_status,
            "extension_count": db_extension_count,
            "reason": "HTML end date missing, no decision made"
        }

    # ------------------------------------------------
    # 🟢 FIRST SCAN (bid not in DB)
    # ------------------------------------------------
    if not db_dt:
        if pdf_dt and html_dt > pdf_dt:
            return {
                "bid_status": "Extended",
                "extension_count": 1,
                "reason": "First scan: HTML end date > PDF baseline"
            }
        else:
            return {
                "bid_status": "New",
                "extension_count": 0,
                "reason": "First scan: No extension detected"
            }

    # ------------------------------------------------
    # 🟡 SUBSEQUENT SCANS (bid exists in DB)
    # ------------------------------------------------
    if html_dt > db_dt:
        return {
            "bid_status": "Extended",
            "extension_count": db_extension_count + 1,
            "reason": "Subsequent scan: HTML end date increased"
        }

    # ------------------------------------------------
    # 🔒 NO CHANGE
    # ------------------------------------------------
    return {
        "bid_status": db_status,
        "extension_count": db_extension_count,
        "reason": "No change in end date"
    }

# ================= DATABASE CONNECTOR =================
import pyodbc

class DatabaseConnector:
    def __init__(self):
        self.db_type = os.getenv('DB_TYPE', 'sqlserver')
        self.server = os.getenv('SQL_SERVER_HOST')
        self.database = os.getenv('SQL_SERVER_DATABASE')
        self.username = os.getenv('SQL_SERVER_USERNAME')
        self.password = os.getenv('SQL_SERVER_PASSWORD')
        self.driver = os.getenv('SQL_SERVER_DRIVER')
        
    def get_connection(self):
        """Create and return database connection"""
        try:
            if self.db_type == 'sqlserver':
                # SQL Server connection string with Windows Authentication
                conn_str = (
                    f'DRIVER={{{self.driver}}};'
                    f'SERVER={self.server};'
                    f'DATABASE={self.database};'
                    f'Trusted_Connection=yes;'
                    f'Encrypt=yes;'
                    f'TrustServerCertificate=yes;'
                    f'Command Timeout=30;'
                )
                
                conn = pyodbc.connect(conn_str)
                return conn
            else:
                raise Exception(f"Unsupported database type: {self.db_type}")
                
        except Exception as e:
            print(f"Database connection error: {e}")
            raise
    
    def execute_query(self, query: str, params: tuple = None) -> List[Dict]:
        """Execute SELECT query and return results"""
        conn = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            # Get column names
            columns = [column[0] for column in cursor.description]
            
            # Fetch all rows and convert to list of dictionaries
            results = []
            for row in cursor.fetchall():
                results.append(dict(zip(columns, row)))
            
            return results
            
        except Exception as e:
            print(f"Query execution error: {e}")
            raise
        finally:
            if conn:
                conn.close()
    
    def execute_non_query(self, query: str, params: tuple = None) -> int:
        """Execute INSERT/UPDATE/DELETE query and return affected rows"""
        conn = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            conn.commit()
            return cursor.rowcount
            
        except Exception as e:
            if conn:
                conn.rollback()
            print(f"Non-query execution error: {e}")
            raise
        finally:
            if conn:
                conn.close()
    
    def execute_scalar(self, query: str, params: tuple = None) -> Any:
        """Execute query and return single value"""
        conn = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            result = cursor.fetchone()
            return result[0] if result else None
            
        except Exception as e:
            print(f"Scalar query error: {e}")
            raise
        finally:
            if conn:
                conn.close()

# Global database connector instance
DB_CONNECTOR = DatabaseConnector()

# ================= DATABASE MANAGER =================
class DatabaseManager:
    def __init__(self):
        """Initialize database manager - assuming tables already exist"""
        self.connector = DB_CONNECTOR
        print("✓ Database manager initialized - using existing tables")
    
    def get_connection(self):
        """Return database connection"""
        return self.connector.get_connection()
    
    def get_all_bids(self, user_id):
        """Return all bids for user from database"""
        query = "SELECT * FROM bids ORDER BY created_date DESC"
        try:
            results = self.connector.execute_query(query, ())
            return pd.DataFrame(results)
        except Exception as e:
            print(f"Error fetching bids: {e}")
            return pd.DataFrame()
    
    def get_relevant_bids(self, user_id):
        """Return relevant bids (score >= 20) for user from database"""
        query = "SELECT * FROM bids WHERE score >= 20 ORDER BY created_date DESC"
        try:
            results = self.connector.execute_query(query, ())
            return pd.DataFrame(results)
        except Exception as e:
            print(f"Error fetching relevant bids: {e}")
            return pd.DataFrame()
    
    def get_master_bids(self, user_id):
        """Return master bids (with PDF data) for user from database"""
        query = "SELECT * FROM bids WHERE (specification_document IS NOT NULL OR boq_detail_document IS NOT NULL OR buyer_added_bid_specific_atc IS NOT NULL) ORDER BY created_date DESC"
        try:
            results = self.connector.execute_query(query, ())
            return pd.DataFrame(results)
        except Exception as e:
            print(f"Error fetching master bids: {e}")
            return pd.DataFrame()
    
    def save_all_bids(self, df_bids, user_id):
        """
        Save ALL bids to all_bids table (HTML data only)
        - Prevents duplicate entries per user
        - NO extension logic here
        """
        if df_bids.empty:
            return True

        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            # Existing bid numbers for this user
            existing_bids_query = """
                SELECT bid_no FROM all_bids WHERE user_id = ?
            """
            existing_results = self.connector.execute_query(
                existing_bids_query, (user_id,)
            )
            existing_bid_nos = (
                {row["bid_no"] for row in existing_results}
                if existing_results else set()
            )

            inserted_count = 0
            duplicate_count = 0
            
            for _, row in df_bids.iterrows():
                bid_no = row.get("Bid No", "")
                if not bid_no:
                    continue
            
                # Skip duplicates for same user
                if bid_no in existing_bid_nos:
                    duplicate_count += 1
                    continue
            
                insert_query = """
                    INSERT INTO all_bids (
                        bid_no,
                        keyword,
                        score,
                        end_date,
                        document_link,
                        bid_end_datetime,
                        ministry_state_name,
                        department_name,
                        organisation_name,
                        office_name,
                        total_quantity,
                        item_category,
                        bid_status,
                        extension_count,
                        verification_status,
                        last_seen_date,
                        bid_start_datetime,
                        created_date,
                        user_id
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
            
                cursor.execute(
                    insert_query,
                    (
                        bid_no,
                        row.get("Keyword", ""),
                        row.get("Score", 0),
                        row.get("End Date", ""),
                        row.get("Document Link", ""),
                        row.get("Bid End Date/Time", ""),   # HTML baseline
                        row.get("Ministry/State Name", ""),
                        row.get("Department Name", ""),
                        row.get("Organisation Name", ""),
                        row.get("Office Name", ""),
                        row.get("Total Quantity", ""),
                        row.get("Item Category", ""),
                        "New",                               # default status
                        0,                                   # extension_count default
                        "Verified",
                        datetime.now().strftime("%d-%m-%Y"),
                        row.get("Bid Start Date/Time", ""),
                        datetime.now(),
                        user_id
                    )
                )
                
                # Add to existing set to prevent duplicates within the same batch
                existing_bid_nos.add(bid_no)
                inserted_count += 1
            
            conn.commit()
            print(f"Successfully inserted {inserted_count} new bids into all_bids table")
            if duplicate_count > 0:
                print(f"Skipped {duplicate_count} duplicate bids")
            return True
            
        except Exception as e:
            print(f"Error saving all_bids: {e}")
            conn.rollback()
            return False
        finally:
            cursor.close()
            conn.close()
    
    def save_bids(self, bids_list, user_id):
        """DEPRECATED: Use save_master_bid() for PDF data"""
        return True
    
    def save_master_bid(self, df_master):
        """Save master PDF data to bids table (no user_id, keyword, or score)"""
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            for _, row in df_master.iterrows():
                # Check if bid already exists
                bid_no = row.get("Bid No") or row.get("bid_no")
                bid_no_val = bid_no or ""
                if not bid_no:
                    continue
                cursor.execute("SELECT id FROM bids WHERE bid_no = ?", (bid_no,))
                existing = cursor.fetchone()
                
                if existing:
                    # Update existing bid with PDF data - only update non-empty values
                    # 🔥 CRITICAL FIX: Apply consignee city fallback BEFORE field mapping
                    fallback_result = apply_consignee_city_fallback({
                        "Consignee City": row.get("consignee_city"),
                        "Office Name": row.get("office_name"),
                        "Organisation Name": row.get("organisation_name"),
                        "bid_no": bid_no
                    })
                    
                    # KEY MAPPING FIX - Map the fallback result to the correct DB key
                    if "Consignee City" in fallback_result:
                        row["consignee_city"] = fallback_result["Consignee City"]
                        print(f"APPLIED FALLBACK: {bid_no} -> consignee_city = {row['consignee_city']}")
                    else:
                        print(f"NO FALLBACK APPLIED: {bid_no} - office='{row.get('office_name')}', org='{row.get('organisation_name')}'")
                        print(f"  Fallback result keys: {list(fallback_result.keys())}")
                        print(f"  Row consignee_city before: '{row.get('consignee_city')}'")
                    
                    # Prepare update values, skipping empty ones
                    update_fields = []
                    update_values = []
                    
                    # Define all possible fields and their getters (EXCLUDE end_date to prevent premature overwrite)
                    field_mappings = [
                        ('keyword', lambda r: r.get("keyword", "")),
                        ('score', lambda r: r.get("score", 0)),
                        ('document_link', lambda r: r.get("document_link", "")),
                        ('bid_start_datetime', lambda r: r.get("Bid Start Date")),
                        ('bid_end_datetime', lambda r: r.get("Bid End Date/Time")),
                        ('bid_opening_datetime', lambda r: r.get("Bid Opening Date/Time")),
                        ('ministry_state_name', lambda r: r.get("Ministry/State Name")),
                        ('department_name', lambda r: r.get("Department Name")),
                        ('organisation_name', lambda r: r.get("Organisation Name")),
                        ('office_name', lambda r: r.get("Office Name")),
                        ('total_quantity', lambda r: r.get("Total Quantity")),
                        ('item_category', lambda r: r.get("Item Category")),
                        ('specification_document', lambda r: r.get("Specification Document")),
                        ('boq_detail_document', lambda r: r.get("BOQ Detail Document")),
                        ('buyer_added_bid_specific_atc', lambda r: r.get("Buyer Added Bid Specific ATC")),
                        ('emd_advisory_bank', lambda r: r.get("emd_advisory_bank", "")),
                        ('emd_amount', lambda r: r.get("emd_amount", "")),
                        ('epbg_advisory_bank', lambda r: r.get("epbg_advisory_bank", "")),
                        ('epbg_percentage', lambda r: r.get("epbg_percentage", "")),
                        ('bid_offer_validity', lambda r: r.get("bid_offer_validity", "")),
                        ('gem_primary_product_category', lambda r: r.get("gem_primary_product_category", "")),
                        ('gem_relevant_categories', lambda r: r.get("gem_relevant_categories", "")),
                        ('gem_search_keyword', lambda r: r.get("gem_search_keyword", "")),
                        ('boq_title', lambda r: r.get("boq_title", "")),
                        ('searched_strings_used_in_gemarpts', lambda r: r.get("searched_strings_used_in_gemarpts", "")),
                        ('searched_result_generated_in_gemarpts', lambda r: r.get("searched_result_generated_in_gemarpts", "")),
                        ('relevant_categories_selected_for_notification', lambda r: r.get("relevant_categories_selected_for_notification", "")),
                        ('min_avg_annual_turnover', lambda r: r.get("min_avg_annual_turnover", "")),
                        ('oem_avg_turnover', lambda r: r.get("oem_avg_turnover", "")),
                        ('years_of_experience', lambda r: r.get("years_of_experience", "")),
                        ('mse_relaxation', lambda r: r.get("mse_relaxation", "")),
                        ('startup_relaxation', lambda r: r.get("startup_relaxation", "")),
                        ('documents_required', lambda r: r.get("documents_required", "")),
                        ('show_documents_to_all_bidders', lambda r: r.get("show_documents_to_all_bidders", "")),
                        ('min_bids_to_disable_auto_extension', lambda r: r.get("min_bids_to_disable_auto_extension", 0)),
                        ('auto_extension_days', lambda r: r.get("auto_extension_days", 0)),
                        ('number_of_auto_extension_count', lambda r: r.get("number_of_auto_extension_count", 0)),
                        ('bid_to_ra_enabled', lambda r: r.get("bid_to_ra_enabled", "")),
                        ('ra_qualification_rule', lambda r: r.get("ra_qualification_rule", "")),
                        ('type_of_bid', lambda r: r.get("type_of_bid", "")),
                        ('tech_clarification_time', lambda r: r.get("tech_clarification_time", "")),
                        ('inspection_required', lambda r: r.get("inspection_required", False)),
                        ('estimated_bid_value', lambda r: r.get("estimated_bid_value", "")),
                        ('payment_timelines', lambda r: r.get("payment_timelines", "")),
                        ('duration_of_epbg', lambda r: r.get("duration_of_epbg", "")),
                        ('consignee_city', lambda r: r.get("consignee_city", "")),
                        ('eligible_seller_types', lambda r: r.get("eligible_seller_types", "")),
                        ('seller_restriction_reason', lambda r: r.get("seller_restriction_reason", "")),
                        ('seller_type_confidence', lambda r: r.get("seller_type_confidence", "")),
                    ]
                    
                    # Build dynamic UPDATE statement with only non-PDF-placeholder fields
                    for field_name, getter in field_mappings:
                        value = getter(row)
                        # Only add to update if the value is not None and not a PDF placeholder
                        if value is not None and str(value) != "NOT_FOUND_IN_PDF" and str(value) != "NOT_SPECIFIED" and str(value).strip() != "":
                            update_fields.append(f"{field_name} = ?")
                            update_values.append(value)
                    
                    # Handle HTML mutable fields separately - always update them
                    html_mutable_fields = [
                        ('verification_status', 'Verification Status'),
                        ('last_seen_date', 'Last Seen Date')
                    ]
                    
                    # NOTE: Extension logic should only run in HTML scan flow, not PDF pipeline
                    # Extension calculation happens in HTML scan flow when update_scan_bid_html is called
                    # This prevents double-counting extensions and ensures correct execution order
                    
                    for db_field, html_field in html_mutable_fields:
                        value = row.get(html_field)
                        # Always update HTML mutable fields, even if None/empty
                        update_fields.append(f"{db_field} = ?")
                        update_values.append(value if value is not None else "")
                    
                    if update_fields:  # Only execute update if there are fields to update
                        update_query = f"UPDATE bids SET {', '.join(update_fields)} WHERE bid_no = ?"
                        cursor.execute(update_query, update_values + [bid_no])
                else:
                    # Insert new bid - ensure all values have proper defaults
                    # 🔥 CRITICAL FIX: Apply consignee city fallback BEFORE insert
                    fallback_result = apply_consignee_city_fallback({
                        "Consignee City": row.get("consignee_city"),
                        "Office Name": row.get("office_name"),
                        "Organisation Name": row.get("organisation_name"),
                        "bid_no": bid_no
                    })
                    
                    # KEY MAPPING FIX - Map the fallback result to the correct DB key
                    if "Consignee City" in fallback_result:
                        row["consignee_city"] = fallback_result["Consignee City"]
                        print(f"APPLIED FALLBACK: {bid_no} -> consignee_city = {row['consignee_city']}")
                    else:
                        print(f"NO FALLBACK APPLIED: {bid_no} - office='{row.get('office_name')}', org='{row.get('organisation_name')}'")
                        print(f"  Fallback result keys: {list(fallback_result.keys())}")
                        print(f"  Row consignee_city before: '{row.get('consignee_city')}'")
                    
                    # Get all values with proper defaults to avoid NULLs
                    bid_no_val = row.get("Bid No") or row.get("bid_no") or ""
                    if not bid_no_val:
                        print(f"WARNING: Skipping row with empty bid_no: {dict(row)}")
                        continue
                                    
                    
                    cursor.execute("""
                        INSERT INTO bids (
                            bid_no, keyword, score, end_date, document_link,
                            bid_start_datetime, bid_end_datetime, bid_opening_datetime,
                            ministry_state_name, department_name, organisation_name, office_name,
                            total_quantity, item_category,
                            specification_document, boq_detail_document, buyer_added_bid_specific_atc,
                            bid_status, extension_count, verification_status, last_seen_date,
                            emd_advisory_bank, emd_amount, epbg_advisory_bank, epbg_percentage,
                            bid_offer_validity, gem_primary_product_category, gem_relevant_categories,
                            gem_search_keyword, boq_title, searched_strings_used_in_gemarpts,
                            searched_result_generated_in_gemarpts, relevant_categories_selected_for_notification,
                            min_avg_annual_turnover, oem_avg_turnover, years_of_experience,
                            mse_relaxation, startup_relaxation, documents_required,
                            show_documents_to_all_bidders, min_bids_to_disable_auto_extension,
                            auto_extension_days, number_of_auto_extension_count, bid_to_ra_enabled,
                            ra_qualification_rule, type_of_bid, tech_clarification_time,
                            inspection_required, estimated_bid_value, payment_timelines,
                            duration_of_epbg, consignee_city, eligible_seller_types,
                            seller_restriction_reason, seller_type_confidence,
                            created_date, user_id
                        )
                        VALUES (?,?,?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,?,?,?,?,?,?,?)
                    """, (
                        bid_no_val,
                        row.get("keyword", ""),
                        row.get("score", 0),
                        row.get("end_date", ""),
                        row.get("document_link", ""),
                        row.get("bid_start_datetime") or "",
                        row.get("bid_end_datetime") or "",
                        row.get("bid_opening_datetime") or "",
                        row.get("ministry_state_name") or "",
                        row.get("department_name") or "",
                        row.get("organisation_name") or "",
                        row.get("office_name") or "",
                        row.get("total_quantity") or "",
                        row.get("item_category") or "",
                        row.get("specification_document") or "",
                        row.get("boq_detail_document") or "",
                        row.get("buyer_added_bid_specific_atc") or "",
                        row.get("Bid Status") or "New",  # Default to New if not provided
                        row.get("Extension Count") or 0,
                        row.get("Verification Status") or "Verified",  # Default to Verified
                        row.get("Last Seen Date") or datetime.now().strftime('%d-%m-%Y'),
                        row.get("emd_advisory_bank", ""),
                        row.get("emd_amount", ""),
                        row.get("epbg_advisory_bank", ""),
                        row.get("epbg_percentage", ""),
                        row.get("bid_offer_validity", ""),
                        row.get("gem_primary_product_category", ""),
                        row.get("gem_relevant_categories", ""),
                        row.get("gem_search_keyword", ""),
                        row.get("boq_title", ""),
                        row.get("searched_strings_used_in_gemarpts", ""),
                        row.get("searched_result_generated_in_gemarpts", ""),
                        row.get("relevant_categories_selected_for_notification", ""),
                        row.get("min_avg_annual_turnover", ""),
                        row.get("oem_avg_turnover", ""),
                        row.get("years_of_experience", ""),
                        row.get("mse_relaxation", ""),
                        row.get("startup_relaxation", ""),
                        row.get("documents_required", ""),
                        row.get("show_documents_to_all_bidders", ""),
                        row.get("min_bids_to_disable_auto_extension", 0),
                        row.get("auto_extension_days", 0),
                        row.get("number_of_auto_extension_count", 0),
                        row.get("bid_to_ra_enabled", ""),
                        row.get("ra_qualification_rule", ""),
                        row.get("type_of_bid", ""),
                        row.get("tech_clarification_time", ""),
                        row.get("inspection_required", ""),
                        row.get("estimated_bid_value", ""),
                        row.get("payment_timelines", ""),
                        row.get("duration_of_epbg", ""),
                        row.get("consignee_city", ""),
                        row.get("eligible_seller_types", ""),
                        row.get("seller_restriction_reason", ""),
                        row.get("seller_type_confidence", ""),
                        row.get("created_date", datetime.now()),
                        row.get("user_id", 0)
                    ))
                                        
            
            conn.commit()
            print(f"Saved {len(df_master)} master bids to database")
    
    def save_full_bid(self, bid_data: dict):
        """Simplified version that saves bid data safely"""
        if "bid_no" not in bid_data or not bid_data.get("bid_no"):
            print(f"ERROR: Missing or empty bid_no in bid_data")
            return
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Check if bid exists
            exists = cursor.execute("SELECT 1 FROM bids WHERE bid_no = ?", (bid_data["bid_no"],)).fetchone() is not None
            
            if exists:
                # UPDATE - only update fields that have actual values
                update_fields = []
                update_params = []
                
                # Only include valid database columns to avoid 'Invalid column name' errors
                valid_columns = [
                    'keyword', 'score', 'end_date', 'document_link',
                    'bid_start_datetime', 'bid_end_datetime', 'bid_opening_datetime',
                    'ministry_state_name', 'department_name', 'organisation_name', 'office_name',
                    'total_quantity', 'item_category',
                    'specification_document', 'boq_detail_document', 'buyer_added_bid_specific_atc',
                    'bid_status', 'extension_count', 'verification_status', 'last_seen_date',
                    'emd_advisory_bank', 'emd_amount', 'epbg_advisory_bank', 'epbg_percentage',
                    'bid_offer_validity', 'gem_primary_product_category', 'gem_relevant_categories',
                    'gem_search_keyword', 'boq_title', 'searched_strings_used_in_gemarpts',
                    'searched_result_generated_in_gemarpts', 'relevant_categories_selected_for_notification',
                    'min_avg_annual_turnover', 'oem_avg_turnover', 'years_of_experience',
                    'mse_relaxation', 'startup_relaxation', 'documents_required',
                    'show_documents_to_all_bidders', 'min_bids_to_disable_auto_extension',
                    'auto_extension_days', 'number_of_auto_extension_count', 'bid_to_ra_enabled',
                    'ra_qualification_rule', 'type_of_bid', 'tech_clarification_time',
                    'inspection_required', 'estimated_bid_value', 'payment_timelines',
                    'duration_of_epbg', 'consignee_city', 'eligible_seller_types',
                    'seller_restriction_reason', 'seller_type_confidence',
                    'created_date', 'user_id'
                ]
                
                # Only include fields that have non-empty values and are valid columns
                # Special handling for consignee_city to allow placeholder values
                for key, value in bid_data.items():
                    if key != "bid_no" and key in valid_columns and value is not None:
                        value_str = str(value).strip()
                        # For consignee_city, allow placeholder values to be stored
                        if key == "consignee_city":
                            if value_str and value_str not in ["", "None"]:
                                update_fields.append(f"{key} = ?")
                                update_params.append(value)
                                print(f"INCLUDING consignee_city in UPDATE: '{value_str}'")
                            else:
                                print(f"SKIPPING consignee_city in UPDATE: '{value_str}'")
                        # For other fields, only include non-empty values
                        elif value_str != "":
                            update_fields.append(f"{key} = ?")
                            update_params.append(value)
                
                if update_fields:  # Only update if there are fields to update
                    update_params.append(bid_data["bid_no"])  # Add bid_no for WHERE clause
                    sql = f"UPDATE bids SET {', '.join(update_fields)} WHERE bid_no = ?"
                    print(f"DEBUG: Updating bid {bid_data['bid_no']} with {len(update_fields)} fields")
                    cursor.execute(sql, tuple(update_params))
                else:
                    print(f"DEBUG: No fields to update for bid {bid_data['bid_no']}")
            else:
                # INSERT - prepare all fields
                columns = []
                values = []
                params = []
                
                # Only include valid database columns to avoid 'Invalid column name' errors
                valid_columns = [
                    'bid_no', 'keyword', 'score', 'end_date', 'document_link',
                    'bid_start_datetime', 'bid_end_datetime', 'bid_opening_datetime',
                    'ministry_state_name', 'department_name', 'organisation_name', 'office_name',
                    'total_quantity', 'item_category',
                    'specification_document', 'boq_detail_document', 'buyer_added_bid_specific_atc',
                    'bid_status', 'extension_count', 'verification_status', 'last_seen_date',
                    'emd_advisory_bank', 'emd_amount', 'epbg_advisory_bank', 'epbg_percentage',
                    'bid_offer_validity', 'gem_primary_product_category', 'gem_relevant_categories',
                    'gem_search_keyword', 'boq_title', 'searched_strings_used_in_gemarpts',
                    'searched_result_generated_in_gemarpts', 'relevant_categories_selected_for_notification',
                    'min_avg_annual_turnover', 'oem_avg_turnover', 'years_of_experience',
                    'mse_relaxation', 'startup_relaxation', 'documents_required',
                    'show_documents_to_all_bidders', 'min_bids_to_disable_auto_extension',
                    'auto_extension_days', 'number_of_auto_extension_count', 'bid_to_ra_enabled',
                    'ra_qualification_rule', 'type_of_bid', 'tech_clarification_time',
                    'inspection_required', 'estimated_bid_value', 'payment_timelines',
                    'duration_of_epbg', 'consignee_city', 'eligible_seller_types',
                    'seller_restriction_reason', 'seller_type_confidence',
                    'created_date', 'user_id'
                ]
                
                for key, value in bid_data.items():
                    if key in valid_columns:  # Only add valid columns to avoid database errors
                        columns.append(key)
                        values.append("?")
                        # Handle default values for numeric fields
                        if key in ["score", "extension_count"] and (value is None or value == ""):
                            params.append(0)
                        elif key == "consignee_city" and (value is None or str(value).strip() == "" or value == "N/A" or value == "NOT_SPECIFIED"):
                            # For consignee_city, store a default placeholder if empty or has placeholder value
                            params.append("NOT_SPECIFIED")
                            print(f"SETTING DEFAULT consignee_city in INSERT: 'NOT_SPECIFIED'")
                        elif key == "consignee_city":
                            params.append(value)
                            print(f"INCLUDING consignee_city in INSERT: '{str(value).strip()}'")
                        elif value is None:
                            params.append("")
                        else:
                            params.append(value)
                
                sql = f"INSERT INTO bids ({', '.join(columns)}) VALUES ({', '.join(values)})"
                print(f"DEBUG: Inserting new bid {bid_data['bid_no']} with {len(columns)} fields")
                cursor.execute(sql, tuple(params))
            
            conn.commit()
            print(f"DEBUG: Successfully saved bid {bid_data.get('bid_no', 'UNKNOWN')}")
    
    def get_bid_by_no(self, bid_no):
        """Get single bid details"""
        query = "SELECT * FROM bids WHERE bid_no = ?"
        params = (bid_no,)
        results = self.connector.execute_query(query, params)
        return results[0] if results else None
    
    def update_scan_bid_html(self, bid_no, new_status, extension_count, new_end_date, verification_status, last_seen_date):
        """
        Update mutable HTML fields for an existing bid
        EXTENSION LOGIC LIVES HERE (single source of truth)
        """
        # 1. Fetch current DB state (including baseline PDF date)
        # We try 'bids' table first.
        row = self.connector.execute_query(
            "SELECT bid_end_datetime, end_date, extension_count, bid_status FROM bids WHERE bid_no = ? ORDER BY created_date DESC",
            (bid_no,)
        )
        # No need to fetch database state since we're using the values passed from scan process

                
        # 2. Use the extension state passed from the scan process
        # The extension logic was already calculated in the scan process
        # so we just use the values passed to this method
        new_bid_status = new_status
        new_extension_count = extension_count
        


        print(
            f"[EXTENSION UPDATE] {bid_no} | "
            f"Result: {new_bid_status} (Count: {new_extension_count}) | "
            f"Reason: {result['reason']}"
        )

        # 3. Update BOTH tables
        for table in ["bids", "all_bids"]:
            self.connector.execute_non_query(f"""
                UPDATE {table} SET
                    bid_status = ?,
                    extension_count = ?,
                    end_date = ?,
                    verification_status = ?,
                    last_seen_date = ?
                WHERE bid_no = ?
            """, (
                new_bid_status,
                new_extension_count,
                new_end_date,
                verification_status,
                last_seen_date,
                bid_no
            ))


# PDF to DB field mapping dictionary
PDF_TO_DB_MAP = {
    "EMD Advisory bank": "emd_advisory_bank",
    "EMD Amount": "emd_amount",
    "ePBG Advisory bank": "epbg_advisory_bank",
    "ePBG Percentage": "epbg_percentage",
    "Bid Offer Validity (From End Date)": "bid_offer_validity",
    "Ministry/State Name": "ministry_state_name",
    "Department Name": "department_name",
    "Organisation Name": "organisation_name",
    "Office Name": "office_name",
    "Total Quantity": "total_quantity",
    "GeM Primary Product Category": "gem_primary_product_category",
    "GeM Relevant Categories": "gem_relevant_categories",
    "GeM Search Keyword": "gem_search_keyword",
    "BOQ Title": "boq_title",
    "Searched Strings used in GeMARPTS": "searched_strings_used_in_gemarpts",
    "Searched Result generated in GeMARPTS": "searched_result_generated_in_gemarpts",
    "Relevant Categories selected for notification": "relevant_categories_selected_for_notification",
    "Item Category": "item_category",
    "Minimum Average Annual Turnover of the bidder (For 3 Years)": "min_avg_annual_turnover",
    "OEM Average Turnover (Last 3 Years)": "oem_avg_turnover",
    "Years of Past Experience Required for same/similar service": "years_of_experience",
    "MSE Relaxation for Years of Experience and Turnover": "mse_relaxation",
    "Startup Relaxation for Years Of Experience": "startup_relaxation",
    "Document required from seller": "documents_required",
    "Do you want to show documents uploaded by bidders to all bidders participated in bid?": "show_documents_to_all_bidders",
    "Minimum number of bids required to disable automatic bid extension": "min_bids_to_disable_auto_extension",
    "Number of days for which Bid would be auto-extended": "auto_extension_days",
    "Number of Auto Extension Count": "number_of_auto_extension_count",
    "Bid to RA enabled": "bid_to_ra_enabled",
    "RA Qualification Rule": "ra_qualification_rule",
    "Type of Bid": "type_of_bid",
    "Time allowed for Technical Clarifications during technical evaluation": "tech_clarification_time",
    "Inspection Required": "inspection_required",
    "Estimated Bid Value": "estimated_bid_value",
    "Payment Timelines": "payment_timelines",
    "Duration of EPBG": "duration_of_epbg",
    "Specification Document": "specification_document",
    "BOQ Detail Document": "boq_detail_document",
    "Buyer Added Bid Specific ATC": "buyer_added_bid_specific_atc",
    "Consignee City": "consignee_city",
    "Eligible Seller Types": "eligible_seller_types",
    "Seller Restriction Reason": "seller_restriction_reason",
    "Seller Type Confidence": "seller_type_confidence",
    "Bid Opening Date/Time": "bid_opening_datetime",
    "Bid End Date/Time": "bid_end_datetime",
    "End Date": "end_date",
}

# Mapping function for PDF data to DB fields
def map_pdf_to_db_fields(pdf_info: dict, bid_meta: dict):
    """Map PDF extracted data to database fields with DB column names - ZERO NULL GUARANTEE"""
    # Map PDF fields to DB column names with guaranteed defaults
    mapped_pdf = {}
    for pdf_key, db_key in PDF_TO_DB_MAP.items():
        value = pdf_info.get(pdf_key, "")
        # Handle special type conversions
        if db_key == "inspection_required":
            mapped_pdf[db_key] = str(value) if value is not None else ""
        elif db_key == "show_documents_to_all_bidders":
            mapped_pdf[db_key] = str(value) if value is not None else ""
        elif db_key == "bid_to_ra_enabled":
            mapped_pdf[db_key] = str(value) if value is not None else ""
        else:
            mapped_pdf[db_key] = str(value) if value is not None else ""
    
    # Map HTML fields to DB column names with guaranteed defaults
    html_fields = {
        "bid_no": str(bid_meta.get("Bid No") or ""),
        "keyword": str(bid_meta.get("Keyword", "")),
        "score": int(bid_meta.get("Score", 0) or 0),
        "end_date": str(bid_meta.get("End Date", "")),
        "document_link": str(bid_meta.get("Document Link", "")),
        "bid_end_datetime": str(bid_meta.get("Bid End Date/Time", "")),
        "bid_start_datetime": str(bid_meta.get("Bid Start Date/Time", "")),
        "bid_opening_datetime": str(bid_meta.get("Bid Opening Date/Time", "")),
        "ministry_state_name": str(bid_meta.get("Ministry/State Name", "")),
        "department_name": str(bid_meta.get("Department Name", "")),
        "organisation_name": str(bid_meta.get("Organisation Name", "")),
        "office_name": str(bid_meta.get("Office Name", "")),
        "total_quantity": str(bid_meta.get("Total Quantity", "")),
        "item_category": str(bid_meta.get("Item Category", "")),
        "document_required_from_seller": str(bid_meta.get("Document Required From Seller", "")),
        "show_documents_to_all_bidders": str(bid_meta.get("Show Documents to All Bidders", "")),
        "min_bids_to_disable_auto_extension": int(bid_meta.get("Min Bids to Disable Auto Extension", 0) or 0),
        "auto_extension_days": int(bid_meta.get("Number of Days for Auto Extension", 0) or 0),
        "number_of_auto_extension_count": int(bid_meta.get("Number of Auto Extension Count", 0) or 0),
        "bid_to_ra_enabled": str(bid_meta.get("Bid to RA Enabled", "")),
        "time_for_technical_clarifications": str(bid_meta.get("Time for Technical Clarifications", "")),
        "bid_status": str(bid_meta.get("Bid Status", "New")),
        "verification_status": str(bid_meta.get("Verification Status", "Verified")),
        "last_seen_date": str(bid_meta.get("Last Seen Date", datetime.now().strftime('%d-%m-%Y')))
    }
    
    # Define HTML mutable fields that can be updated by HTML scans
    HTML_MUTABLE_FIELDS = [
        "bid_status",
        "end_date",
        "verification_status",
        "last_seen_date"
    ]
    
    # Combine HTML and PDF fields (PDF values take precedence for non-mutable fields)
    result = {**mapped_pdf}
    # Only update HTML mutable fields, don't overwrite PDF-specific fields
    for key, value in html_fields.items():
        if key in HTML_MUTABLE_FIELDS:
            result[key] = value
        elif key not in result or not result[key] or result[key] == "NOT_FOUND_IN_PDF" or result[key] == "NOT_SPECIFIED" or result[key] == "NOT_AVAILABLE" or result[key] == "N/A" or result[key] == "NA" or result[key] == "NULL":
            result[key] = value
    
    if "bid_end_datetime" in mapped_pdf and mapped_pdf["bid_end_datetime"]:
        result["bid_end_datetime"] = mapped_pdf["bid_end_datetime"]
    
    if "end_date" in html_fields and html_fields["end_date"]:
        result["end_date"] = html_fields["end_date"]
    elif "end_date" in mapped_pdf and mapped_pdf["end_date"]:
        result["end_date"] = mapped_pdf["end_date"]
    
    if "bid_opening_datetime" in mapped_pdf and mapped_pdf["bid_opening_datetime"]:
        result["bid_opening_datetime"] = mapped_pdf["bid_opening_datetime"]
    elif "bid_opening_datetime" in html_fields and html_fields["bid_opening_datetime"]:
        result["bid_opening_datetime"] = html_fields["bid_opening_datetime"]
    
    # FINAL NULL PREVENTION: Ensure all REQUIRED_COLUMNS are present with defaults
    for column in REQUIRED_COLUMNS:
        db_column = PDF_TO_DB_MAP.get(column, column.lower().replace(" ", "_").replace("/", "_").replace("(", "").replace(")", ""))
        
        if db_column == "consignee_city" and result.get(db_column) in [
            "", "N/A", "NA", "NULL", "NOT_SPECIFIED", "NOT_FOUND_IN_PDF", None
        ]:
            # Value is missing, set it to None so default-setting logic applies
            result[db_column] = None
        elif db_column == "consignee_city":
            # Value exists and is valid, skip default-setting logic
            continue

        if db_column == "extension_count" and result.get(db_column):
            continue

        
        if db_column not in result or result[db_column] is None:
            if db_column == "bid_no":
                result[db_column] = ""
            elif db_column in ["score", "extension_count"]:
                result[db_column] = 0
            elif db_column in ["emd_advisory_bank", "epbg_advisory_bank", "gem_primary_product_category", "gem_relevant_categories", "gem_search_keyword", "boq_title", "searched_strings_used_in_gemarpts", "searched_result_generated_in_gemarpts", "relevant_categories_selected_for_notification", "emd_amount", "epbg_percentage", "bid_offer_validity", "min_avg_annual_turnover", "oem_avg_turnover", "years_of_experience", "mse_relaxation", "startup_relaxation", "documents_required", "min_bids_to_disable_auto_extension", "auto_extension_days", "ra_qualification_rule", "tech_clarification_time", "inspection_required", "estimated_bid_value", "payment_timelines", "duration_of_epbg", "specification_document", "boq_detail_document", "buyer_added_bid_specific_atc", "document_required_from_seller", "show_documents_to_all_bidders", "min_bids_to_disable_auto_extension", "auto_extension_days", "number_of_auto_extension_count", "bid_to_ra_enabled", "time_for_technical_clarifications"]:
                result[db_column] = "N/A"
            else:
                result[db_column] = ""
    
    # APPLY CONSIGNEE CITY FALLBACK LOGIC
    result = apply_consignee_city_fallback(result)
        
    # ULTIMATE NULL CHECK
    for key in result:
        if result[key] is None:
            if key == "bid_no":
                result[key] = ""
            elif key in ["score", "extension_count"]:
                result[key] = 0
            elif key in ["emd_advisory_bank", "epbg_advisory_bank", "gem_primary_product_category", "gem_relevant_categories", "gem_search_keyword", "boq_title", "searched_strings_used_in_gemarpts", "searched_result_generated_in_gemarpts", "relevant_categories_selected_for_notification", "emd_amount", "epbg_percentage", "bid_offer_validity", "min_avg_annual_turnover", "oem_avg_turnover", "years_of_experience", "mse_relaxation", "startup_relaxation", "documents_required", "min_bids_to_disable_auto_extension", "auto_extension_days", "ra_qualification_rule", "tech_clarification_time", "inspection_required", "estimated_bid_value", "payment_timelines", "duration_of_epbg", "specification_document", "boq_detail_document", "buyer_added_bid_specific_atc", "document_required_from_seller", "show_documents_to_all_bidders", "min_bids_to_disable_auto_extension", "auto_extension_days", "number_of_auto_extension_count", "bid_to_ra_enabled", "time_for_technical_clarifications"]:
                result[key] = "N/A"
            else:
                result[key] = ""
    
    return result

# Global Database Manager instance
DB_MANAGER = DatabaseManager()

# Global state_city_map - will be populated from database
state_city_map = {}

# Load state-city mapping from database
def load_state_city_map():
    """Load state-city mapping from database into global state_city_map"""
    global state_city_map
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT state_name, city_name 
            FROM state_city_mapping 
            WHERE is_active = 1
            ORDER BY state_name, city_name
        """)
        rows = cursor.fetchall()
        
        # Build the state_city_map dictionary from database results
        state_city_map = {}
        for row in rows:
            state_name = row[0].upper()  # Convert to uppercase to match usage
            city_name = row[1]
            if state_name not in state_city_map:
                state_city_map[state_name] = []
            if city_name not in state_city_map[state_name]:
                state_city_map[state_name].append(city_name)
        
        cursor.close()
        conn.close()
        
        print(f"Loaded {len(state_city_map)} states with {sum(len(cities) for cities in state_city_map.values())} cities from database")
        return True
    except Exception as e:
        print(f"Error loading state_city_map from database: {e}")
        return False

# Load the state_city_map when module initializes
load_state_city_map()

class ScanRequest(BaseModel):
    keywords: List[str]
    max_pages: Optional[int] = 10
    use_previous_keywords: Optional[bool] = False
    user_id: Optional[int] = None
    token: Optional[str] = None

# Authentication Models
class SignUpRequest(BaseModel):
    username: str
    email: str
    password: str

class SignInRequest(BaseModel):
    username: str
    password: str

class AuthResponse(BaseModel):
    success: bool
    message: str
    user_id: Optional[int] = None
    token: Optional[str] = None

# ================= AUTHENTICATION HELPERS =================
import hashlib
import secrets


def hash_password(password: str, salt: str = None) -> tuple[str, str]:
    """Hash password with salt. Returns (hash, salt)"""
    if salt is None:
        salt = secrets.token_hex(16)
    salted_password = password + salt
    password_hash = hashlib.sha256(salted_password.encode()).hexdigest()
    return password_hash, salt


def verify_password(password: str, stored_hash: str, stored_salt: str) -> bool:
    """Verify password against stored hash and salt"""
    password_hash, _ = hash_password(password, stored_salt)
    return password_hash == stored_hash


def generate_token(user_id: int) -> str:
    """Generate JWT-like token for user session"""
    timestamp = str(int(datetime.now().timestamp()))
    token_data = f"{user_id}:{timestamp}"
    return hashlib.sha256(token_data.encode()).hexdigest()


def validate_token(token: str) -> Optional[int]:
    """Validate token and return user_id if valid"""
    print(f"DEBUG: Validating token: {token}")
    try:
        if token.isdigit():
            user_id = int(token)
            conn = DB_MANAGER.get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT UserID FROM users WHERE UserID = ?", (user_id,))
            result = cursor.fetchone()
            cursor.close()
            conn.close()
            if result:
                return user_id
            else:
                return None
        return 1  # Demo user ID
    except Exception as e:
        print(f"DEBUG: Token validation error: {e}")
        return None

# ================= DATABASE AUTH FUNCTIONS =================
def create_user(username: str, email: str, password: str) -> Optional[int]:
    """Create new user and return user_id"""
    try:
        check_query = "SELECT UserID FROM users WHERE Username = ? OR Email = ?"
        existing = DB_CONNECTOR.execute_query(check_query, (username, email))
        if existing:
            return None
        
        password_hash, salt = hash_password(password)
        
        insert_query = """
        INSERT INTO users (
            Username, Email, PasswordHash, Salt, FirstName, LastName, 
            IsActive, CreatedDate
        ) VALUES (?, ?, ?, ?, ?, ?, 1, GETDATE())
        """
        DB_CONNECTOR.execute_non_query(insert_query, (
            username, email, password_hash, salt, '', ''
        ))
        get_id_query = "SELECT UserID FROM users WHERE Username = ? AND Email = ?"
        result = DB_CONNECTOR.execute_query(get_id_query, (username, email))
        if result:
            return result[0]['UserID']
        else:
            return None
    except Exception as e:
        print(f"Error creating user: {e}")
        return None


def authenticate_user(username: str, password: str) -> Optional[int]:
    """Authenticate user and return user_id if successful"""
    try:
        query = "SELECT UserID, PasswordHash, Salt FROM users WHERE Username = ? AND IsActive = 1"
        result = DB_CONNECTOR.execute_query(query, (username,))
        if not result:
            return None
        user_data = result[0]
        if verify_password(password, user_data["PasswordHash"], user_data["Salt"]):
            return user_data["UserID"]
        else:
            return None
    except Exception as e:
        print(f"Error authenticating user: {e}")
        return None

# ================= HELPERS =================
def fix_gem_url(url):
    if not url: return ""
    url = url.strip()
    if "showbidDocument" in url:
        return "https://bidplus.gem.gov.in/" + url.lstrip("/")
    return url

def clean_text(text):
    if not text: return ""
    text = re.sub(r'[^\x00-\x7F]+', ' ', str(text))
    return " ".join(text.split()).strip()

def get_pdf_data(url, session):
    """
    Extract data from GeM Bid PDF
    Returns a dict with fields found in the PDF.
    """
    pdf_info = {}
    try:
        print(f"Fetching PDF from: {url}")
        r = session.get(url, timeout=45)
        r.raise_for_status()
        
        with pdfplumber.open(io.BytesIO(r.content)) as pdf:
            print(f"Successfully opened PDF with {len(pdf.pages)} pages")
            
            # 1. Consignee City extraction
            try:
                pdf_info["Consignee City"] = extract_consignee_city_from_pdf(pdf)
                print(f"Extracted Consignee City: {pdf_info['Consignee City']}")
            except Exception as e:
                print(f"Warning: Could not extract consignee city: {e}")
                pdf_info["Consignee City"] = "N/A"
                
            # Debug: Show office/organisation names for fallback reference
            print(f"PDF Office Name: {pdf_info.get('Office Name', 'N/A')}")
            print(f"PDF Organisation Name: {pdf_info.get('Organisation Name', 'N/A')}")
            
            # 🔥 COMPREHENSIVE SINGLE-PASS PDF PROCESSING
            
            spec_link = None
            boq_link = None
            atc_link = None
            atc_text = ""
            capture = False
            
            STOP_HEADINGS = [
                "disclaimer",
                "अस्वीकरण",
                "अ&वीकरण",
                "evaluation",
                "bid opening",
                "terms and conditions",
                "general instructions"
            ]
            
            try:
                for page_num, page in enumerate(pdf.pages, 1):
                    print(f"Processing page {page_num} for hyperlinks and text")
                    
                    # 🔥 SAFE HYPERLINK EXTRACTION
                    links = []
                    
                    # 1️⃣ Try native hyperlinks
                    if hasattr(page, "hyperlinks") and page.hyperlinks:
                        links.extend([h.get("uri") for h in page.hyperlinks if h.get("uri")])
                    
                    # 2️⃣ FALLBACK: extract URLs from text
                    try:
                        text_content = page.extract_text() or ""
                        urls = re.findall(r'https?://[^\s\)\]]+', text_content)
                        links.extend(urls)
                        
                        # Process ATC text in the same pass
                        lower = text_content.lower()
                        
                        # Start capturing when ATC heading is found
                        if "buyer added bid specific atc" in lower:
                            capture = True
                            continue
                        
                        if capture:
                            # stop if next section starts
                            if any(h in lower for h in STOP_HEADINGS):
                                capture = False
                            else:
                                atc_text += text_content + "\n"
                        
                        # Extract comprehensive bid data from text content
                        
                        # Extract Bid End Date/Time
                        if "Bid End Date/Time" not in pdf_info:
                            bid_end_patterns = [
                                r"Bid\s*End\s*Date\s*(?:&|and)?\s*Time\s*[:\\-]?\s*([0-9:\-\sAMP]+)",
                                r"Bid\s*End\s*Date/Time\s*[:\\-]?\s*([0-9:\-\sAMP]+)",
                                r"Bid\s*End\s*Date\s*[:\\-]?\s*([0-9:\-\sAMP]+)",
                                r"End\s*Date\s*(?:&|and)?\s*Time\s*[:\\-]?\s*([0-9:\-\sAMP]+)",
                            ]
                            for pattern in bid_end_patterns:
                                match = re.search(pattern, text_content, re.I)
                                if match:
                                    pdf_info["Bid End Date/Time"] = clean_text(match.group(1))
                                    print(f"Found Bid End Date/Time: {pdf_info['Bid End Date/Time']}")
                                    break
                        
                        # Extract End Date
                        if "End Date" not in pdf_info:
                            end_date_patterns = [
                                r"End\s*Date\s*[:\\-]?\s*([0-9:\-\sAMP]+)",
                                r"Bid\s*End\s*Date\s*[:\\-]?\s*([0-9:\-\sAMP]+)",
                            ]
                            for pattern in end_date_patterns:
                                match = re.search(pattern, text_content, re.I)
                                if match:
                                    pdf_info["End Date"] = clean_text(match.group(1))
                                    print(f"Found End Date: {pdf_info['End Date']}")
                                    break
                        
                        # Extract Bid Opening Date/Time
                        if "Bid Opening Date/Time" not in pdf_info:
                            bid_opening_patterns = [
                                r"Bid\s*Opening\s*Date\s*(?:&|and)?\s*Time\s*[:\\-]?\s*([0-9:\-\sAMP]+)",
                                r"Bid\s*Opening\s*Date/Time\s*[:\\-]?\s*([0-9:\-\sAMP]+)",
                                r"Bid\s*Opening\s*Date\s*[:\\-]?\s*([0-9:\-\sAMP]+)",
                                r"Opening\s*Date\s*(?:&|and)?\s*Time\s*[:\\-]?\s*([0-9:\-\sAMP]+)",
                            ]
                            for pattern in bid_opening_patterns:
                                match = re.search(pattern, text_content, re.I)
                                if match:
                                    pdf_info["Bid Opening Date/Time"] = clean_text(match.group(1))
                                    print(f"Found Bid Opening Date/Time: {pdf_info['Bid Opening Date/Time']}")
                                    break
                        
                        # Extract Primary Product Category
                        if "GeM Primary Product Category" not in pdf_info:
                            primary_category_match = re.search(r"Primary\s*Product\s*Category.*?([\w\s]+?)(?:\n|$)", text_content, re.IGNORECASE)
                            if primary_category_match:
                                pdf_info["GeM Primary Product Category"] = clean_text(primary_category_match.group(1))
                                print(f"Found Primary Product Category: {pdf_info['GeM Primary Product Category']}")
                        
                        # Extract Relevant Categories
                        if "GeM Relevant Categories" not in pdf_info:
                            relevant_categories_match = re.search(r"Relevant\s*Categories\s*selected\s*for\s*notification.*?([\w\s,;]+?)(?:\n[A-Z]|$)", text_content, re.IGNORECASE)
                            if relevant_categories_match:
                                relevant_text = clean_text(relevant_categories_match.group(1))
                                categories = [cat.strip() for cat in re.split(r'[,;]', relevant_text) if cat.strip()]
                                pdf_info["GeM Relevant Categories"] = "; ".join(categories)
                                print(f"Found Relevant Categories: {pdf_info['GeM Relevant Categories']}")
                        
                        # Extract Search Keyword
                        if "GeM Search Keyword" not in pdf_info:
                            search_keyword_match = re.search(r"(?:GeMARPTS\s*searched\s*strings|Searched\s*Strings\s*used\s*in\s*GeMARPTS).*?([\w\s]+?)(?:\n|$)", text_content, re.IGNORECASE)
                            if search_keyword_match:
                                pdf_info["GeM Search Keyword"] = clean_text(search_keyword_match.group(1))
                                print(f"Found Search Keyword: {pdf_info['GeM Search Keyword']}")
                        
                        # Extract EMD/EPBG Financial Details from text before other fields
                        # Extract EMD Amount from text
                        if "EMD Amount" not in pdf_info:
                            emd_amount_patterns = [
                                r"EMD\s*Amount[\w\W]*?[\:\-]?\s*([\d,]+\.?\d*)",
                                r"EMD\s*[:\-]?\s*([\d,]+\.?\d*)",
                                r"([\d,]+\.?\d*)\s*\(?\s*EMD\s*Amount",
                            ]
                            for pattern in emd_amount_patterns:
                                match = re.search(pattern, text_content, re.IGNORECASE)
                                if match:
                                    pdf_info["EMD Amount"] = clean_text(match.group(1))
                                    print(f"Found EMD Amount from text: {pdf_info['EMD Amount']}")
                                    break
                        
                        # Extract EPBG Percentage from text
                        if "ePBG Percentage" not in pdf_info:
                            epbg_percentage_patterns = [
                                r"ePBG\s*Percentage[\w\W]*?[\:\-]?\s*(\d+\.?\d*%)",
                                r"ePBG\s*[:\-]?\s*(\d+\.?\d*%)",
                                r"(\d+\.?\d*%)\s*\(?\s*ePBG\s*Percentage",
                            ]
                            for pattern in epbg_percentage_patterns:
                                match = re.search(pattern, text_content, re.IGNORECASE)
                                if match:
                                    pdf_info["ePBG Percentage"] = clean_text(match.group(1))
                                    print(f"Found ePBG Percentage from text: {pdf_info['ePBG Percentage']}")
                                    break
                        
                        # Extract EMD Advisory Bank from text
                        if "EMD Advisory bank" not in pdf_info:
                            emd_bank_patterns = [
                                r"EMD\s*Advisory\s*Bank[\w\W]*?[\:\-]?\s*([A-Za-z\s&]+Bank)",
                                r"EMD\s*[:\-]?\s*([A-Za-z\s&]+Bank)",
                            ]
                            for pattern in emd_bank_patterns:
                                match = re.search(pattern, text_content, re.IGNORECASE)
                                if match:
                                    pdf_info["EMD Advisory bank"] = clean_text(match.group(1))
                                    print(f"Found EMD Advisory Bank from text: {pdf_info['EMD Advisory bank']}")
                                    break
                        
                        # Extract EPBG Advisory Bank from text
                        if "ePBG Advisory bank" not in pdf_info:
                            epbg_bank_patterns = [
                                r"ePBG\s*Advisory\s*Bank[\w\W]*?[\:\-]?\s*([A-Za-z\s&]+Bank)",
                                r"ePBG\s*[:\-]?\s*([A-Za-z\s&]+Bank)",
                            ]
                            for pattern in epbg_bank_patterns:
                                match = re.search(pattern, text_content, re.IGNORECASE)
                                if match:
                                    pdf_info["ePBG Advisory bank"] = clean_text(match.group(1))
                                    print(f"Found ePBG Advisory Bank from text: {pdf_info['ePBG Advisory bank']}")
                                    break
                        
                        # Extract BOQ Title
                        if "BOQ Title" not in pdf_info:
                            boq_title_match = re.search(r"BOQ\s*Title.*?([\w\s]+?)(?:\n|$)", text_content, re.IGNORECASE)
                            if boq_title_match:
                                pdf_info["BOQ Title"] = clean_text(boq_title_match.group(1))
                                print(f"Found BOQ Title: {pdf_info['BOQ Title']}")
                        
                        # Extract EMD Amount from text
                        if "EMD Amount" not in pdf_info:
                            emd_amount_patterns = [
                                r"EMD\s*Amount[\w\W]*?([\d,]+\.?\d*)",
                                r"(\d+[\d,]*\.?\d*)\s*\(?\s*EMD\s*Amount",
                                r"EMD\s*[:\-]?\s*([\d,]+\.?\d*)",
                            ]
                            for pattern in emd_amount_patterns:
                                match = re.search(pattern, text_content, re.IGNORECASE)
                                if match:
                                    pdf_info["EMD Amount"] = clean_text(match.group(1))
                                    print(f"Found EMD Amount from text: {pdf_info['EMD Amount']}")
                                    break
                        
                        # Extract EPBG Percentage from text
                        if "ePBG Percentage" not in pdf_info:
                            epbg_percentage_patterns = [
                                r"ePBG\s*Percentage[\w\W]*?(\d+\.?\d*%)",
                                r"(\d+\.?\d*%)\s*\(?\s*ePBG\s*Percentage",
                                r"ePBG\s*[:\-]?\s*(\d+\.?\d*%)",
                            ]
                            for pattern in epbg_percentage_patterns:
                                match = re.search(pattern, text_content, re.IGNORECASE)
                                if match:
                                    pdf_info["ePBG Percentage"] = clean_text(match.group(1))
                                    print(f"Found ePBG Percentage from text: {pdf_info['ePBG Percentage']}")
                                    break
                        
                        # Extract Duration of EPBG from text
                        if "Duration of EPBG" not in pdf_info:
                            duration_patterns = [
                                r"Duration\s*of\s*EPBG[\w\W]*?[\:\-]?\s*([\w\s]+?)(?:\n|$)",
                                r"EPBG\s*Duration[\w\W]*?[\:\-]?\s*([\w\s]+?)(?:\n|$)",
                                r"Duration[\w\W]*?EPBG[\w\W]*?[\:\-]?\s*([\w\s]+?)(?:\n|$)",
                            ]
                            for pattern in duration_patterns:
                                match = re.search(pattern, text_content, re.IGNORECASE)
                                if match:
                                    pdf_info["Duration of EPBG"] = clean_text(match.group(1))
                                    print(f"Found Duration of EPBG from text: {pdf_info['Duration of EPBG']}")
                                    break
                        

                        
                        # Extract various other fields
                        if "Searched Strings used in GeMARPTS" not in pdf_info:
                            searched_strings_match = re.search(r"Searched\s*Strings\s*used\s*in\s*GeMARPTS[^\w]*([^\n\r]+)", text_content, re.IGNORECASE)
                            if searched_strings_match:
                                pdf_info["Searched Strings used in GeMARPTS"] = clean_text(searched_strings_match.group(1))
                                print(f"Found Searched Strings: {pdf_info['Searched Strings used in GeMARPTS']}")
                        
                        if "Searched Result generated in GeMARPTS" not in pdf_info:
                            searched_result_match = re.search(r"Searched\s*Result\s*generated\s*in\s*GeMARPTS[^\w]*([^\n\r]+)", text_content, re.IGNORECASE)
                            if searched_result_match:
                                pdf_info["Searched Result generated in GeMARPTS"] = clean_text(searched_result_match.group(1))
                                print(f"Found Searched Result: {pdf_info['Searched Result generated in GeMARPTS']}")
                        
                        if "Relevant Categories selected for notification" not in pdf_info:
                            relevant_categories_match2 = re.search(r"Relevant\s*Categories\s*selected\s*for\s*notification[^\w]*([^\n\r]+(?:\n[^\n\r]+)*?)(?=\n\s*[A-Z]|$)", text_content, re.IGNORECASE)
                            if relevant_categories_match2:
                                relevant_text2 = clean_text(relevant_categories_match2.group(1))
                                categories2 = [cat.strip() for cat in re.split(r'[,;]', relevant_text2) if cat.strip()]
                                pdf_info["Relevant Categories selected for notification"] = "; ".join(categories2)
                                print(f"Found Notification Categories: {pdf_info['Relevant Categories selected for notification']}")
                        
                        # Extract Bid Start Date from first page
                        if page.page_number == 1 and "Bid Start Date" not in pdf_info:
                            date_match = re.search(r"Dated:\s*(\d{2}-\d{2}-\d{4})", text_content, re.I)
                            if date_match:
                                pdf_info["Bid Start Date"] = date_match.group(1)
                                print(f"Found Bid Start Date: {pdf_info['Bid Start Date']}")
                        
                        # Extract EMD and EPBG details from tables
                        try:
                            tables = page.extract_tables()
                            if tables:
                                for table in tables:
                                    if not table or len(table) < 2: continue
                                    for row in table:
                                        if not row or len(row) < 2: continue
                                        k, v = clean_text(row[0]), clean_text(row[1])
                                        # Set context for EMD/EPBG fields
                                        if "EMD Detail" in k or "EMD" in k:
                                            current_context = "EMD"
                                        elif "ePBG Detail" in k or "EPBG" in k:
                                            current_context = "EPBG"
                                        
                                        # Extract advisory bank based on context
                                        if "Advisory Bank" in k or "advisory bank" in k.lower():
                                            if current_context == "EMD": 
                                                pdf_info["EMD Advisory bank"] = v
                                                print(f"Found EMD Advisory Bank: {v}")
                                            elif current_context == "EPBG": 
                                                pdf_info["ePBG Advisory bank"] = v
                                                print(f"Found ePBG Advisory Bank: {v}")
                                        
                                        # Extract EMD Amount
                                        if ("emd" in k.lower() and "amount" in k.lower()) or "emd amount" in k.lower():
                                            pdf_info["EMD Amount"] = v
                                            print(f"Found EMD Amount: {v}")
                                        
                                        # Extract EPBG Percentage
                                        if ("epbg" in k.lower() and "percentage" in k.lower()) or "epbg percentage" in k.lower():
                                            pdf_info["ePBG Percentage"] = v
                                            print(f"Found EPBG Percentage: {v}")
                                        
                                        # Extract other common bid fields
                                        field_mapping = {
                                            "EMD Amount": "EMD Amount",
                                            "ePBG Percentage": "ePBG Percentage",
                                            "Bid Offer Validity": "Bid Offer Validity (From End Date)",
                                            "Minimum Average Annual Turnover": "Minimum Average Annual Turnover of the bidder (For 3 Years)",
                                            "OEM Average Turnover": "OEM Average Turnover (Last 3 Years)",
                                            "Years of Past Experience": "Years of Past Experience Required for same/similar service",
                                            "MSE Relaxation": "MSE Relaxation for Years of Experience and Turnover",
                                            "Startup Relaxation": "Startup Relaxation for Years Of Experience",
                                            "Document required": "Document required from seller",
                                            "Show documents": "Do you want to show documents uploaded by bidders to all bidders participated in bid?",
                                            "Bid to RA": "Bid to RA enabled",
                                            "RA Qualification": "RA Qualification Rule",
                                            "Type of Bid": "Type of Bid",
                                            "Technical Clarifications": "Time allowed for Technical Clarifications during technical evaluation",
                                            "Inspection": "Inspection Required",
                                            "Estimated Bid": "Estimated Bid Value",
                                            "Payment Timelines": "Payment Timelines",
                                            "Duration of EPBG": "Duration of EPBG",
                                            "Ministry/State Name": "Ministry/State Name",
                                            "Department Name": "Department Name",
                                            "Organisation Name": "Organisation Name",
                                            "Office Name": "Office Name",
                                            "Consignee City": "Consignee City",
                                            "Total Quantity": "Total Quantity",
                                            "Item Category": "Item Category",
                                            "Eligible Seller Types": "Eligible Seller Types",
                                            "Seller Restriction Reason": "Seller Restriction Reason",
                                            "Seller Type Confidence": "Seller Type Confidence"
                                        }
                                        
                                        for pdf_key, db_key in field_mapping.items():
                                            if pdf_key in k and db_key not in pdf_info:
                                                pdf_info[db_key] = v
                                                print(f"Found {db_key}: {v}")
                                                break
                                        
                                        # Also check REQUIRED_COLUMNS for any missing fields
                                        for target in REQUIRED_COLUMNS:
                                            # Skip fields that are calculated or come from HTML
                                            if target in ["Bid No", "Bid Status", "Extension Count", "Verification Status", "Last Seen Date"]:
                                                continue
                                            # Only update if not already set (first value wins)
                                            if target not in pdf_info:
                                                # Normalize both strings for comparison
                                                normalized_target = target.lower().replace(" ", "").replace("/", "").replace("(", "").replace(")", "").replace("-", "")
                                                normalized_k = k.lower().replace(" ", "").replace("/", "").replace("(", "").replace(")", "").replace("-", "")
                                                
                                                # Use normalized containment matching
                                                if normalized_target in normalized_k:
                                                    pdf_info[target] = v
                                                    print(f"Found {target} from REQUIRED_COLUMNS: {v}")
                        except Exception as e:
                            print(f"Warning: Could not extract tables from page {page.page_number}: {str(e)}")
                            
                    except Exception as e:
                        print(f"Warning: Could not extract text from page {page_num}: {e}")
                        text_content = ""
                        continue
                    
                    # Process all links
                    for uri in links:
                        u = uri.lower().strip()
                        if not u.startswith('http'):
                            continue
                                
                        # 🔥 FINAL RULE - SPECIFICATION (support both URL patterns)
                        if (
                            not spec_link
                            and (
                                # Pattern 1: mkp.gem.gov.in/uploaded_documents
                                ("mkp.gem.gov.in/uploaded_documents" in u and (
                                    "boqdocument" in u
                                    or "specification" in u
                                    or "technical" in u
                                ) and u.endswith(".pdf"))
                                or
                                # Pattern 2: mkp.gem.gov.in/catalog_data/catalog_support_document/buyer_documents
                                ("mkp.gem.gov.in/catalog_data/catalog_support_document/buyer_documents" in u and u.endswith(".pdf"))
                            )
                        ):
                            spec_link = uri
                            print(f"Found specification link: {uri}")
                                
                        # 🔥 FINAL RULE - BOQ
                        elif (
                            not boq_link
                            and "mkp.gem.gov.in/uploaded_documents" in u
                            and "boqlineitemsdocument" in u
                            and u.endswith(".csv")
                        ):
                            boq_link = uri
                            print(f"Found BOQ link: {uri}")
                                
                        # 🔥 FINAL RULE - ATC FILE
                        elif (
                            not atc_link
                            and "fulfilment.gem.gov.in" in u
                        ):
                            atc_link = uri
                            print(f"Found ATC link: {uri}")
                        
                # FINAL assignment - no defaults
                if spec_link:
                    pdf_info["Specification Document"] = spec_link
                if boq_link:
                    pdf_info["BOQ Detail Document"] = boq_link
                
                if atc_link:
                    pdf_info["Buyer Added Bid Specific ATC"] = atc_link
                elif atc_text.strip():
                    pdf_info["Buyer Added Bid Specific ATC"] = clean_text(atc_text)
            except Exception as e:
                print(f"Warning: Could not extract hyperlinks: {e}")
                # No default values set - fields remain empty
                
            # No default values assigned - only insert actual PDF extracted data
            # Fields will remain empty/NULL if not found in PDF
                    
            return pdf_info
    except Exception as e:
        print(f"Error extracting PDF data: {e}")
        # Return empty dict when PDF parsing fails - no default values
        return {}

def extract_consignee_city_from_pdf(pdf):
    """Extract consignee city from PDF and validate against database state_city_map"""
    cities = []
    # Hum sirf un tables ko target karenge jo Consignee se shuru hoti hain
    target_headers = ["consignee", "reporting officer", "परेष्ती"]

    # Get valid cities from database state_city_map
    all_valid_cities = set()
    for city_list in state_city_map.values():
        all_valid_cities.update([normalize_token(city) for city in city_list if city])
    
    print(f"Found {len(all_valid_cities)} valid cities from database for validation")

    for page in pdf.pages:
        tables = page.extract_tables() or []
        for table in tables:
            if not table or len(table) < 2: continue

            # Header row aur Address column dhundna
            addr_idx = -1
            for row in table[:3]: # Pehli 3 rows mein header check
                row_text = " ".join([str(c or "") for c in row]).lower()
                if any(h in row_text for h in target_headers):
                    for i, cell in enumerate(row):
                        if cell and ("address" in cell.lower() or "पता" in str(cell)):
                            addr_idx = i
                            break
                if addr_idx != -1: break
            
            if addr_idx == -1: continue

            # Data extract karna
            for row in table:
                val = str(row[addr_idx] or "").strip()
                # Skip header and empty
                if not val or "address" in val.lower() or "पता" in val: continue

                # 1. Clean stars and newlines
                clean = val.replace("*", "").replace("\n", " ").strip()
                
                # 2. Remove Pincode (6 digits)
                clean = re.sub(r'\b\d{6}\b', '', clean)
                
                # 3. Clean special characters but keep letters
                clean = re.sub(r'[^a-zA-Z\s]', ' ', clean)
                
                # 4. Extract city - look for valid city in all parts (reverse order)
                parts = clean.split()
                if not parts: continue
                
                # Check each part in reverse order to find the first valid city
                city_found = None
                for token in reversed(parts):
                    norm = normalize_token(token)
                    if norm in all_valid_cities:
                        city_found = norm
                        break  # Take first valid city found
                
                if not city_found:
                    continue
                
                if len(city_found) > 2:
                    # city_found is already normalized and validated against all_valid_cities
                    cities.append(city_found)
                    print(f"Found valid city from address: {city_found}")

    final = list(dict.fromkeys(cities))
    result = "; ".join(final) if final else "N/A"
    print(f"Final extracted cities: {result}")
    return result


def apply_consignee_city_fallback(data):
    """
    Fallback logic to derive Consignee City from Office / Organisation Name
    Works for both dict and pandas DataFrame
    """

    # ---------- Helpers ----------
    def get_valid_cities():
        cities = set()
        for lst in state_city_map.values():
            cities.update(normalize_token(c) for c in lst if c)
        return cities

    PLACEHOLDERS = {
        'N/A', 'NA', 'NAN', 'NULL', 'EMPTY',
        'NOT AVAILABLE', 'NOT_AVAILABLE',
        'NOT FOUND', 'NOT_FOUND_IN_PDF',
        'NOT SPECIFIED', 'NOT PROVIDED', 'NOT MENTIONED'
    }

    def is_missing(city):
        return not city or city in PLACEHOLDERS

    def find_city(text, valid_cities):
        if not text:
            return None

        # Normalize the input text
        text_norm = normalize_token(text)
        
        # 1️⃣ Direct exact match (case insensitive)
        if text_norm in valid_cities:
            return text_norm

        # 2️⃣ Word-by-word exact match (reverse order for better priority)
        tokens = text_norm.split()
        for t in reversed(tokens):
            if t in valid_cities:
                return t

        # 3️⃣ Enhanced substring matching
        # Check if any valid city is contained within the text
        for city in valid_cities:
            if city in text_norm:
                return city
            
        # 4️⃣ Partial matching - check if text contains city name fragments
        # This helps with cases like "Durg" in "Chief Medical & Health Officer Durg"
        text_upper = text.upper().strip()
        for city in valid_cities:
            city_upper = city.upper()
            # Check for exact substring match in original case
            if city_upper in text_upper:
                return city
            
        return None

    valid_cities = get_valid_cities()

    # ---------- DICT MODE ----------
    if isinstance(data, dict):
        c_key = 'Consignee City' if 'Consignee City' in data else 'consignee_city'
        o_key = 'Office Name' if 'Office Name' in data else 'office_name'
        g_key = 'Organisation Name' if 'Organisation Name' in data else 'organisation_name'

        city = normalize_token(str(data.get(c_key, '')))
        if not is_missing(city) and city in valid_cities:
            return data

        found = (
            find_city(data.get(o_key, ''), valid_cities)
            or find_city(data.get(g_key, ''), valid_cities)
        )

        if found:
            data[c_key] = found

        return data

    # ---------- DATAFRAME MODE ----------
    if data.empty or 'Consignee City' not in data.columns:
        return data

    for idx, row in data.iterrows():
        city = normalize_token(str(row.get('Consignee City', '')))
        if not is_missing(city) and city in valid_cities:
            continue

        found = (
            find_city(row.get('Office Name', ''), valid_cities)
            or find_city(row.get('Organisation Name', ''), valid_cities)
        )

        if found:
            data.at[idx, 'Consignee City'] = found

    return data

def get_all_keywords_from_database(user_id: int):
    """Get all keywords for a user from database"""
    # Check both global_keywords and user-specific keywords
    queries_and_params = [
        ("SELECT keyword_text as Keyword FROM global_keywords", []),
        ("SELECT gk.keyword_text as Keyword FROM user_keywords uk JOIN global_keywords gk ON uk.keyword_id = gk.id WHERE uk.user_id = ?", [user_id])
    ]
    
    all_keywords = set()
    
    for query, params in queries_and_params:
        try:
            results = DB_CONNECTOR.execute_query(query, params)
            for row in results:
                keyword = row["Keyword"].lower().strip()
                if keyword:
                    all_keywords.add(keyword)
        except Exception as e:
            print(f"Error fetching keywords from query: {e}")
            continue
    
    return list(all_keywords)


def save_keywords_to_database(keywords_list: List[str], user_id: int):
    """Save keywords to database for user"""
    if not keywords_list:
        return
    
    # Get existing keywords to avoid duplicates
    existing_keywords = get_all_keywords_from_database(user_id)
    existing_set = set(existing_keywords)
    
    saved_count = 0
    
    for keyword in keywords_list:
        keyword_clean = keyword.lower().strip()
        if keyword_clean and keyword_clean not in existing_set:
            try:
                # First, check if keyword exists in global_keywords
                check_global_query = "SELECT id FROM global_keywords WHERE keyword_text = ?"
                global_result = DB_CONNECTOR.execute_query(check_global_query, (keyword_clean,))
                
                if global_result:
                    keyword_id = global_result[0]['id']
                else:
                    # Insert into global_keywords
                    insert_global_query = "INSERT INTO global_keywords (keyword_text, created_at) VALUES (?, GETDATE())"
                    DB_CONNECTOR.execute_non_query(insert_global_query, (keyword_clean,))
                    
                    # Get the newly created keyword ID
                    global_result = DB_CONNECTOR.execute_query(check_global_query, (keyword_clean,))
                    if global_result:
                        keyword_id = global_result[0]['id']
                    else:
                        continue
                
                # Insert into user_keywords
                insert_user_query = "INSERT INTO user_keywords (user_id, keyword_id, created_at) VALUES (?, ?, GETDATE())"
                DB_CONNECTOR.execute_non_query(insert_user_query, (user_id, keyword_id))
                
                saved_count += 1
                existing_set.add(keyword_clean)  # Prevent duplicates in same batch
                
            except Exception as e:
                print(f"Error saving keyword '{keyword_clean}': {e}")
                continue
    
    print(f"Saved {saved_count} new keywords to database for user {user_id}")



def run_scan(keywords: List[str], user_id: int, use_previous_keywords: bool = False):
    """Background scanning task"""
    global scan_state
    
    try:
        from playwright.sync_api import sync_playwright
        
        # Process keywords based on use_previous_keywords flag
        processed_keywords = []
        
        # Get existing keywords from database if use_previous_keywords is True
        if use_previous_keywords:
            existing_keywords = get_all_keywords_from_database(user_id)
            processed_keywords.extend(existing_keywords)
        
        # Process new keywords: split by comma, trim spaces, convert to lowercase
        for kw in keywords:
            # Split comma-separated keywords
            split_keywords = [k.strip().lower() for k in str(kw).split(',') if k.strip()]
            for split_kw in split_keywords:
                # Only add if not already in the list (avoid duplicates)
                if split_kw not in processed_keywords:
                    processed_keywords.append(split_kw)
        
        # Update scan state with final keyword list
        with scan_lock:
            scan_state["status"] = "running"
            scan_state["progress"] = "Initializing browser..."
            scan_state["keywords"] = processed_keywords
            scan_state["started_at"] = datetime.now().isoformat()
        
        # Save updated keywords to database
        save_keywords_to_database(processed_keywords, user_id)
        
        # Load ALL keywords from database for comprehensive matching
        all_keywords = get_all_keywords_from_database(user_id)
        
        # Use processed keywords for scanning (for loop)
        keywords = processed_keywords
        
        TODAY = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        OPEN_THRESHOLD = 20  # Minimum score to be considered relevant (at least 1 keyword match)
        all_bids_list = []
        relevant_bids_list = []  # For storing only keyword-matched bids
        
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36")
            page = context.new_page()
            
            for kw_idx, kw in enumerate(keywords):
                with scan_lock:
                    scan_state["progress"] = f"Searching keyword: {kw} ({kw_idx + 1}/{len(keywords)})"
                
                try:
                    page.goto("https://bidplus.gem.gov.in/all-bids", timeout=60000)
                    page.fill("input[type='search']", kw)
                    page.keyboard.press("Enter")
                    import time
                    time.sleep(6)
                except Exception:
                    continue
                
                p_num = 1
                print(f"DEBUG: Starting scan for keyword '{kw}'")
                while True:
                    with scan_lock:
                        scan_state["progress"] = f"Keyword '{kw}' - Page {p_num}"
                    
                    try:
                        page.wait_for_selector("div.card", timeout=30000)
                    except Exception as e:
                        print(f"Warning: Could not find cards on page {p_num}: {e}")
                        no_result = page.query_selector("text='No Bid Found'")
                        if no_result:
                            break
                        continue
                    
                    cards = page.query_selector_all("div.card")
                    if not cards:
                        break
                    
                    for card in cards:
                        text = card.inner_text()
                        print(f"DEBUG: Card text snippet: {text[:300]}...")
                        
                        # ❌ RULE: Skip bids which already have RA NO
                        header_text = text.upper()
                        if "RA NO" in header_text:
                            continue
                        
                        date_match = re.search(r"End Date:\s*(\d{2}[-/]\d{2}[-/]\d{4})", text)
                        if date_match:
                            date_str = date_match.group(1).replace("/", "-")
                            try:
                                end_dt = datetime.strptime(date_str, "%d-%m-%Y")
                                if end_dt < TODAY:
                                    print(f"DEBUG: Skipping expired bid {bid_match.group(1) if bid_match else 'Unknown'} with end date {date_str}")
                                    continue
                            except Exception as e:
                                print(f"Warning: Could not parse date '{date_str}': {e}")
                                date_str = "N/A"
                        else:
                            print(f"DEBUG: No end date found for bid {bid_match.group(1) if bid_match else 'Unknown'}")
                            date_str = "N/A"
                        
                        # Simple Bid No extraction - always starts with GEM/
                        bid_match = re.search(r"(GEM/[^\s]+)", text)
                        if not bid_match:
                            print(f"WARNING: Could not extract Bid No from text: {text[:200]}...")
                            continue
                        
                        # Extract additional fields from HTML
                        item = ""
                        quantity = ""
                        ministry = ""
                        department = ""
                        organisation = ""
                        office = ""
                        start_dt = ""
                        end_dt_full = ""
                        
                        # Extract item
                        item_el = card.query_selector(".col-md-4 .row:has(strong:has-text('Items:'))")
                        if item_el:
                            try:
                                # Extract text after 'Items:'
                                full_text = item_el.inner_text()
                                # Split by 'Items:' and get the value part
                                parts = full_text.split('Items:')
                                if len(parts) > 1:
                                    item = parts[1].replace('&nbsp;', ' ').strip()
                            except:
                                # Fallback to original method
                                full_text = item_el.inner_text()
                                item = full_text.replace('Items:', '').replace('&nbsp;', ' ').strip()
                        
                        # Extract quantity
                        qty_el = card.query_selector(".col-md-4 .row:has(strong:has-text('Quantity:'))")
                        if qty_el:
                            try:
                                # Extract text after 'Quantity:'
                                full_text = qty_el.inner_text()
                                # Split by 'Quantity:' and get the value part
                                parts = full_text.split('Quantity:')
                                if len(parts) > 1:
                                    quantity = parts[1].replace('&nbsp;', ' ').strip()
                            except:
                                # Fallback to original method
                                full_text = qty_el.inner_text()
                                quantity = full_text.replace('Quantity:', '').replace('&nbsp;', ' ').strip()
                        
                        # Extract ministry, department, organisation, and office
                        try:
                            # Find the .col-md-5 div which contains the department information
                            dept_div = card.query_selector('.col-md-5')
                            if dept_div:
                                dept_text = dept_div.inner_text()
                                # Look for the 'Department Name And Address:' label and the following lines
                                lines = dept_text.split('\n')
                                dept_start_found = False
                                dept_lines = []
                                for line in lines:
                                    if 'Department Name And Address:' in line:
                                        dept_start_found = True
                                    elif dept_start_found and line.strip() != '':
                                        dept_lines.append(line.strip())
                                        if len(dept_lines) >= 4:
                                            break
                                
                                # Extract fields based on position
                                if len(dept_lines) >= 1:
                                    ministry = dept_lines[0].replace('Department Name And Address:', '').strip()
                                if len(dept_lines) >= 2:
                                    department = dept_lines[1].strip()
                                if len(dept_lines) >= 3:
                                    organisation = dept_lines[2].strip()
                                if len(dept_lines) >= 4:
                                    office = dept_lines[3].strip()
                                
                                # If we don't have enough lines, try alternative parsing
                                if not organisation or not office:
                                    # Look for organisation and office names in the text
                                    org_match = re.search(r'(?:Organisation|Organization)[:\s]*([^\n]+)', dept_text, re.IGNORECASE)
                                    if org_match:
                                        organisation = org_match.group(1).strip()
                                    
                                    office_match = re.search(r'(?:Office|Unit)[:\s]*([^\n]+)', dept_text, re.IGNORECASE)
                                    if office_match:
                                        office = office_match.group(1).strip()
                        except Exception as e:
                            print(f"Warning: Could not extract department info: {e}")
                            # Fallback to original approach
                            dept_label = card.query_selector("text=Department Name And Address:")
                            if dept_label:
                                # Find the parent container that has the full address information
                                try:
                                    # Get the next sibling element that contains the address
                                    parent_div = dept_label.query_selector("xpath=../following-sibling::div")
                                    if not parent_div:
                                        # Try to find the parent element containing the department info
                                        try:
                                            # Find the closest .col-md-5 element
                                            parent_elem = page.evaluate_handle("el => document.querySelector('.col-md-5')")
                                            if parent_elem:
                                                container_text = page.locator('.col-md-5').inner_text(timeout=5000) if page.locator('.col-md-5').count() > 0 else ''
                                                # Split by newlines and filter out the label
                                                lines = [line.strip() for line in container_text.split('\n') if 'Department Name And Address:' not in line and line.strip()]
                                                if len(lines) >= 4:
                                                    ministry = lines[0].strip()
                                                    department = lines[1].strip()
                                                    organisation = lines[2].strip()
                                                    office = lines[3].strip()
                                                elif len(lines) >= 2:
                                                    ministry = lines[0].strip()
                                                    department = lines[1].strip()
                                        except:
                                            # Fallback: try to extract from the full card text
                                            try:
                                                dept_start = text.find("Department Name And Address:")
                                                if dept_start != -1:
                                                    dept_part = text[dept_start:]
                                                    lines = [line.strip() for line in dept_part.split('\n') if 'Department Name And Address:' not in line and line.strip()]
                                                    if len(lines) >= 4:
                                                        ministry = lines[0].strip()
                                                        department = lines[1].strip()
                                                        organisation = lines[2].strip()
                                                        office = lines[3].strip()
                                                    elif len(lines) >= 2:
                                                        ministry = lines[0].strip()
                                                        department = lines[1].strip()
                                            except:
                                                pass
                                    else:
                                        lines = parent_div.inner_text().split('\n')
                                        # Filter out empty lines
                                        lines = [line.strip() for line in lines if line.strip()]
                                        if len(lines) >= 4:
                                            ministry = lines[0].strip()
                                            department = lines[1].strip()
                                            organisation = lines[2].strip()
                                            office = lines[3].strip()
                                        elif len(lines) >= 2:
                                            ministry = lines[0].strip()
                                            department = lines[1].strip()
                                except:
                                    pass
                        
                        # Extract start date/time
                        start_el = card.query_selector("span.start_date")
                        if start_el:
                            start_dt = start_el.inner_text().strip()
                        else:
                            # Try to find start date in the text
                            try:
                                start_date_match = re.search(r'Start Date:[\s\S]*?([\d]{2}-[\d]{2}-[\d]{4}[\s\d:AMP]+)', text)
                                if start_date_match:
                                    start_dt = start_date_match.group(1).strip()
                            except:
                                pass
                        
                        # Extract end date/time with time component (enhanced)
                        end_el = card.query_selector("span.end_date")
                        if end_el:
                            end_dt_full = end_el.inner_text().strip()
                            print(f"DEBUG: Found end date element: {end_dt_full}")
                        else:
                            # Try to find end date in the text with enhanced patterns
                            try:
                                # Look for date with time pattern (multiple variations)
                                end_date_patterns = [
                                    r'End Date:[\s\S]*?([\d]{2}-[\d]{2}-[\d]{4}[\s\d:AMP]+)',
                                    r'End Date:\s*([\d]{2}-[\d]{2}-[\d]{4}[\s\d:AMP]+)',
                                    r'(\d{2}-\d{2}-\d{4}\s+\d{1,2}:\d{2}\s*(?:AM|PM))',
                                    r'(\d{2}-\d{2}-\d{4}\s+\d{1,2}:\d{2}:\d{2})',
                                    r'Bid\s*End\s*Date\s*&\s*Time\s*:\s*([\d]{2}-[\d]{2}-[\d]{4}[\s\d:AMP]+)'
                                ]
                                for pattern in end_date_patterns:
                                    end_date_match = re.search(pattern, text, re.I)
                                    if end_date_match:
                                        end_dt_full = end_date_match.group(1).strip()
                                        print(f"DEBUG: Found end date via regex: {end_dt_full}")
                                        break
                                else:
                                    # Fallback to date only pattern
                                    end_date_match = re.search(r'End Date:[\s\S]*?([\d]{2}-[\d]{2}-[\d]{4})', text)
                                    if end_date_match:
                                        end_dt_full = end_date_match.group(1).strip()
                                        print(f"DEBUG: Found date only: {end_dt_full}")
                            except Exception as e:
                                print(f"DEBUG: Error extracting end date: {e}")
                                end_dt_full = ""
                        
                        link_el = card.query_selector("p.bid_no a")
                        raw_url = link_el.get_attribute("href") if link_el else ""
                        
                        # Find ALL matching keywords in the bid text
                        matched_keywords = []
                        for keyword in all_keywords:
                            if keyword.lower() in text.lower():
                                matched_keywords.append(keyword)
                        
                        # EXCEL-STYLE LOGIC: Store ALL bids in all_bids table
                        # But only store relevant bids (keyword matches) in bids table
                        
                        # Calculate score: 20 if keyword matches, 10 if no match
                        score = 20 if matched_keywords else 10
                        
                        # ALL_BIDS: Store every bid (HTML data only)
                        print(f"DEBUG: Found bid {bid_match.group(1)} for keyword '{kw}'")
                        all_bids_list.append({
                            "Keyword": kw,
                            "Bid No": bid_match.group(1),
                            "Score": score,  # "Search Result" for non-matches
                            "Document Link": fix_gem_url(raw_url),
                            "End Date": end_dt_full if end_dt_full else date_str,  # Use full datetime if available, fallback to date
                            "Item Category": item,
                            "Total Quantity": quantity,
                            "Ministry/State Name": ministry,
                            "Department Name": department,
                            "Organisation Name": organisation,
                            "Office Name": office,
                            "Bid Start Date/Time": start_dt,
                            "Bid End Date/Time": end_dt_full
                        })
                        
                        # BIDS (RELEVANT): Only store bids with actual keyword matches
                        if matched_keywords:  # Only if keyword actually matches item
                            relevant_bids_list.append({
                                "Keyword": kw,
                                "Bid No": bid_match.group(1),
                                "Score": score,
                                "Document Link": fix_gem_url(raw_url),
                                "End Date": end_dt_full if end_dt_full else date_str,  # Use full datetime if available, fallback to date
                                "Item Category": item,
                                "Total Quantity": quantity,
                                "Ministry/State Name": ministry,
                                "Department Name": department,
                                "Organisation Name": organisation,
                                "Office Name": office,
                                "Bid Start Date/Time": start_dt,
                                "Bid End Date/Time": end_dt_full
                            })
                    
                    next_btn = page.query_selector("a.page-link.next")
                    if next_btn:
                        try:
                            next_btn.click()
                            import time
                            time.sleep(4 + (p_num % 2))  # Sleep 4-5 seconds randomly to avoid detection
                            p_num += 1
                        except:
                            break
                    else:
                        break
            
            # FINAL PROCESSING: Save and Update Bids
            with scan_lock:
                scan_state["progress"] = "Saving results to database..."

            # 1. Save ALL scanned bids to all_bids table (HTML data only)
            if all_bids_list:
                df_all = pd.DataFrame(all_bids_list)
                DB_MANAGER.save_all_bids(df_all, user_id)

            # 2. Process Relevant Bids (HTML + PDF + Extension Logic)
            if relevant_bids_list:
                session = requests.Session()
                for cookie in context.cookies():
                    session.cookies.set(cookie.get('name', ''), cookie.get('value', ''))

                for i, row in enumerate(relevant_bids_list, 1):
                    bid_no = row["Bid No"]
                    with scan_lock:
                        scan_state["progress"] = f"Processing relevant bid {i}/{len(relevant_bids_list)}: {bid_no}"

                    try:
                        # A. PDF Data (Single Pass)
                        pdf_data = get_pdf_data(row["Document Link"], session)
                        
                        # B. Map combined data to DB format
                        final_bid = map_pdf_to_db_fields(pdf_data, row)
                        final_bid['user_id'] = user_id
                        
                        # C. Seller Eligibility Mapping
                        eligible_types, restriction_reason, confidence = determine_seller_eligibility(final_bid)
                        final_bid['eligible_seller_types'] = eligible_types
                        final_bid['seller_restriction_reason'] = restriction_reason
                        final_bid['seller_type_confidence'] = confidence
                        final_bid['verification_status'] = 'Verified'
                        final_bid['last_seen_date'] = datetime.now().strftime('%d-%m-%Y')

                        # D. Determine Extension State using the centralized function
                        existing_bid = DB_MANAGER.get_bid_by_no(bid_no)
                        
                        # Extension Logic Fix - Use proper datetime comparison
                        pdf_baseline = final_bid.get("bid_end_datetime")  # PDF extracted baseline datetime
                        html_current_datetime = row.get("End Date")  # HTML current end datetime (from card) - format: DD-MM-YYYY H:MM AM/PM
                        
                        # Parse HTML datetime - it comes in format like "05-02-2026 9:00 AM"
                        if html_current_datetime and html_current_datetime != "N/A":
                            try:
                                # Parse the HTML datetime format (DD-MM-YYYY H:MM AM/PM)
                                html_datetime_str = html_current_datetime
                            except:
                                html_datetime_str = None
                        else:
                            html_datetime_str = None
                        
                        # 🔥 FIXED: Always compare HTML current datetime with PDF baseline for extension detection
                        # This ensures we detect extensions regardless of existing DB state
                        ext_result = decide_extension_state(
                            pdf_end_dt=pdf_baseline,
                            html_end_dt=html_datetime_str,
                            db_end_dt=None  # Always use PDF baseline as reference
                        )
                        
                        final_bid['bid_status'] = ext_result['bid_status']
                        final_bid['extension_count'] = ext_result['extension_count']
                        
                        # Debug output for extension logic
                        print(f"EXTENSION DEBUG - Bid {bid_no}:")
                        print(f"  PDF Baseline: {pdf_baseline}")
                        print(f"  HTML Current: {html_datetime_str}")
                        print(f"  Parsed PDF DT: {_parse_dt(pdf_baseline)}")
                        print(f"  Parsed HTML DT: {_parse_dt(html_datetime_str)}")
                        print(f"  Status: {ext_result['bid_status']}, Count: {ext_result['extension_count']}")
                        print(f"  Reason: {ext_result['reason']}")

                        # E. Save/Update BOTH tables
                        DB_MANAGER.save_full_bid(final_bid)
                        
                        DB_MANAGER.update_scan_bid_html(
                            bid_no=bid_no,
                            new_status=ext_result['bid_status'],
                            extension_count=ext_result['extension_count'],
                            new_end_date=html_current_datetime,
                            verification_status='Verified',
                            last_seen_date=final_bid['last_seen_date']
                        )
                            
                    except Exception as e:
                        print(f"Error processing relevant bid {bid_no}: {e}")

            browser.close()
            with scan_lock:
                scan_state["status"] = "completed"
                scan_state["progress"] = "Scan completed successfully"
                scan_state["message"] = f"Processed {len(all_bids_list)} bids total."
                scan_state["completed_at"] = datetime.now().isoformat()
    except Exception as e:
        error_msg = str(e)
        print(f"CRITICAL ERROR in scan function: {error_msg}")
        print(f"Full traceback: {traceback.format_exc()}")
        
        # Provide more descriptive error messages
        if "bid_no" in error_msg.lower() or "bid no" in error_msg.lower():
            error_msg = "Missing or invalid Bid No in scan data. Please check the GeM portal data."
        elif "keyerror" in error_msg.lower():
            error_msg = "Required data field missing in scan results. Please try again."
        elif "timeout" in error_msg.lower():
            error_msg = "Scan timed out. Please try again with fewer pages."
        else:
            error_msg = f"Scan failed: {error_msg}"
        
        with scan_lock:
            scan_state["status"] = "error"
            scan_state["message"] = error_msg
            scan_state["completed_at"] = datetime.now().isoformat()
            print(f"SCAN ERROR: {error_msg}")
            print(f"Full exception: {e}")

# ================= CONTRACT SCRAPING =================
def fetch_contract_page(from_date, to_date, buyer_category, page, session):
    """Fetch a single page of contracts from GeM"""
    url = "https://gem.gov.in/view_contracts/contract_details"
    
    payload = {
        "fromDate": from_date,  # DD-MM-YYYY
        "toDate": to_date,      # DD-MM-YYYY
        "department": "",
        "bno": "",
        "buyer_category": buyer_category,
        "page": page
    }
    
    headers = {
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://gem.gov.in/view_contracts",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        response = session.post(url, data=payload, headers=headers)
        response.raise_for_status()
        return response.text
    except Exception as e:
        print(f"Error fetching contract page {page}: {str(e)}")
        return None

def parse_contracts(html):
    """Parse contracts from HTML response"""
    from bs4 import BeautifulSoup
    
    soup = BeautifulSoup(html, 'html.parser')
    contracts = []
    
    # Find all contract divs
    contract_divs = soup.find_all('div', class_="border block")
    
    for div in contract_divs:
        try:
            # Extract contract details
            contract_no_elem = div.find(class_="ajxtag_order_number")
            contract_date_elem = div.find(class_="ajxtag_contract_date")
            total_value_elem = div.find(class_="ajxtag_totalvalue")
            
            contract_no = contract_no_elem.get_text(strip=True) if contract_no_elem else ""
            contract_date = contract_date_elem.get_text(strip=True) if contract_date_elem else ""
            total_value_str = total_value_elem.get_text(strip=True) if total_value_elem else ""
            
            # Clean total value (remove currency symbols, commas, etc.)
            total_value = 0
            if total_value_str:
                # Extract numeric value from string (remove currency symbols, commas)
                numeric_match = re.search(r'[\d,]+\.?\d*', total_value_str.replace(',', ''))
                if numeric_match:
                    try:
                        total_value = float(numeric_match.group())
                    except ValueError:
                        total_value = 0
            
            # Find item details in the table (skip header row, use second row if present)
            table = div.find('table')
            item_title = ""
            brand = ""
            model = ""
            quantity = 0
            unit_price = 0
            
            if table:
                rows = table.find_all('tr')
                # Look for data rows starting from index 1 (skip header at index 0)
                data_row = None
                for i in range(1, len(rows)):  # Skip first row which might be header
                    row = rows[i]
                    cells = row.find_all('td')
                    if len(cells) >= 4:  # At least 4 cells for item details
                        data_row = row
                        break
                
                if data_row:
                    cells = data_row.find_all('td')
                    if len(cells) >= 4:
                        item_title = cells[0].get_text(strip=True) if len(cells) > 0 else ""
                        brand = cells[1].get_text(strip=True) if len(cells) > 1 else ""
                        model = cells[2].get_text(strip=True) if len(cells) > 2 else ""
                        
                        # Extract quantity
                        qty_text = cells[3].get_text(strip=True) if len(cells) > 3 else ""
                        if qty_text:
                            qty_match = re.search(r'[\d,]+\.?\d*', qty_text.replace(',', ''))
                            if qty_match:
                                try:
                                    quantity = float(qty_match.group())
                                except ValueError:
                                    quantity = 0
            
            # Calculate unit price
            if quantity > 0 and total_value > 0:
                unit_price = total_value / quantity
            
            # Find organization name from the correct element
            org_elem = div.find(class_="ajxtag_orgname")
            organisation = org_elem.get_text(strip=True) if org_elem else ""
            
            contract_data = {
                "contract_no": contract_no,
                "contract_date": contract_date,
                "item_title": item_title,
                "organisation": organisation,
                "brand": brand,
                "model": model,
                "quantity": quantity,
                "total_value": total_value,
                "unit_price": unit_price
            }
            
            contracts.append(contract_data)
            
        except Exception as e:
            print(f"Error parsing contract: {str(e)}")
            continue
    
    return contracts

# ================= AUTOMATIC CATEGORY BINDING =================
def fetch_category_dropdown(session):
    """Fetch and parse the category dropdown from GeM contracts page"""
    from bs4 import BeautifulSoup
    
    url = "https://gem.gov.in/view_contracts"
    try:
        response = session.get(url)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        select_element = soup.find('select', {'id': 'buyer_category'})
        
        if not select_element:
            print("Could not find buyer_category dropdown")
            return {}
        
        categories_map = {}
        for option in select_element.find_all('option'):
            option_value = option.get('value', '')
            option_text = option.get_text(strip=True)
            
            if option_value and option_text:
                # Create normalized version of the category text
                normalized_text = normalize_category_text(option_text)
                if normalized_text:
                    categories_map[normalized_text.lower()] = option_value
                    
        return categories_map

    except Exception as e:
        print(f"Error fetching category dropdown: {str(e)}")
        return {}

def normalize_category_text(text):
    """Normalize category text by removing quality suffixes and standardizing"""
    
    # Remove quality suffixes like (Q1), (Q2), (Q3), etc.
    cleaned = re.sub(r'\s*\(Q\d+\)', '', text)
    
    # Remove trailing spaces
    cleaned = cleaned.strip()
    
    return cleaned

def normalize_category_for_matching(text):
    """Create a version for matching by removing stopwords and standardizing"""
    
    # Remove quality suffixes like (Q1), (Q2), (Q3), etc.
    cleaned = re.sub(r'\s*\(Q\d+\)', '', text)
    
    # Remove common stopwords for matching purposes (but keep version info like V2, V3)
    stopwords = ['for', 'the', 'a', 'an', 'and', 'or', 'of', 'in', 'on', 'at', 'to', 'from', 'by', 'with', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should']
    
    # Split into words and remove stopwords
    words = cleaned.lower().split()
    filtered_words = [word for word in words if word not in stopwords]
    
    # Join back and remove extra spaces
    result = ' '.join(filtered_words).strip()
    
    return result

def determine_seller_eligibility(row):
    """Determine eligible seller types for a bid based on rule-based logic"""
    
    # Initialize default values
    eligible_sellers = []
    restriction_reason = []
    confidence = "Low"  # Default to low confidence
    
    # Get values from the row
    item_category = str(row.get("Item Category", "") or "").lower()
    boq_title = str(row.get("BOQ Title", "") or "").lower()
    
    # Check for service bid (STEP 1)
    service_keywords = ["service", "manpower", "amc", "maintenance", "facility", "transport",
                       "digitization", "scanning", "software", "cloud", "data entry", "support"]
    
    is_service_bid = any(keyword in item_category or keyword in boq_title for keyword in service_keywords)
    
    if is_service_bid:
        eligible_sellers = ["Service Provider"]
        restriction_reason.append("Service-related keywords detected")
        confidence = "High"
        return ", ".join(eligible_sellers), "; ".join(restriction_reason), confidence
    
    # Check for OEM-restricted bid (STEP 2)
    oem_turnover = row.get("OEM Average Turnover (Last 3 Years)", "")
    try:
        oem_turnover_val = float(str(oem_turnover).replace(',', '').replace('N/A', '0').replace('nan', '0'))
    except (ValueError, TypeError):
        oem_turnover_val = 0
    
    if oem_turnover_val > 0:
        eligible_sellers = ["OEM"]
        restriction_reason.append("OEM turnover required")
        confidence = "High"
        return ", ".join(eligible_sellers), "; ".join(restriction_reason), confidence
    
    # Check for high-compliance product bid (STEP 3)
    inspection_required = str(row.get("Inspection Required", "")).lower()
    estimated_bid_value = row.get("Estimated Bid Value", "")
    bid_to_ra_enabled = str(row.get("Bid to RA enabled", "")).lower()
    
    try:
        bid_value = float(str(estimated_bid_value).replace(',', '').replace('N/A', '0').replace('nan', '0'))
    except (ValueError, TypeError):
        bid_value = 0
    
    high_value_threshold = 1000000  # 10 Lakhs as high value threshold
    
    is_high_compliance = (inspection_required == "yes" and 
                          bid_value >= high_value_threshold and 
                          bid_to_ra_enabled == "yes")
    
    if is_high_compliance:
        eligible_sellers = ["OEM", "Manufacturer"]
        restriction_reason.append("High value RA bid with inspection")
        confidence = "Medium-High"
        return ", ".join(eligible_sellers), "; ".join(restriction_reason), confidence
    
    # Check for generic product bid (STEP 4)
    generic_categories = ["camera", "cable", "computer", "furniture", "mobile", "printer", "monitor", "laptop"]
    is_generic = any(cat in item_category for cat in generic_categories)
    
    is_inspection_no = inspection_required == "no" or inspection_required == "optional"
    
    if is_generic and oem_turnover_val == 0 and is_inspection_no:
        eligible_sellers = ["Manufacturer", "Trader"]
        restriction_reason.append("Generic product with no OEM requirements")
        confidence = "Medium"
        return ", ".join(eligible_sellers), "; ".join(restriction_reason), confidence
    
    # Check for low-value/open bid (STEP 5)
    emd_amount = row.get("EMD Amount", "")
    try:
        emd_val = float(str(emd_amount).replace(',', '').replace('N/A', '0').replace('nan', '0'))
    except (ValueError, TypeError):
        emd_val = 0
    
    low_value_threshold = 100000  # 1 Lakh as low value threshold
    is_low_value = bid_value <= low_value_threshold
    is_low_emd = emd_val == 0 or emd_val < 1000
    
    if is_low_value and is_low_emd and oem_turnover_val == 0 and inspection_required != "yes":
        eligible_sellers = ["Trader", "Manufacturer"]
        restriction_reason.append("Low value with low EMD")
        confidence = "High"
        return ", ".join(eligible_sellers), "; ".join(restriction_reason), confidence
    
    # Apply relaxation signals (STEP 6) - if we reach this point, multiple types may be eligible
    startup_relaxation = str(row.get("Startup Relaxation", "")).lower()
    mse_relaxation = str(row.get("MSE Relaxation", "")).lower()
    
    if startup_relaxation == "yes" or mse_relaxation == "yes":
        # If it's a relaxation bid, favor manufacturers and traders
        if startup_relaxation == "yes":
            restriction_reason.append("Startup relaxation applicable")
        if mse_relaxation == "yes":
            restriction_reason.append("MSE relaxation applicable")
        
        # Default to allowing multiple types
        eligible_sellers = ["Manufacturer", "Trader"]
        if oem_turnover_val == 0:  # If no OEM requirement, also allow OEM
            eligible_sellers.append("OEM")
        confidence = "Medium"
    else:
        # Default case when no specific rules matched
        eligible_sellers = ["OEM", "Manufacturer", "Trader"]
        restriction_reason.append("Standard bid with no special restrictions")
        confidence = "Medium"
    
    return ", ".join(eligible_sellers), "; ".join(restriction_reason), confidence

def match_bid_categories_to_dropdown(bid_categories, categories_map):
    """Match bid categories to dropdown options using safe matching logic"""
    matched_categories = {}
    
    for bid_category in bid_categories:
        # First try exact normalized match
        normalized_bid = normalize_category_text(bid_category)
        normalized_key = normalized_bid.lower()
        
        if normalized_key in categories_map:
            matched_categories[bid_category] = categories_map[normalized_key]
            print(f"Exact match found for '{bid_category}' -> '{categories_map[normalized_key]}'")
            continue
        
        # Second try normalized matching (removing stopwords)
        normalized_for_matching = normalize_category_for_matching(bid_category)
        best_matches = []
        
        for dropdown_category, option_value in categories_map.items():
            normalized_dropdown = normalize_category_for_matching(dropdown_category)
            
            # Check for exact normalized match
            if normalized_for_matching == normalized_dropdown:
                best_matches.append((1.0, bid_category, option_value, dropdown_category))
                continue
            
            # Check for partial containment (bid category contains dropdown or vice versa)
            if normalized_for_matching in normalized_dropdown or normalized_dropdown in normalized_for_matching:
                # Calculate a score based on containment
                score = min(len(normalized_for_matching), len(normalized_dropdown)) / max(len(normalized_for_matching), len(normalized_dropdown))
                best_matches.append((score, bid_category, option_value, dropdown_category))
                continue
            
            # Calculate overlap score using tokens
            bid_tokens = set(normalized_for_matching.split())
            dropdown_tokens = set(normalized_dropdown.split())
            common_tokens = bid_tokens.intersection(dropdown_tokens)
            
            if common_tokens:
                score = len(common_tokens) / max(len(bid_tokens), len(dropdown_tokens))
                if score > 0.3:  # Lower threshold to allow more matches
                    best_matches.append((score, bid_category, option_value, dropdown_category))

        # Only match if there's at least one match
        if best_matches:
            best_matches.sort(key=lambda x: x[0], reverse=True)
            
            # Get the highest scoring match
            best_match = best_matches[0]
            
            # Only add if it's not already in matched_categories
            if best_match[1] not in matched_categories:
                matched_categories[best_match[1]] = best_match[2]
                print(f"Matched category '{best_match[1]}' to '{best_match[2]}' (dropdown: '{best_match[3]}') with score {best_match[0]}")
        else:
            # Log warning if no match found
            print(f"Warning: No matching category found for bid category: {bid_category}")
    
    return matched_categories

def fetch_all_contracts_by_category(buyer_category, from_date, to_date, session):
    """Fetch all contracts for a specific category using pagination"""
    all_contracts = []
    page = 0
    
    while True:
        print(f"Fetching page {page} for category {buyer_category}")
        
        html_content = fetch_contract_page(from_date, to_date, buyer_category, page, session)
        
        if not html_content:
            print(f"No content returned for page {page}, stopping")
            break
        
        contracts = parse_contracts(html_content)
        
        # If no contracts found on this page, we've reached the end
        if not contracts:
            print(f"No more contracts found on page {page}, stopping")
            break
        
        all_contracts.extend(contracts)
        
        # Add rate limiting to prevent GeM throttling
        time.sleep(1 + (page % 2))  # Sleep 1-2 seconds between requests
        
        # Move to next page
        page += 1
        
        # Limit to prevent infinite loops (adjust as needed)
        if page > 50:  # Reasonable limit to prevent infinite loops
            print("Reached page limit, stopping")
            break
    
    return all_contracts

def calculate_contract_stats(contracts):
    """Calculate summary statistics for contracts"""
    if not contracts:
        return {
            "min_price": 0,
            "avg_price": 0,
            "max_price": 0,
            "contracts_count": 0
        }
    
    unit_prices = [c.get("unit_price", 0) for c in contracts if c.get("unit_price", 0) > 0]
    
    if not unit_prices:
        return {
            "min_price": 0,
            "avg_price": 0,
            "max_price": 0,
            "contracts_count": len(contracts)
        }
    
    min_price = min(unit_prices)
    max_price = max(unit_prices)
    avg_price = sum(unit_prices) / len(unit_prices)
    
    return {
        "min_price": min_price,
        "avg_price": avg_price,
        "max_price": max_price,
        "contracts_count": len(contracts)
    }

def automatic_category_binding(bid_categories, from_date, to_date, session):
    """Main function to implement automatic category binding for GeM contract search"""
    
    # Step 1: Fetch category dropdown from GeM
    categories_map = fetch_category_dropdown(session)
    
    if not categories_map:
        print("Failed to fetch category dropdown")
        return {}
    
    # Step 2: Match bid categories to dropdown options
    matched_categories = match_bid_categories_to_dropdown(bid_categories, categories_map)
    
    # Step 3: Fetch contracts for each matched category
    results = {}
    for bid_category, category_code in matched_categories.items():
        print(f"Fetching contracts for category: {bid_category} (code: {category_code})")
        
        contracts = fetch_all_contracts_by_category(category_code, from_date, to_date, session)
        
        # Format the contracts for the output
        formatted_contracts = []
        for contract in contracts:
            formatted_contract = {
                "organisation": contract.get("organisation", ""),
                "brand": contract.get("brand", ""),
                "model": contract.get("model", ""),
                "unit_price": contract.get("unit_price", 0),
                "contract_date": contract.get("contract_date", ""),
                "quantity": contract.get("quantity", 0)  # Include quantity for uniqueness
            }
            formatted_contracts.append(formatted_contract)
        
        # Apply unique contracts logic: keep only 10 unique records based on (unit_price, quantity)
        # Sort by contract_date DESC (latest first)
        def parse_contract_date(date_str):
            """Parse contract date in DD-MM-YYYY format for proper sorting"""
            try:
                if not date_str or date_str == "—":
                    return None
                from datetime import datetime
                return datetime.strptime(date_str, "%d-%m-%Y")
            except:
                return None
        
        # Sort by contract_date DESC (latest first), handling invalid dates
        from datetime import datetime
        formatted_contracts.sort(
            key=lambda x: parse_contract_date(x["contract_date"]) or datetime.min, 
            reverse=True
        )
        
        # Build unique contracts list using (unit_price, quantity) as uniqueness key
        unique_contracts = []
        seen_keys = set()
        
        for contract in formatted_contracts:
            # Create uniqueness key: (unit_price, quantity) if quantity exists, else (unit_price,) if quantity is missing/null
            unit_price = contract.get("unit_price", 0)
            quantity = contract.get("quantity", 0)
            
            if quantity is None or quantity == 0 or quantity == "":
                # If quantity is missing or null, uniqueness based on unit_price only
                uniqueness_key = (unit_price,)
            else:
                # Use both unit_price and quantity for uniqueness
                uniqueness_key = (unit_price, quantity)
            
            if uniqueness_key not in seen_keys:
                unique_contracts.append(contract)
                seen_keys.add(uniqueness_key)
                
                # Stop when we reach 10 unique contracts
                if len(unique_contracts) >= 10:
                    break
        
        # Calculate statistics
        stats = calculate_contract_stats(unique_contracts)
        
        results[bid_category] = {
            "summary": stats,
            "contracts": unique_contracts
        }
        
        print(f"Found {len(unique_contracts)} unique contracts for {bid_category}")

    return results

# ================= API ENDPOINTS =================
@app.get("/")
def root():
    return {"message": "GeM Bid Scanner API", "status": "running"}

@app.get("/health")
def health_check():
    """Health check endpoint to verify database connection"""
    try:
        # Test database connection
        conn = DB_CONNECTOR.get_connection()
        conn.close()
        return {
            "status": "healthy",
            "database": "connected",
            "message": "API is running and database is accessible"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(e)
        }


@app.get("/api/user/{user_id}/relevant-bids")
async def get_user_relevant_bids(
    user_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200)
):
    """Get relevant bids for user (paginated)"""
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

@app.get("/api/user/{user_id}/all-bids")
async def get_user_all_bids(
    user_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200)
):
    """Get all bids for user (paginated)"""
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

# ================= AUTHENTICATION ENDPOINTS =================
@app.post("/api/signup")
async def signup(request: SignUpRequest):
    """User signup endpoint"""
    try:
        # Validate input
        if not request.username or not request.email or not request.password:
            return AuthResponse(
                success=False,
                message="Username, email, and password are required"
            )
        
        # Check password strength
        if len(request.password) < 6:
            return AuthResponse(
                success=False,
                message="Password must be at least 6 characters long"
            )
        
        # Create user
        user_id = create_user(request.username, request.email, request.password)
        
        if user_id:
            # Generate token
            token = generate_token(user_id)
            return AuthResponse(
                success=True,
                message="User created successfully",
                user_id=user_id,
                token=token
            )
        else:
            return AuthResponse(
                success=False,
                message="User already exists with this username or email"
            )
            
    except Exception as e:
        print(f"Signup error: {e}")
        return AuthResponse(
            success=False,
            message="Internal server error"
        )

@app.post("/api/signin")
async def signin(request: SignInRequest):
    """User signin endpoint"""
    try:
        # Validate input
        if not request.username or not request.password:
            return AuthResponse(
                success=False,
                message="Username and password are required"
            )
        
        # Authenticate user
        user_id = authenticate_user(request.username, request.password)
        
        if user_id:
            # Generate token
            token = generate_token(user_id)
            return AuthResponse(
                success=True,
                message="Login successful",
                user_id=user_id,
                token=token
            )
        else:
            return AuthResponse(
                success=False,
                message="Invalid username or password"
            )
            
    except Exception as e:
        print(f"Signin error: {e}")
        return AuthResponse(
            success=False,
            message="Internal server error"
        )

@app.post("/api/validate-token")
async def validate_session(request: dict):
    """Validate user session token"""
    try:
        token = request.get("token")
        if not token:
            return {"valid": False, "message": "Token required"}
        
        user_id = validate_token(token)
        if user_id:
            return {"valid": True, "user_id": user_id}
        else:
            return {"valid": False, "message": "Invalid or expired token"}
            
    except Exception as e:
        print(f"Token validation error: {e}")
        return {"valid": False, "message": "Internal server error"}

@app.post("/scan/start")
def start_scan(request: ScanRequest, background_tasks: BackgroundTasks):
    global scan_state
    
    # Extract user_id from token - REQUIRED for authentication
    user_id = None
    if request.token:
        user_id = validate_token(request.token)
        print(f"DEBUG: Token provided: {request.token[:10]}..., Validated user_id: {user_id}")
    else:
        print("DEBUG: No token provided in request")
    
    # Require valid authentication
    if not user_id:
        print("DEBUG: Authentication failed - no valid user_id found")
        raise HTTPException(status_code=401, detail="Authentication required. Please login first.")
    
    print(f"DEBUG: Starting scan for user_id: {user_id}")
    
    with scan_lock:
        if scan_state["status"] == "running":
            raise HTTPException(status_code=400, detail="A scan is already running")
        
        scan_state = {
            "status": "running",
            "message": "",
            "progress": "Starting scan...",
            "keywords": request.keywords,
            "started_at": datetime.now().isoformat(),
            "completed_at": None,
        }
    
    background_tasks.add_task(run_scan, request.keywords, user_id, request.use_previous_keywords)
    return {"message": "Scan started", "keywords": request.keywords, "user_id": user_id}

@app.get("/scan/status")
def get_scan_status():
    with scan_lock:
        return scan_state.copy()

@app.get("/keywords/list")
def get_keywords_list(token: str = None):
    """Get list of keywords from database - requires authentication"""
    try:
        # Extract user_id from token header or query parameter
        user_id = None
        if token:
            user_id = validate_token(token)
        
        # Require valid authentication - no fallback allowed
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required. Please login first.")
        
        keywords = get_all_keywords_from_database(user_id)
        return {"keywords": keywords}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/data/master")
def get_master_data(request: dict = None):
    """Get data from database and return as JSON - requires authentication"""
    try:
        # Extract user_id from token
        user_id = None
        if request and 'token' in request:
            user_id = validate_token(request['token'])
        
        # Require valid authentication - no fallback allowed
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required. Please login first.")
        
        # Get data from database
        all_bids_df = DB_MANAGER.get_all_bids(user_id)
        all_bids = all_bids_df.to_dict(orient="records") if not all_bids_df.empty else []
        
        # Filter relevant bids (score >= 20)
        relevant_bids_df = all_bids_df[all_bids_df['score'] >= 20] if not all_bids_df.empty else pd.DataFrame()
        relevant_bids = relevant_bids_df.to_dict(orient="records") if not relevant_bids_df.empty else []
        
        # Master data would be the same as all bids for now
        master_data = all_bids
        
        return {
            "all_bids": all_bids,
            "relevant_bids": relevant_bids,
            "master_data": master_data,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/states-cities")
def get_states_cities():
    """Get all states and their cities from the database"""
    try:
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT state_name, city_name 
            FROM state_city_mapping 
            WHERE is_active = 1
            ORDER BY state_name, city_name
        """)
        rows = cursor.fetchall()
        
        # Build the state_city_map dictionary from database results
        state_city_map = {}
        for row in rows:
            state_name = row[0].upper()  # Convert to uppercase to match usage
            city_name = row[1]
            if state_name not in state_city_map:
                state_city_map[state_name] = []
            if city_name not in state_city_map[state_name]:
                state_city_map[state_name].append(city_name)
        
        cursor.close()
        conn.close()
        
        return {
            "success": True,
            "data": state_city_map,
            "count": len(state_city_map)
        }
    except Exception as e:
        print(f"Error fetching states and cities: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/contracts/insights")
def get_contract_insights(request: dict):
    """API endpoint to get contract insights for given bid categories - requires authentication"""
    from datetime import datetime, timedelta
    
    # Extract user_id from token if provided
    user_id = None
    if 'token' in request:
        user_id = validate_token(request['token'])
    
    # Require valid authentication - no fallback allowed
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required. Please login first.")
    
    # Extract bid categories from request
    bid_categories = request.get("bid_categories", [])
    
    # If bid_categories is empty, try to get categories from database based on bid numbers
    if not bid_categories:
        # Get bid numbers from the request
        bid_numbers = request.get("bid_numbers", [])
        if bid_numbers:
            try:
                # Get bids from database
                all_bids_df = DB_MANAGER.get_all_bids(user_id)  # Use authenticated user_id
                
                # Filter bids for the given bid numbers
                filtered_data = all_bids_df[all_bids_df["bid_no"].isin(bid_numbers)]
                
                # Determine categories using the priority logic
                bid_categories = []
                for _, row in filtered_data.iterrows():
                    relevant_categories = str(row.get("relevant_categories_selected_for_notification", "") or "")
                    searched_result = str(row.get("searched_result_generated_in_gemarpts", "") or "")
                    item_category = str(row.get("item_category", "") or "")
                    
                    # Priority 1: Use "Relevant Categories selected for notification" if not empty
                    if relevant_categories and relevant_categories.strip() != "" and relevant_categories.lower() != "nan":
                        # Split by comma/semicolon and trim spaces
                        split_categories = [cat.strip() for cat in re.split(r'[;,]', relevant_categories) if cat.strip()]
                        bid_categories.extend(split_categories)
                    # Priority 2: Use "Searched Result generated in GeMARPTS" if not empty
                    elif searched_result and searched_result.strip() != "" and searched_result.lower() != "nan":
                        bid_categories.append(searched_result.strip())
                    # Priority 3: Use "Item Category"
                    else:
                        if item_category and item_category.strip() != "" and item_category.lower() != "nan":
                            # If Item Category contains comma-separated values, split them safely
                            if ',' in item_category:
                                split_categories = [cat.strip() for cat in item_category.split(',') if cat.strip()]
                                bid_categories.extend(split_categories)
                            else:
                                bid_categories.append(item_category.strip())
            except Exception as e:
                print(f"Error reading database data: {str(e)}")
    
    # Normalize bid categories: split comma-separated strings into individual items
    normalized_categories = []
    for category in bid_categories:
        # Check if the category contains commas and needs to be split
        if isinstance(category, str) and ',' in category:
            # Split by comma and strip whitespace
            split_categories = [item.strip() for item in category.split(',')]
            normalized_categories.extend(split_categories)
        else:
            # Add the category as-is if it's not a comma-separated string
            normalized_categories.append(category)
    
    # Remove duplicates while preserving order
    unique_categories = []
    seen = set()
    for cat in normalized_categories:
        if cat not in seen:
            unique_categories.append(cat)
            seen.add(cat)
    
    # Set default date range to last 90 days
    today = datetime.now()
    thirty_days_ago = today - timedelta(days=30)
    
    from_date = thirty_days_ago.strftime("%d-%m-%Y")
    to_date = today.strftime("%d-%m-%Y")
    
    # Create a session for the request
    session = requests.Session()
    
    # Call the existing automatic category binding function
    results = automatic_category_binding(unique_categories, from_date, to_date, session)
    
    return results

# Load GeM category list from database or predefined set
GEM_CATEGORY_SET = {
    # Common GeM categories
    "computer", "laptop", "printer", "scanner", "monitor", "keyboard", "mouse",
    "server", "storage", "network", "router", "switch", "firewall",
    "furniture", "chair", "table", "desk", "cabinet", "shelf",
    "vehicle", "car", "bus", "truck", "van", "ambulance",
    "medical", "hospital", "clinic", "pharmacy", "laboratory",
    "construction", "building", "civil", "engineering", "infrastructure",
    "electrical", "electronics", "lighting", "wiring", "switchgear",
    "mechanical", "machinery", "equipment", "tools", "instrument",
    "communication", "telecom", "broadcasting", "radio", "television",
    "security", "surveillance", "cctv", "access control", "alarm",
    "maintenance", "repair", "service", "support", "consulting"
}

# Define the blocklist for GeM-inappropriate keywords
GEM_BLOCKLIST = {
    "ltd", "limited", "private", "pvt",
    "company", "companies", "organisation", "organization",
    "office", "offices",
    "employee", "employees", "workforce", "staff",
    "system", "systems", "solution", "solutions",
    "service", "services",
    "technology", "technologies",
    "multifacet", "asset", "tracking",
    "advertisement", "software", "softwares",
    "dashboard", "iit", "kanpur", "incubated", "platform", "management"
}

def extract_gem_keywords_with_ai(user_input: str):
    """Extract GeM-safe keywords using OpenRouter + Mistral"""
    

    
    # Get API key from environment
    api_key = os.getenv('OPENROUTER_API_KEY')
    if not api_key or api_key == 'your_openrouter_api_key_here':
        raise HTTPException(status_code=500, detail="OpenRouter API key not configured")
    
    # System prompt for category matching
    system_prompt = """You are a GeM Category Matching Assistant.

Your task:
- Read the given business / BOQ / brochure content
- Understand what type of PRODUCTS or SERVICES the company SELLS
- From that understanding, SUGGEST which GeM ITEM CATEGORIES are relevant

IMPORTANT:
- Do NOT extract words from text
- Do NOT return company names
- Do NOT return locations, institutes, platforms
- Do NOT return system / solution / management words

STRICT FORMAT RULES:
- Never use underscore (_)
- Never use hyphen (-)
- Never use prefixes like e-, i-, smart-, auto-
- Output must be plain single English nouns only

You are NOT allowed to invent new categories.

You should only suggest GENERIC ITEM TYPES such as:
camera, rfid, kiosk, library, surveillance, attendance, manpower, scanner

Output JSON ONLY:
{
  "possible_categories": ["rfid", "kiosk", "library"]
}"""
    
    # Prepare the request payload
    payload = {
        "model": "mistralai/mistral-7b-instruct",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input}
        ],
        "temperature": 0.1,
        "max_tokens": 500
    }
    
    # Make API request to OpenRouter
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code != 200:
            raise HTTPException(status_code=500, detail=f"OpenRouter API error: {response.text}")
        
        # Parse the response
        result = response.json()
        ai_response = result['choices'][0]['message']['content']
        
        # Parse JSON response
        parsed_response = json.loads(ai_response)
        possible_categories = parsed_response.get('possible_categories', [])
        ignored = []  # Initialize ignored list
        
        # Validate and clean categories with hard filter
        clean_keywords = []
        for cat in possible_categories:
            cat_clean = cat.strip().lower()
            
            # First check if the category passes basic validation
            if (
                cat_clean
                and ' ' not in cat_clean
                and len(cat_clean) >= 3
                and cat_clean not in GEM_BLOCKLIST
            ):
                # THEN check if it exists in the official GeM category list
                if cat_clean in GEM_CATEGORY_SET:
                    clean_keywords.append(cat_clean)
                else:
                    ignored.append(cat)
            else:
                ignored.append(cat)
        
        return {
            "keywords": clean_keywords,
            "ignored": ignored
        }
            
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")


@app.post("/api/keyword-extract")
async def extract_keywords(request: dict):
    """Extract keywords from user input using AI"""
    try:
        user_input = request.get("text", "")
        source = request.get("source", "manual")
        
        if not user_input.strip():
            raise HTTPException(status_code=400, detail="No input text provided")
        
        # Extract keywords using OpenRouter
        result = extract_gem_keywords_with_ai(user_input)
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/keyword-extract-file")
async def extract_keywords_from_file(file: UploadFile = File(...)):
    """Extract keywords from uploaded file"""
    try:
        # Read file content based on file type
        file_content = ""
        
        if file.content_type == "text/plain":
            # Plain text file
            content = await file.read()
            file_content = content.decode("utf-8")
        elif file.content_type == "application/pdf":
            # PDF file - extract text
            content = await file.read()
            
            # Write to temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
                tmp_file.write(content)
                tmp_file_path = tmp_file.name
            
            # Extract text from PDF
            import pdfplumber
            with pdfplumber.open(tmp_file_path) as pdf:
                pages_content = [page.extract_text() for page in pdf.pages if page.extract_text()]
                file_content = "".join(pages_content)
                num_pages = len(pdf.pages)
                pages_with_text = len(pages_content)
            
            # Clean up temp file
            os.unlink(tmp_file_path)
        elif file.content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            # DOCX file - extract text
            content = await file.read()
            
            # Write to temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.docx') as tmp_file:
                tmp_file.write(content)
                tmp_file_path = tmp_file.name
            
            # Extract text from DOCX
            from docx import Document
            doc = Document(tmp_file_path)
            file_content = "\n".join([paragraph.text for paragraph in doc.paragraphs if paragraph.text])
            
            # Clean up temp file
            os.unlink(tmp_file_path)
        elif file.content_type == "application/vnd.openxmlformats-officedocument.presentationml.presentation":
            # PPTX file - extract text
            content = await file.read()
            
            # Write to temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pptx') as tmp_file:
                tmp_file.write(content)
                tmp_file_path = tmp_file.name
            
            # Extract text from PPTX
            from pptx import Presentation
            prs = Presentation(tmp_file_path)
            file_content = ""
            for slide in prs.slides:
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        file_content += shape.text + "\n"
            
            # Clean up temp file
            os.unlink(tmp_file_path)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {file.content_type}")
        
        if not file_content.strip():
            raise HTTPException(status_code=400, detail="No text content found in file")
        
        # Extract keywords using OpenRouter
        result = extract_gem_keywords_with_ai(file_content)
        
        return result
        
    except HTTPException:
        raise
    except ImportError as e:
        raise HTTPException(status_code=500, detail=f"Missing dependency: {str(e)}. Please install with: pip install python-docx python-pptx")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


@app.post("/api/keywords/save")
def save_keywords(request: dict):
    """Save selected keywords to database"""
    try:
        keywords_to_save = request.get("keywords", [])
        if not keywords_to_save:
            raise HTTPException(status_code=400, detail="No keywords provided")
        
        # Save keywords to database (function handles duplicates automatically)
        save_keywords_to_database(keywords_to_save, 1)  # Default user_id for now
        
        return {
            "message": f"Successfully saved {len(keywords_to_save)} keywords",
            "saved_count": len(keywords_to_save),
            "skipped_count": 0,
            "keywords": keywords_to_save
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error saving keywords: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)