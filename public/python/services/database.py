"""
Database services for GeM Insights API
"""
import os
import pyodbc
import re
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import pandas as pd
from dotenv import load_dotenv
from utils.helpers import apply_consignee_city_fallback


# Define _parse_dt function locally to avoid circular import
from datetime import datetime

def _parse_dt(val):
    if not val:
        return None
    val = str(val).strip()
    try:
        if ":" in val:
            # Handle single-digit hour formats like "9:00 PM" by padding with zero
            # Convert "13-02-2026 9:00 PM" to "13-02-2026 09:00 PM" for parsing
            import re
            # Pattern to match single-digit hours followed by minutes and AM/PM
            single_digit_hour_pattern = r'(\d{2}-\d{2}-\d{4}) (\d):([0-5]\d [AP]M)'
            match = re.match(single_digit_hour_pattern, val)
            if match:
                date_part = match.group(1)
                hour_part = match.group(2).zfill(2)  # Pad single digit with zero
                time_part = match.group(3)
                padded_val = f"{date_part} {hour_part}:{time_part}"
                try:
                    return datetime.strptime(padded_val, "%d-%m-%Y %H:%M %p")
                except ValueError:
                    pass
            
            # Try different datetime formats - including YYYY-MM-DD formats
            formats_to_try = [
                "%Y-%m-%d %H:%M:%S",    # YYYY-MM-DD 24-hour with seconds
                "%Y-%m-%d %H:%M",      # YYYY-MM-DD 24-hour without seconds
                "%d-%m-%Y %H:%M:%S",    # 24-hour with seconds
                "%d-%m-%Y %H:%M",      # 24-hour without seconds  
                "%d-%m-%Y %I:%M:%S %p", # 12-hour with seconds and AM/PM
                "%d-%m-%Y %I:%M %p",   # 12-hour with AM/PM (space)
                "%d-%m-%Y %I:%M%p",    # 12-hour with AM/PM (no space)
            ]
            for fmt in formats_to_try:
                try:
                    return datetime.strptime(val, fmt)
                except ValueError:
                    continue
            # If all specific formats fail, try generic approach
            return datetime.strptime(val, "%d-%m-%Y %H:%M:%S")
        # Also handle YYYY-MM-DD format for date-only
        elif "-" in val and len(val.split("-")[0]) == 4:
            # YYYY-MM-DD format
            try:
                return datetime.strptime(val, "%Y-%m-%d")
            except ValueError:
                pass
        return datetime.strptime(val, "%d-%m-%Y")
    except:
        return None

# Load environment variables
load_dotenv()

# Global state_city_map - will be populated from database
state_city_map = {}

# Load state-city mapping from database
def load_state_city_map():
    """Load state-city mapping from database into global state_city_map"""
    global state_city_map
    try:
        conn = DB_CONNECTOR.get_connection()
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
# load_state_city_map()  # Defer until after global instances are created

# Ensure pyodbc can find drivers
if os.name == 'nt':  # Windows
    pyodbc.drivers()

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


class DatabaseManager:
    def __init__(self):
        """Initialize database manager - assuming tables already exist"""
        self.connector = DB_CONNECTOR
        print("Database manager initialized - using existing tables")
    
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
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        ('pre_bid_detail', lambda r: r.get("pre_bid_detail", "")),
                    ]
                    
                    # Build dynamic UPDATE statement with only non-PDF-placeholder fields
                    for field_name, getter in field_mappings:
                        value = self._sanitize_text_value(getter(row))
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
                        value = self._sanitize_text_value(row.get(html_field))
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
                        
                    # Get all values with proper defaults to avoid NULLs
                    bid_no_val = self._sanitize_text_value(row.get("Bid No") or row.get("bid_no") or "")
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
                            participation_restricted_to_government_seller,
                            additional_qualification_links,
                            pre_bid_detail,
                            created_date, user_id, matched_keywords, matched_keyword_count
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        bid_no_val,
                        self._sanitize_text_value(row.get("keyword", "")),
                        row.get("score", 0),
                        self._sanitize_text_value(row.get("end_date", "")),
                        self._sanitize_text_value(row.get("document_link", "")),
                        self._sanitize_text_value(row.get("bid_start_datetime") or ""),
                        self._sanitize_text_value(row.get("bid_end_datetime") or ""),
                        self._sanitize_text_value(row.get("bid_opening_datetime") or ""),
                        self._sanitize_text_value(row.get("ministry_state_name") or ""),
                        self._sanitize_text_value(row.get("department_name") or ""),
                        self._sanitize_text_value(row.get("organisation_name") or ""),
                        self._sanitize_text_value(row.get("office_name") or ""),
                        self._sanitize_text_value(row.get("total_quantity") or ""),
                        self._sanitize_text_value(row.get("item_category") or ""),
                        self._sanitize_text_value(row.get("specification_document") or ""),
                        self._sanitize_text_value(row.get("boq_detail_document") or ""),
                        self._sanitize_text_value(row.get("buyer_added_bid_specific_atc") or ""),
                        self._sanitize_text_value(row.get("Bid Status") or "New"),  # Default to New if not provided
                        row.get("Extension Count") or 0,
                        self._sanitize_text_value(row.get("Verification Status") or "Verified"),  # Default to Verified
                        self._sanitize_text_value(row.get("Last Seen Date") or datetime.now().strftime('%d-%m-%Y')),
                        self._sanitize_text_value(row.get("emd_advisory_bank", "")),
                        self._sanitize_text_value(row.get("emd_amount", "")),
                        self._sanitize_text_value(row.get("epbg_advisory_bank", "")),
                        self._sanitize_text_value(row.get("epbg_percentage", "")),
                        self._sanitize_text_value(row.get("bid_offer_validity", "")),
                        self._sanitize_text_value(row.get("gem_primary_product_category", "")),
                        self._sanitize_text_value(row.get("gem_relevant_categories", "")),
                        self._sanitize_text_value(row.get("gem_search_keyword", "")),
                        self._sanitize_text_value(row.get("boq_title", "")),
                        self._sanitize_text_value(row.get("searched_strings_used_in_gemarpts", "")),
                        self._sanitize_text_value(row.get("searched_result_generated_in_gemarpts", "")),
                        self._sanitize_text_value(row.get("relevant_categories_selected_for_notification", "")),
                        self._sanitize_text_value(row.get("min_avg_annual_turnover", "")),
                        self._sanitize_text_value(row.get("oem_avg_turnover", "")),
                        self._sanitize_text_value(row.get("years_of_experience", "")),
                        self._sanitize_text_value(row.get("mse_relaxation", "")),
                        self._sanitize_text_value(row.get("startup_relaxation", "")),
                        self._sanitize_text_value(row.get("documents_required", "")),
                        self._sanitize_text_value(row.get("show_documents_to_all_bidders", "")),
                        row.get("min_bids_to_disable_auto_extension", 0),
                        row.get("auto_extension_days", 0),
                        row.get("number_of_auto_extension_count", 0),
                        self._sanitize_text_value(row.get("bid_to_ra_enabled", "")),
                        self._sanitize_text_value(row.get("ra_qualification_rule", "")),
                        self._sanitize_text_value(row.get("type_of_bid", "")),
                        self._sanitize_text_value(row.get("tech_clarification_time", "")),
                        self._sanitize_text_value(row.get("inspection_required", "")),
                        self._sanitize_text_value(row.get("estimated_bid_value", "")),
                        self._sanitize_text_value(row.get("payment_timelines", "")),
                        self._sanitize_text_value(row.get("duration_of_epbg", "")),
                        self._sanitize_text_value(row.get("consignee_city", "")),
                        self._sanitize_text_value(row.get("eligible_seller_types", "")),
                        self._sanitize_text_value(row.get("seller_restriction_reason", "")),
                        self._sanitize_text_value(row.get("seller_type_confidence", "")),
                        self._sanitize_text_value(row.get("participation_restricted_to_government_seller", "")),
                        self._sanitize_text_value(row.get("additional_qualification_links", "")),
                        self._sanitize_text_value(row.get("pre_bid_detail", "")),
                        row.get("created_date", datetime.now()),
                        row.get("user_id", 0),
                        # Calculate matched_keywords and matched_keyword_count
                        *self.calculate_matched_keywords(row)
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
                    'participation_restricted_to_government_seller',
                    'additional_qualification_links', 'pre_bid_detail',
                    'created_date', 'user_id', 'matched_keywords', 'matched_keyword_count'
                ]
                
                # Only include fields that have non-empty values and are valid columns
                # Special handling for consignee_city to allow placeholder values
                for key, value in bid_data.items():
                    if key in ["matched_keywords", "matched_keyword_count"]:
                        continue
                    if key != "bid_no" and key in valid_columns and value is not None:
                        value = self._sanitize_text_value(value)
                        value_str = str(value).strip()
                        # For consignee_city, allow placeholder values to be stored
                        if key == "consignee_city":
                            if value_str and value_str not in ["", "None"]:
                                update_fields.append(f"{key} = ?")
                                update_params.append(value)
                        # For other fields, only include non-empty values
                        elif value_str != "":
                            # Special handling for date fields to prevent invalid date storage
                            if key == 'end_date':
                                sanitized_date = self._sanitize_html_end_date(value)
                                if sanitized_date:
                                    update_fields.append(f"{key} = ?")
                                    update_params.append(sanitized_date)
                            elif key in ['bid_end_datetime', 'bid_opening_datetime']:
                                # PDF/opening dates are normalized to DD-MM-YYYY H:MM AM/PM.
                                sanitized_date = self._sanitize_date_value(value)
                                if sanitized_date:  # Only add if not empty after sanitization
                                    update_fields.append(f"{key} = ?")
                                    update_params.append(sanitized_date)
                            else:
                                update_fields.append(f"{key} = ?")
                                update_params.append(value)
                
                # Add matched_keywords and matched_keyword_count to the update (only once)
                matched_keywords, matched_keyword_count = self.calculate_matched_keywords(bid_data)
                update_fields.append("matched_keywords = ?")
                update_fields.append("matched_keyword_count = ?")
                update_params.extend([matched_keywords, matched_keyword_count])
                
                if update_fields:  # Only update if there are fields to update
                    update_params.append(bid_data["bid_no"])  # Add bid_no for WHERE clause
                    sql = f"UPDATE bids SET {', '.join(update_fields)} WHERE bid_no = ?"
                    cursor.execute(sql, tuple(update_params))
                else:
                    pass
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
                    'participation_restricted_to_government_seller',
                    'additional_qualification_links', 'pre_bid_detail',
                    'created_date', 'user_id', 'matched_keywords', 'matched_keyword_count'
                ]
                
                for key, value in bid_data.items():
                    if key in ["matched_keywords", "matched_keyword_count"]:
                        continue
                    if key in valid_columns:  # Only add valid columns to avoid database errors
                        columns.append(key)
                        values.append("?")
                        value = self._sanitize_text_value(value)
                        # Handle default values for numeric fields
                        if key in ["score", "extension_count"] and (value is None or value == ""):
                            params.append(0)
                        elif key == "consignee_city" and (value is None or str(value).strip() == "" or value == "N/A" or value == "NOT_SPECIFIED"):
                            # Keep consignee_city empty when it cannot be resolved.
                            params.append("")
                        elif key == "consignee_city":
                            params.append(value)
                        elif value is None:
                            params.append("")
                        elif key == 'end_date':
                            sanitized_date = self._sanitize_html_end_date(value)
                            params.append(sanitized_date)
                        elif key in ['bid_end_datetime', 'bid_opening_datetime']:
                            # PDF/opening dates are normalized to DD-MM-YYYY H:MM AM/PM.
                            sanitized_date = self._sanitize_date_value(value)
                            params.append(sanitized_date)
                        else:
                            params.append(value)
                
                # Add matched_keywords and matched_keyword_count if they're not already in the bid_data
                if "matched_keywords" not in bid_data:
                    matched_keywords, matched_keyword_count = self.calculate_matched_keywords(bid_data)
                    columns.append("matched_keywords")
                    columns.append("matched_keyword_count")
                    values.extend(["?", "?"])
                    params.extend([matched_keywords, matched_keyword_count])
                
                sql = f"INSERT INTO bids ({', '.join(columns)}) VALUES ({', '.join(values)})"
                cursor.execute(sql, tuple(params))
            
            conn.commit()
    
    def _sanitize_html_end_date(self, date_value):
        """Keep the live HTML card end_date exactly as received."""
        if date_value is None:
            return ""

        str_date = str(date_value).strip()
        if str_date in ["N/A", "NAN", "NULL", "None", "", "nan"]:
            return ""

        return str_date[:50]

    def _sanitize_text_value(self, value):
        """Normalize empty placeholder text so punctuation-only values are not stored."""
        if value is None:
            return ""

        if isinstance(value, str):
            text = value.strip()
            if not text:
                return ""
            if re.fullmatch(r"[.,]+", text):
                return ""
            return text

        return value

    def _sanitize_date_value(self, date_value):
        """Sanitize date values and standardize PDF/opening dates to DD-MM-YYYY H:MM AM/PM"""
        if date_value is None:
            return ""
        
        str_date = str(date_value).strip()
        
        # Check for known invalid date representations
        if str_date in ["N/A", "NAN", "NULL", "None", "", "nan"]:
            return ""
        
        # Check if the date is in a valid format
        try:
            parsed_date = _parse_dt(str_date)
            if parsed_date is not None:
                # Format to DD-MM-YYYY H:MM AM/PM format
                day = parsed_date.day
                month = parsed_date.month
                year = parsed_date.year
                hour = parsed_date.hour
                minute = parsed_date.minute
                
                # Convert 24-hour to 12-hour format
                if hour == 0:
                    hour_12 = 12
                    am_pm = "AM"
                elif hour < 12:
                    hour_12 = hour
                    am_pm = "AM"
                elif hour == 12:
                    hour_12 = 12
                    am_pm = "PM"
                else:
                    hour_12 = hour - 12
                    am_pm = "PM"
                
                # Format as DD-MM-YYYY H:MM AM/PM (without leading zeros on hour)
                formatted_date = f"{day:02d}-{month:02d}-{year} {hour_12}:{minute:02d} {am_pm}"
                return formatted_date
            else:
                return ""  # Return empty string for invalid dates
        except Exception:
            return ""  # Return empty string if parsing fails
    
    def get_bid_by_no(self, bid_no):
        """Get single bid details"""
        query = "SELECT * FROM bids WHERE bid_no = ?"
        params = (bid_no,)
        results = self.connector.execute_query(query, params)
        return results[0] if results else None

    def get_bid_by_showbid_id(self, showbid_id: str):
        """Find bid using showbidDocument id inside document_link."""
        try:
            pattern = f"%showbidDocument/{showbid_id}%"
            query = "SELECT TOP 1 * FROM bids WHERE document_link LIKE ?"
            results = self.connector.execute_query(query, (pattern,))
            return results[0] if results else None
        except Exception as e:
            print(f"Error fetching bid by showbid_id: {e}")
            return None

    def get_bid_by_id(self, bid_id: int):
        """Get bid by id from database"""
        try:
            query = "SELECT * FROM bids WHERE id = ?"
            results = self.connector.execute_query(query, (bid_id,))
            return results[0] if results else None
        except Exception as e:
            print(f"Error fetching bid by id: {e}")
            return None

    def _table_has_column(self, table_name: str, column_name: str) -> bool:
        try:
            rows = self.connector.execute_query(
                """
                SELECT 1
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_NAME = ? AND COLUMN_NAME = ?
                """,
                (table_name, column_name),
            )
            return bool(rows)
        except Exception as e:
            print(f"Error checking column {column_name} on {table_name}: {e}")
            return False

    def ensure_bids_schema(self):
        """Add forward-compatible bid columns when missing."""
        try:
            if not self._table_has_column("bids", "pre_bid_detail"):
                self.connector.execute_non_query(
                    "ALTER TABLE bids ADD pre_bid_detail NVARCHAR(MAX) NULL"
                )
                print("Added missing bids.pre_bid_detail column")
        except Exception as e:
            print(f"Warning: Could not ensure bids schema: {e}")

    def get_company_profile(self, user_id: int):
        """
        Fetch company profile if table exists.
        Safe fallback returns empty dict when table is missing.
        """
        try:
            query = "SELECT TOP 1 * FROM company_profile WHERE user_id = ? ORDER BY updated_at DESC"
            results = self.connector.execute_query(query, (user_id,))
            return results[0] if results else {}
        except Exception as e:
            print(f"Company profile not available: {e}")
            return {}

    def upsert_company_profile(self, user_id: int, data: Dict[str, Any]):
        """Insert or update company profile for a user."""
        try:
            existing = self.connector.execute_query(
                "SELECT TOP 1 id FROM company_profile WHERE user_id = ?",
                (user_id,),
            )
            fields = [
                "company_name",
                "company_address",
                "company_profile_title",
                "gst_no",
                "pan_no",
                "udyam_no",
                "phone_no",
                "email_id",
                "minimum_local_content",
                "local_value_addition_location",
                "signatory_name",
                "authorized_person",
                "designation",
                "position_power_of_attorney",
                "logo_url",
                "signature_url",
                "min_avg_annual_turnover_3y",
                "oem_avg_turnover_3y",
                "years_of_experience",
            ]
            if self._table_has_column("company_profile", "is_government_seller"):
                fields.append("is_government_seller")

            values = [data.get(f) for f in fields]

            if existing:
                set_clause = ",\n                        ".join([f"{field} = ?" for field in fields])
                query = f"""
                    UPDATE company_profile SET
                        {set_clause},
                        updated_at = GETDATE()
                    WHERE user_id = ?
                """
                self.connector.execute_non_query(query, (*values, user_id))
            else:
                insert_fields = ["user_id", *fields, "created_at", "updated_at"]
                field_sql = ",\n                        ".join(insert_fields)
                value_placeholders = ", ".join(["?"] * (1 + len(fields)))
                query = f"""
                    INSERT INTO company_profile (
                        {field_sql}
                    ) VALUES ({value_placeholders}, GETDATE(), GETDATE())
                """
                self.connector.execute_non_query(query, (user_id, *values))
            return True
        except Exception as e:
            print(f"Company profile upsert error: {e}")
            return False
    
    def get_dashboard_summary(self, user_id: int):
        """
        Get dashboard summary data using stored procedure.
        Uses DB stored procedure (GetDashboardSummary_New) only.
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("EXEC GetDashboardSummary_New @user_id = ?", (user_id,))
        row = cursor.fetchone()

        cursor.close()
        conn.close()

        if not row:
            return {
                "relevantBids": 0,
                "newBidsToday": 0,
                "extendedBids": 0,
                "closingSoon": 0,
                "boqBids": 0,
            }

        return {
            "relevantBids": row[0],
            "newBidsToday": row[1],
            "extendedBids": row[2],
            "closingSoon": row[3],
            "boqBids":row[4],
        }
    
    def get_dashboard_stats_fallback(self, user_id):
        """Get dashboard statistics - fallback method without stored procedure"""
        try:
            # Fallback method using direct queries
            today = datetime.now().strftime('%d-%m-%Y')
            three_days_from_now = (datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d')
            
            # Get relevant bids count
            relevant_query = """
                SELECT COUNT(*) as count 
                FROM bids 
                WHERE user_id = ? AND score >= 20 AND bid_status != 'Expired'
            """
            relevant_result = self.connector.execute_query(relevant_query, (user_id,))
            relevant_count = relevant_result[0]['count'] if relevant_result else 0
            
            # Get new bids today
            new_query = """
                SELECT COUNT(*) as count 
                FROM bids 
                WHERE user_id = ? AND last_seen_date = ? AND bid_status = 'New'
            """
            new_result = self.connector.execute_query(new_query, (user_id, today))
            new_count = new_result[0]['count'] if new_result else 0
            
            # Get extended bids
            extended_query = """
                SELECT COUNT(*) as count 
                FROM bids 
                WHERE user_id = ? AND bid_status = 'Extended'
            """
            extended_result = self.connector.execute_query(extended_query, (user_id,))
            extended_count = extended_result[0]['count'] if extended_result else 0
            
            # Get closing soon bids
            closing_query = """
                SELECT COUNT(*) as count 
                FROM bids 
                WHERE user_id = ? AND bid_status != 'Expired' 
                AND bid_end_datetime IS NOT NULL 
                AND bid_end_datetime != ''
                AND bid_end_datetime != 'N/A'
                AND bid_end_datetime != 'NAN'
                AND bid_end_datetime != 'NULL'
                AND ISDATE(LEFT(bid_end_datetime, 10)) = 1
                AND CAST(LEFT(bid_end_datetime, 10) AS DATE) <= ?
            """
            closing_result = self.connector.execute_query(closing_query, (user_id, three_days_from_now))
            closing_count = closing_result[0]['count'] if closing_result else 0
            
            return {
                "relevantBids": relevant_count,
                "newBidsToday": new_count,
                "extendedBids": extended_count,
                "closingSoon": closing_count
            }
                
        except Exception as e:
            print(f"Dashboard stats error: {e}")
            return {
                "relevantBids": 0,
                "newBidsToday": 0,
                "extendedBids": 0,
                "closingSoon": 0
            }
    
    def get_dashboard_stats(self, user_id):
        """Get dashboard statistics"""
        return self.get_dashboard_summary(user_id)
    
    def get_all_bids_paginated(self, user_id, page=1, page_size=100):
        """Get all bids with pagination using stored procedure"""
        try:
            # Try to use the stored procedure first
            query = "EXEC dbo.GetAllBidsByUser @user_id = ?, @page_no = ?, @page_size = ?"
            results = self.connector.execute_query(query, (user_id, page, page_size))
            
            if results:
                # Get total count from the stored procedure result
                total_count = 0
                if results and 'total_count' in results[0]:
                    total_count = results[0]['total_count']
                elif results:
                    # If total_count is not available, estimate from results length
                    total_count = len(results)
                
                # Transform to match frontend expectations
                bids_data = []
                for row in results:
                    bids_data.append({
                        "id": row.get('id', ''),
                        "bidNo": row.get('bid_no', ''),
                        "keyword": row.get('keyword', ''),
                        "score": row.get('score', 0),
                        "endDate": row.get('end_date', ''),
                        "documentLink": row.get('document_link', ''),
                        "bidStartDate": row.get('bid_start_datetime', ''),
                        "bidEndDateTime": row.get('bid_end_datetime', ''),
                        "bidOpeningDateTime": row.get('bid_opening_datetime', ''),
                        "totalQuantity": row.get('total_quantity', ''),
                        "itemCategory": row.get('item_category', ''),
                        "ministryStateName": row.get('ministry_state_name', ''),
                        "departmentName": row.get('department_name', ''),
                        "organisationName": row.get('organisation_name', ''),
                        "officeName": row.get('office_name', ''),
                        "specificationDocument": row.get('specification_document', ''),
                        "boqDetailDocument": row.get('boq_detail_document', ''),
                        "buyerAddedBidSpecificAtc": row.get('buyer_added_bid_specific_atc', ''),
                        "preBidDetail": row.get('pre_bid_detail', ''),
                        "bidStatus": row.get('bid_status', 'Active'),
                        "extensionCount": row.get('extension_count', 0),
                        "verificationStatus": row.get('verification_status', ''),
                        "lastSeenDate": row.get('last_seen_date', datetime.now().strftime('%d-%m-%Y')),
                        "emdAdvisoryBank": row.get('emd_advisory_bank', ''),
                        "emdAmount": row.get('emd_amount', ''),
                        "epbgAdvisoryBank": row.get('epbg_advisory_bank', ''),
                        "epbgPercentage": row.get('epbg_percentage', ''),
                        "bidOfferValidity": row.get('bid_offer_validity', ''),
                        "gemPrimaryProductCategory": row.get('gem_primary_product_category', ''),
                        "gemRelevantCategories": row.get('gem_relevant_categories', ''),
                        "gemSearchKeyword": row.get('gem_search_keyword', ''),
                        "boqTitle": row.get('boq_title', ''),
                        "searchedStringsUsedInGEMARPTS": row.get('searched_strings_used_in_gemarpts', ''),
                        "searchedResultGeneratedInGEMARPTS": row.get('searched_result_generated_in_gemarpts', ''),
                        "relevantCategoriesSelectedForNotification": row.get('relevant_categories_selected_for_notification', ''),
                        "minAvgAnnualTurnover": row.get('min_avg_annual_turnover', ''),
                        "oemAvgTurnover": row.get('oem_avg_turnover', ''),
                        "yearsOfExperience": row.get('years_of_experience', ''),
                        "mseRelaxation": row.get('mse_relaxation', ''),
                        "startupRelaxation": row.get('startup_relaxation', ''),
                        "documentsRequired": row.get('documents_required', ''),
                        "showDocumentsToAllBidders": row.get('show_documents_to_all_bidders', ''),
                        "minBidsToDisableAutoExtension": row.get('min_bids_to_disable_auto_extension', ''),
                        "autoExtensionDays": row.get('auto_extension_days', ''),
                        "numberOfAutoExtensionCount": row.get('number_of_auto_extension_count', ''),
                        "bidToRaEnabled": row.get('bid_to_ra_enabled', ''),
                        "raQualificationRule": row.get('ra_qualification_rule', ''),
                        "typeOfBid": row.get('type_of_bid', ''),
                        "techClarificationTime": row.get('tech_clarification_time', ''),
                        "inspectionRequired": row.get('inspection_required', ''),
                        "estimatedBidValue": row.get('estimated_bid_value', ''),
                        "paymentTimelines": row.get('payment_timelines', ''),
                        "durationOfEPBG": row.get('duration_of_epbg', ''),
                        "consigneeCity": row.get('consignee_city', ''),
                        "eligibleSellerTypes": row.get('eligible_seller_types', ''),
                        "sellerRestrictionReason": row.get('seller_restriction_reason', ''),
                        "sellerTypeConfidence": row.get('seller_type_confidence', ''),
                        "createdDate": row.get('created_date', ''),
                        "userId": row.get('user_id', ''),
                        "whyRelevant": row.get('why_relevant', ''),
                        "matchedKeywordCount": row.get('matched_keyword_count', 0),
                        "totalUserKeywords": row.get('total_user_keywords', 0)
                    })
                
                return {
                    "success": True,
                    "data": bids_data,
                    "count": total_count,
                    "page": page,
                    "page_size": page_size
                }
            else:
                # Fallback to the original query if stored procedure doesn't exist
                offset = (page - 1) * page_size
                
                # Get all bids for user
                query = """
                    SELECT bid_no, keyword, score, end_date, document_link,
                           bid_start_datetime, bid_end_datetime, total_quantity,
                           item_category, ministry_state_name, department_name,
                           organisation_name, office_name, bid_status, extension_count,
                           last_seen_date, created_date
                    FROM bids 
                    WHERE user_id = ?
                    ORDER BY created_date DESC
                    OFFSET ? ROWS FETCH NEXT ? ROWS ONLY
                """
                
                results = self.connector.execute_query(query, (user_id, offset, page_size))
                
                # Get total count for pagination
                count_query = "SELECT COUNT(*) as total FROM bids WHERE user_id = ?"
                count_result = self.connector.execute_query(count_query, (user_id,))
                total_count = count_result[0]['total'] if count_result else 0
                
                # Transform to match frontend expectations
                bids_data = []
                for row in results:
                    bids_data.append({
                        "bidNo": row.get('bid_no', ''),
                        "keyword": row.get('keyword', ''),
                        "score": row.get('score', 0),
                        "endDate": row.get('end_date', ''),
                        "documentLink": row.get('document_link', ''),
                        "bidStartDate": row.get('bid_start_datetime', ''),
                        "bidEndDateTime": row.get('bid_end_datetime', ''),
                        "totalQuantity": row.get('total_quantity', ''),
                        "itemCategory": row.get('item_category', ''),
                        "ministryStateName": row.get('ministry_state_name', ''),
                        "departmentName": row.get('department_name', ''),
                        "organisationName": row.get('organisation_name', ''),
                        "officeName": row.get('office_name', ''),
                        "bidStatus": row.get('bid_status', 'Active'),
                        "extensionCount": row.get('extension_count', 0),
                        "lastSeenDate": row.get('last_seen_date', datetime.now().strftime('%d-%m-%Y')),
                        "createdDate": row.get('created_date', datetime.now().isoformat())
                    })
                
                return {
                    "success": True,
                    "data": bids_data,
                    "count": total_count,
                    "page": page,
                    "page_size": page_size
                }
                
        except Exception as e:
            print(f"All bids error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": True,
                "data": [],
                "count": 0,
                "page": page,
                "page_size": page_size
            }
    
    def get_relevant_bids(self, user_id, page=1, page_size=10):
        """Get relevant bids using your stored procedure"""
        try:
            # Call your stored procedure
            query = "EXEC dbo.GetRelevantBidsByUser @user_id = ?, @page_no = ?, @page_size = ?"
            results = self.connector.execute_query(query, (user_id, page, page_size))
            
            if not results:
                return {
                    "success": True,
                    "data": [],
                    "count": 0,
                    "page": page,
                    "limit": page_size
                }
            
            # Get the total count from the first row (could be in any row since it's repeated)
            total_count = 0
            if results and 'total_count' in results[0]:
                total_count = results[0]['total_count']
            elif results:
                # If total_count is not available, estimate from results length
                total_count = len(results)
            
            # Transform to match frontend expectations
            bids_data = []
            for row in results:
                bids_data.append({
                    "id": row.get('id', ''),
                    "bidNo": row.get('bid_no', ''),
                    "keyword": row.get('keyword', ''),
                    "score": row.get('score', 0),
                    "endDate": row.get('end_date', ''),
                    "documentLink": row.get('document_link', ''),
                    "bidStartDate": row.get('bid_start_datetime', ''),
                    "bidEndDateTime": row.get('bid_end_datetime', ''),
                    "bidOpeningDateTime": row.get('bid_opening_datetime', ''),
                    "totalQuantity": row.get('total_quantity', ''),
                    "itemCategory": row.get('item_category', ''),
                    "ministryStateName": row.get('ministry_state_name', ''),
                    "departmentName": row.get('department_name', ''),
                    "organisationName": row.get('organisation_name', ''),
                    "officeName": row.get('office_name', ''),
                    "specificationDocument": row.get('specification_document', ''),
                    "boqDetailDocument": row.get('boq_detail_document', ''),
                    "buyerAddedBidSpecificAtc": row.get('buyer_added_bid_specific_atc', ''),
                    "preBidDetail": row.get('pre_bid_detail', ''),
                    "bidStatus": row.get('bid_status', 'Active'),
                    "extensionCount": row.get('extension_count', 0),
                    "verificationStatus": row.get('verification_status', ''),
                    "lastSeenDate": row.get('last_seen_date', datetime.now().strftime('%d-%m-%Y')),
                    "emdAdvisoryBank": row.get('emd_advisory_bank', ''),
                    "emdAmount": row.get('emd_amount', ''),
                    "epbgAdvisoryBank": row.get('epbg_advisory_bank', ''),
                    "epbgPercentage": row.get('epbg_percentage', ''),
                    "bidOfferValidity": row.get('bid_offer_validity', ''),
                    "gemPrimaryProductCategory": row.get('gem_primary_product_category', ''),
                    "gemRelevantCategories": row.get('gem_relevant_categories', ''),
                    "gemSearchKeyword": row.get('gem_search_keyword', ''),
                    "boqTitle": row.get('boq_title', ''),
                    "searchedStringsUsedInGEMARPTS": row.get('searched_strings_used_in_gemarpts', ''),
                    "searchedResultGeneratedInGEMARPTS": row.get('searched_result_generated_in_gemarpts', ''),
                    "relevantCategoriesSelectedForNotification": row.get('relevant_categories_selected_for_notification', ''),
                    "minAvgAnnualTurnover": row.get('min_avg_annual_turnover', ''),
                    "oemAvgTurnover": row.get('oem_avg_turnover', ''),
                    "yearsOfExperience": row.get('years_of_experience', ''),
                    "mseRelaxation": row.get('mse_relaxation', ''),
                    "startupRelaxation": row.get('startup_relaxation', ''),
                    "documentsRequired": row.get('documents_required', ''),
                    "showDocumentsToAllBidders": row.get('show_documents_to_all_bidders', ''),
                    "minBidsToDisableAutoExtension": row.get('min_bids_to_disable_auto_extension', ''),
                    "autoExtensionDays": row.get('auto_extension_days', ''),
                    "numberOfAutoExtensionCount": row.get('number_of_auto_extension_count', ''),
                    "bidToRaEnabled": row.get('bid_to_ra_enabled', ''),
                    "raQualificationRule": row.get('ra_qualification_rule', ''),
                    "typeOfBid": row.get('type_of_bid', ''),
                    "techClarificationTime": row.get('tech_clarification_time', ''),
                    "inspectionRequired": row.get('inspection_required', ''),
                    "estimatedBidValue": row.get('estimated_bid_value', ''),
                    "paymentTimelines": row.get('payment_timelines', ''),
                    "durationOfEPBG": row.get('duration_of_epbg', ''),
                    "consigneeCity": row.get('consignee_city', ''),
                    "eligibleSellerTypes": row.get('eligible_seller_types', ''),
                    "sellerRestrictionReason": row.get('seller_restriction_reason', ''),
                    "sellerTypeConfidence": row.get('seller_type_confidence', ''),
                    "createdDate": row.get('created_date', ''),
                    "userId": row.get('user_id', ''),
                    "whyRelevant": row.get('why_relevant', ''),
                    "matchedKeywordCount": row.get('matched_keyword_count', 0),
                    "totalUserKeywords": row.get('total_user_keywords', 0)
                })
            
            return {
                "success": True,
                "data": bids_data,
                "count": total_count,
                "page": page,
                "limit": page_size
            }
            
        except Exception as e:
            print(f"Relevant bids error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": True,
                "data": [],
                "count": 0,
                "page": page,
                "limit": page_size
            }
    
    def update_scan_bid_html(self, bid_no, new_status, extension_count, new_end_date, verification_status, last_seen_date):
        """
        Update mutable HTML fields for an existing bid
        """
        # Sanitize the new_end_date to prevent invalid date storage
        sanitized_end_date = ""  # Default to empty string
        if new_end_date is not None:
            str_new_end_date = str(new_end_date).strip()
            if str_new_end_date not in ["N/A", "NAN", "NULL", "None", "", "nan"]:
                # Check if the date is in a valid format
                try:
                    # Try to parse the date to ensure it's valid
                    parsed_date = _parse_dt(str_new_end_date)
                    if parsed_date is not None:
                        # Validate the parsed date is within SQL Server's acceptable range
                        # SQL Server datetime range: January 1, 1753, through December 31, 9999
                        if 1753 <= parsed_date.year <= 9999:
                            # 🔥 FIX: Store original HTML format instead of SQL format
                            # Keep the original DD-MM-YYYY H:MM AM/PM format for better readability
                            # Only convert to SQL format if needed for database compatibility
                            sanitized_end_date = str_new_end_date[:50]  # Keep original format
                        else:
                            sanitized_end_date = ""  # Date is out of SQL Server range
                    else:
                        sanitized_end_date = ""
                except Exception:
                    sanitized_end_date = ""
            else:
                sanitized_end_date = ""
        else:
            sanitized_end_date = ""
        
        # Also sanitize last_seen_date to prevent datetime conversion errors
        sanitized_last_seen_date = ""  # Default to empty string
        if last_seen_date is not None:
            str_last_seen_date = str(last_seen_date).strip()
            if str_last_seen_date not in ["N/A", "NAN", "NULL", "None", "", "nan"]:
                # Check if the date is in a valid format
                try:
                    # Try to parse the date to ensure it's valid
                    parsed_date = _parse_dt(str_last_seen_date)
                    if parsed_date is not None:
                        # Validate the parsed date is within SQL Server's acceptable range
                        # SQL Server datetime range: January 1, 1753, through December 31, 9999
                        if 1753 <= parsed_date.year <= 9999:
                            sanitized_last_seen_date = str_last_seen_date[:50]  # Keep original format
                        else:
                            sanitized_last_seen_date = ""  # Date is out of SQL Server range
                    else:
                        sanitized_last_seen_date = ""
                except Exception:
                    sanitized_last_seen_date = ""
            else:
                sanitized_last_seen_date = ""
        else:
            sanitized_last_seen_date = ""
        
        # Update BOTH tables - exact same as gem_api.py
        for table in ["bids", "all_bids"]:
            try:
                # Execute update with proper error handling for datetime conversion
                self.connector.execute_non_query(f"""
                    UPDATE {table} SET
                        bid_status = ?,
                        extension_count = ?,
                        end_date = ?,
                        verification_status = ?,
                        last_seen_date = ?
                    WHERE bid_no = ?
                """, (
                    new_status,
                    extension_count,
                    sanitized_end_date,
                    verification_status,
                    sanitized_last_seen_date,
                    bid_no
                ))
            except Exception as e:
                print(f"Error updating {table} for bid {bid_no}: {str(e)}")
                # If the main update fails due to date conversion, try without end_date
                if "datetime" in str(e).lower() or "conversion" in str(e).lower() or "out-of-range" in str(e).lower():
                    try:
                        print(f"Retrying update for {bid_no} without end_date due to datetime conversion error")
                        self.connector.execute_non_query(f"""
                            UPDATE {table} SET
                                bid_status = ?,
                                extension_count = ?,
                                verification_status = ?,
                                last_seen_date = ?
                            WHERE bid_no = ?
                        """, (
                            new_status,
                            extension_count,
                            verification_status,
                            sanitized_last_seen_date,
                            bid_no
                        ))
                    except Exception as retry_e:
                        print(f"Retry update also failed for {table} bid {bid_no}: {str(retry_e)}")
                        # Final fallback: try updating just the status with maximum error protection
                        try:
                            print(f"Final fallback: updating only bid_status for {bid_no}")
                            # Try with a direct SQL query to avoid parameter binding issues
                            self.connector.execute_non_query(f"UPDATE {table} SET bid_status = ? WHERE bid_no = ?", (new_status, bid_no))
                        except Exception as final_e:
                            print(f"Final fallback also failed for {table} bid {bid_no}: {str(final_e)}")
                            # Ultra-last resort: use a different approach to update status
                            try:
                                print(f"Ultra-last resort: updating bid_status with separate connection for {bid_no}")
                                conn = self.connector.get_connection()
                                cursor = conn.cursor()
                                # Use parameterized query to avoid injection while using separate connection
                                cursor.execute(f"UPDATE {table} SET bid_status = ? WHERE bid_no = ?", (new_status, bid_no))
                                conn.commit()
                                cursor.close()
                                conn.close()
                                print(f"Ultra-last resort succeeded for {bid_no}")
                            except Exception as ultra_final_e:
                                print(f"Ultra-last resort also failed for {table} bid {bid_no}: {str(ultra_final_e)}")
                continue
    
    def calculate_matched_keywords(self, row: dict):
        """Calculate matched keywords for a bid row"""
        # Build searchable text by combining specified fields
        searchable_fields = [
            row.get("item_category", ""),
            row.get("gem_search_keyword", ""),
            row.get("gem_relevant_categories", ""),
            row.get("boq_title", ""),
            row.get("department_name", ""),
            row.get("ministry_state_name", ""),
            row.get("organisation_name", ""),
            row.get("office_name", "")
        ]
        
        # Combine all fields and convert to lowercase
        searchable_text = " ".join(searchable_fields).lower()
        
        # Fetch all keywords from global_keywords table
        try:
            keyword_results = self.connector.execute_query("SELECT keyword_text FROM global_keywords")
            all_keywords = [kw["keyword_text"].lower() for kw in keyword_results if kw["keyword_text"]]
        except Exception as e:
            print(f"Error fetching keywords from global_keywords: {e}")
            all_keywords = []
        
        # Find matching keywords
        matched_keywords_list = []
        for keyword in all_keywords:
            if keyword.strip() and keyword in searchable_text and keyword not in matched_keywords_list:
                matched_keywords_list.append(keyword)
        
        # Format matched_keywords as ,keyword1,keyword2,keyword3,
        if matched_keywords_list:
            matched_keywords = "," + ",".join(matched_keywords_list) + ","
            matched_keyword_count = len(matched_keywords_list)
        else:
            matched_keywords = ","
            matched_keyword_count = 0
        
        return matched_keywords, matched_keyword_count

    def insert_bid_result_status(
        self,
        bid_no: str,
        showbid_id: str,
        status_text: Optional[str],
        status_raw: Optional[str] = None,
        source_url: Optional[str] = None,
    ):
        """Insert a bid result status snapshot into bid_result_status table."""
        try:
            self.connector.execute_non_query(
                """
                INSERT INTO bid_result_status (
                    bid_no,
                    showbid_id,
                    status_text,
                    status_raw,
                    source_url,
                    fetched_at
                ) VALUES (?, ?, ?, ?, ?, GETDATE())
                """,
                (
                    bid_no,
                    showbid_id,
                    status_text,
                    status_raw,
                    source_url,
                ),
            )
        except Exception as e:
            print(f"Error inserting bid result status for {bid_no}: {e}")

    def get_latest_bid_result_status(self, bid_no: str):
        """Get latest bid result status snapshot for a bid."""
        try:
            rows = self.connector.execute_query(
                """
                SELECT TOP 1 bid_no, showbid_id, status_text, status_raw, source_url, fetched_at
                FROM bid_result_status
                WHERE bid_no = ?
                ORDER BY fetched_at DESC
                """,
                (bid_no,),
            )
            return rows[0] if rows else None
        except Exception as e:
            print(f"Error fetching bid result status for {bid_no}: {e}")
            return None

    def get_bid_result_by_showbid(self, showbid_id: str):
        """Get latest bid results snapshot for a showbid_id."""
        try:
            rows = self.connector.execute_query(
                """
                SELECT TOP 1
                    bid_no,
                    showbid_id,
                    bid_id,
                    total_applied,
                    total_qualified,
                    total_disqualified,
                    is_financial_open,
                    is_result_complete,
                    winner_name,
                    fetched_at
                FROM bid_results
                WHERE showbid_id = ?
                ORDER BY fetched_at DESC
                """,
                (showbid_id,),
            )
            return rows[0] if rows else None
        except Exception as e:
            print(f"Error fetching bid results for {showbid_id}: {e}")
            return None

    def insert_bid_result(
        self,
        bid_no: str,
        showbid_id: str,
        bid_id: Optional[int],
        total_applied: int,
        total_qualified: int,
        total_disqualified: int,
        is_financial_open: bool,
        is_result_complete: bool,
        winner_name: Optional[str],
    ):
        """Upsert bid results into bid_results table (one row per showbid_id)."""
        try:
            self.connector.execute_non_query(
                """
                IF EXISTS (SELECT 1 FROM bid_results WHERE showbid_id = ?)
                BEGIN
                    UPDATE bid_results
                    SET bid_no = COALESCE(?, bid_no),
                        bid_id = COALESCE(?, bid_id),
                        total_applied = ?,
                        total_qualified = ?,
                        total_disqualified = ?,
                        is_financial_open = ?,
                        is_result_complete = ?,
                        winner_name = ?,
                        fetched_at = GETDATE()
                    WHERE showbid_id = ?
                END
                ELSE
                BEGIN
                    INSERT INTO bid_results (
                        bid_no,
                        showbid_id,
                        bid_id,
                        total_applied,
                        total_qualified,
                        total_disqualified,
                        is_financial_open,
                        is_result_complete,
                        winner_name,
                        fetched_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, GETDATE())
                END
                """,
                (
                    showbid_id,
                    bid_no,
                    bid_id,
                    total_applied,
                    total_qualified,
                    total_disqualified,
                    1 if is_financial_open else 0,
                    1 if is_result_complete else 0,
                    winner_name,
                    showbid_id,
                    bid_no,
                    showbid_id,
                    bid_id,
                    total_applied,
                    total_qualified,
                    total_disqualified,
                    1 if is_financial_open else 0,
                    1 if is_result_complete else 0,
                    winner_name,
                ),
            )
        except Exception as e:
            print(f"Error inserting bid results for {showbid_id}: {e}")

    def update_bid_result_identity(
        self,
        showbid_id: str,
        bid_no: Optional[str],
        bid_id: Optional[int],
    ):
        """Update bid_no/bid_id for an existing bid_results row."""
        if not bid_no and bid_id is None:
            return
        try:
            self.connector.execute_non_query(
                """
                UPDATE bid_results
                SET bid_no = COALESCE(?, bid_no),
                    bid_id = COALESCE(?, bid_id)
                WHERE showbid_id = ?
                """,
                (bid_no, bid_id, showbid_id),
            )
        except Exception as e:
            print(f"Error updating bid_results identity for {showbid_id}: {e}")

    def get_bid_ai_analysis_cache(self, bid_no: str, model: str):
        """Get latest cached AI analysis for bid/model."""
        try:
            rows = self.connector.execute_query(
                """
                SELECT TOP 1
                    content_hash,
                    analysis_text,
                    source_count,
                    document_chars,
                    model,
                    updated_at
                FROM dbo.bid_ai_analysis
                WHERE bid_no = ?
                  AND model = ?
                ORDER BY updated_at DESC
                """,
                (bid_no, model),
            )
            return rows[0] if rows else None
        except Exception as e:
            print(f"Error reading bid_ai_analysis for {bid_no}: {e}")
            raise

    def upsert_bid_ai_analysis_cache(
        self,
        bid_no: str,
        content_hash: str,
        model: str,
        analysis_text: str,
        source_count: int,
        document_chars: int,
    ):
        """Upsert cached AI analysis for bid/model (single row per bid per model)."""
        try:
            self.connector.execute_non_query(
                """
                IF EXISTS (
                    SELECT 1
                    FROM dbo.bid_ai_analysis
                    WHERE bid_no = ? AND model = ?
                )
                BEGIN
                    UPDATE dbo.bid_ai_analysis
                    SET content_hash = ?,
                        analysis_text = ?,
                        source_count = ?,
                        document_chars = ?,
                        updated_at = GETDATE()
                    WHERE bid_no = ? AND model = ?
                END
                ELSE
                BEGIN
                    INSERT INTO dbo.bid_ai_analysis (
                        bid_no,
                        content_hash,
                        model,
                        analysis_text,
                        source_count,
                        document_chars,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, GETDATE(), GETDATE())
                END
                """,
                (
                    bid_no,
                    model,
                    content_hash,
                    analysis_text,
                    source_count,
                    document_chars,
                    bid_no,
                    model,
                    bid_no,
                    content_hash,
                    model,
                    analysis_text,
                    source_count,
                    document_chars,
                ),
            )
        except Exception as e:
            print(f"Error upserting bid_ai_analysis for {bid_no}: {e}")
            raise

    def get_bid_participants_by_showbid(self, showbid_id: str):
        """Return participants for a showbid_id if table supports it."""
        try:
            if not self._table_has_column("bid_participants", "showbid_id"):
                return []
            rows = self.connector.execute_query(
                """
                SELECT
                    seller_name,
                    technical_status,
                    price,
                    rank,
                    is_winner,
                    is_my_company
                FROM bid_participants
                WHERE showbid_id = ?
                """,
                (showbid_id,),
            )
            return rows or []
        except Exception as e:
            print(f"Error fetching bid participants for {showbid_id}: {e}")
            return []

    def insert_bid_participants(
        self,
        showbid_id: str,
        participants: List[Dict[str, Any]],
        bid_id: Optional[int] = None,
    ):
        """Insert bid participants for a showbid_id."""
        if not participants:
            return
        try:
            has_showbid = self._table_has_column("bid_participants", "showbid_id")
            has_bid_id = self._table_has_column("bid_participants", "bid_id")
            bid_id_value = bid_id if bid_id is not None else 0
            base_columns = [
                "seller_name",
                "technical_status",
                "price",
                "rank",
                "is_winner",
                "is_my_company",
            ]
            columns: List[str] = []
            if has_bid_id:
                columns.append("bid_id")
            if has_showbid:
                columns.append("showbid_id")
            columns += base_columns
            placeholders = ", ".join(["?"] * len(columns))
            column_list = ", ".join(columns)

            for p in participants:
                values = [
                    p.get("seller_name"),
                    p.get("technical_status"),
                    p.get("price"),
                    p.get("rank"),
                    1 if p.get("is_winner") else 0,
                    1 if p.get("is_my_company") else 0,
                ]
                prefix: List[Any] = []
                if has_bid_id:
                    prefix.append(bid_id_value)
                if has_showbid:
                    prefix.append(showbid_id)
                values = prefix + values
                self.connector.execute_non_query(
                    f"INSERT INTO bid_participants ({column_list}) VALUES ({placeholders})",
                    tuple(values),
                )
        except Exception as e:
            print(f"Error inserting bid participants for {showbid_id}: {e}")


# Global Database Connector instance
DB_CONNECTOR = DatabaseConnector()

# Global Database Manager instance
DB_MANAGER = DatabaseManager()

try:
    DB_MANAGER.ensure_bids_schema()
except Exception as e:
    print(f"Warning: Could not ensure bids table schema initially: {e}")

# Load the state_city_map after global instances are created
try:
    load_state_city_map()
except Exception as e:
    print(f"Warning: Could not load state_city_map initially: {e}")
    print("This may affect contract search functionality")
