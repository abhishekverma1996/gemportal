"""
GeM Bid Scanner API - Local Development Server
Run with: uvicorn gem_api:app --reload --port 8000

Required packages:
pip install fastapi uvicorn playwright pandas pdfplumber openpyxl requests

Then install Playwright browsers:
playwright install chromium
"""

from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import threading
import pandas as pd
import json
import requests
import os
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

# ================= CONFIGURATION =================
OUTPUT_EXCEL = "GeM_Final_Master_Report_V11.xlsx"
EXCEL_PATH = os.path.join(os.path.dirname(__file__), "..", "data", OUTPUT_EXCEL)

REQUIRED_COLUMNS = [
    "Bid Start Date", "Bid End Date/Time", "Bid Opening Date/Time", 
    "EMD Advisory bank", "EMD Amount", "ePBG Advisory bank", "ePBG Percentage",
    "Bid Offer Validity (From End Date)", "Ministry/State Name", "Department Name", 
    "Organisation Name", "Office Name", "Total Quantity", 
    "GeM Primary Product Category", "GeM Relevant Categories", "GeM Search Keyword",  # New fields added here
    "BOQ Title", "Searched Strings used in GeMARPTS", "Searched Result generated in GeMARPTS", "Relevant Categories selected for notification",  # Additional new fields
    "Item Category", 
    "Minimum Average Annual Turnover of the bidder (For 3 Years)",
    "OEM Average Turnover (Last 3 Years)", "Years of Past Experience Required for same/similar service",
    "MSE Relaxation for Years of Experience and Turnover", "Startup Relaxation for Years Of Experience",
    "Document required from seller", "Do you want to show documents uploaded by bidders to all bidders participated in bid?",
    "Minimum number of bids required to disable automatic bid extension", "Number of days for which Bid would be auto-extended",
    "Number of Auto Extension count", "Bid to RA enabled", "RA Qualification Rule", "Type of Bid",
    "Time allowed for Technical Clarifications during technical evaluation", 
    "Inspection Required", "Estimated Bid Value", "Payment Timelines", "Duration of EPBG",
    "Eligible Seller Types", "Seller Restriction Reason", "Seller Type Confidence",  # Seller eligibility columns
    "Consignee City",  # Consignee city extraction
    "Specification Document",  # Specification document link
    "BOQ Detail Document",  # BOQ detail document link
    "Buyer Added Bid Specific ATC",  # Buyer Added Bid Specific ATC document or text
    "Bid Status", "Extension Count", "Verification Status", "Last Seen Date"  # Extension tracking columns
]

# ================= API SETUP =================
app = FastAPI(title="GeM Bid Scanner API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173", "http://localhost:8080"],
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
class ScanRequest(BaseModel):
    keywords: List[str]
    max_pages: Optional[int] = 10
    use_previous_keywords: Optional[bool] = False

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
    pdf_info = {}
    try:
        r = session.get(url, timeout=45)
        # Handle potential errors during PDF opening and processing
        with pdfplumber.open(io.BytesIO(r.content)) as pdf:
            
            # 🔥 CALL ONLY ONCE
            pdf_info["Consignee City"] = extract_consignee_city_from_pdf(pdf)
            
            # 🔥 TWO-PASS PDF PROCESSING (GOLD STANDARD)
                        
            # PASS-1: Extract hyperlinks (ROBUST METHOD)
            spec_link = None
            boq_link = None
            atc_link = None
                        
            for page in pdf.pages:
                # 🔥 SAFE HYPERLINK EXTRACTION
                links = []
                
                # 1️⃣ Try native hyperlinks
                if hasattr(page, "hyperlinks") and page.hyperlinks:
                    links.extend([h.get("uri") for h in page.hyperlinks if h.get("uri")])
                
                # 2️⃣ FALLBACK: extract URLs from text
                text_content = page.extract_text() or ""
                urls = re.findall(r'https?://[^\s\)\]]+', text_content)
                links.extend(urls)
                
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
                                    
                    # 🔥 FINAL RULE - BOQ
                    elif (
                        not boq_link
                        and "mkp.gem.gov.in/uploaded_documents" in u
                        and "boqlineitemsdocument" in u
                        and u.endswith(".csv")
                    ):
                        boq_link = uri
                                    
                    # 🔥 FINAL RULE - ATC FILE
                    elif (
                        not atc_link
                        and "fulfilment.gem.gov.in" in u
                    ):
                        atc_link = uri
                        
            # PASS-2: ATC text fallback (only if no link found)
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
                        
            if not atc_link:
                for page in pdf.pages:
                    text = page.extract_text() or ""
                    lower = text.lower()
                    
                    # Start capturing when ATC heading is found
                    if "buyer added bid specific atc" in lower:
                        capture = True
                        continue
                    
                    if capture:
                        # stop if next section starts
                        if any(h in lower for h in STOP_HEADINGS):
                            break
                        
                        atc_text += text + "\n"
                        
            # FINAL assignment
            pdf_info["Specification Document"] = spec_link or ""
            pdf_info["BOQ Detail Document"] = boq_link or ""
                        
            if atc_link:
                pdf_info["Buyer Added Bid Specific ATC"] = atc_link
            else:
                pdf_info["Buyer Added Bid Specific ATC"] = clean_text(atc_text)
                        
            # Continue with other PDF processing...
            current_context = ""
            for page in pdf.pages:
                text_content = page.extract_text() or ""
                            
                # Extract new fields from text content
                # Look for "Primary Product Category"
                primary_category_match = re.search(r"Primary\s*Product\s*Category[^\w]*([^\n\r]+)", text_content, re.IGNORECASE)
                if primary_category_match and "GeM Primary Product Category" not in pdf_info:
                    pdf_info["GeM Primary Product Category"] = clean_text(primary_category_match.group(1))
                            
                # Look for "Relevant Categories selected for notification"
                relevant_categories_match = re.search(r"Relevant\s*Categories\s*selected\s*for\s*notification[^\w]*([^\n\r]+(?:\n[^\n\r]+)*?)(?=\n\s*[A-Z]|$)", text_content, re.IGNORECASE)
                if relevant_categories_match and "GeM Relevant Categories" not in pdf_info:
                    relevant_text = clean_text(relevant_categories_match.group(1))
                    # Split by semicolon or comma if multiple categories exist
                    categories = [cat.strip() for cat in re.split(r'[,;]', relevant_text) if cat.strip()]
                    pdf_info["GeM Relevant Categories"] = "; ".join(categories)
                            
                # Look for "GeMARPTS searched strings / Searched Strings used in GeMARPTS"
                search_keyword_match = re.search(r"(?:GeMARPTS\s*searched\s*strings|Searched\s*Strings\s*used\s*in\s*GeMARPTS)[^\w]*([^\n\r]+)", text_content, re.IGNORECASE)
                if search_keyword_match and "GeM Search Keyword" not in pdf_info:
                    pdf_info["GeM Search Keyword"] = clean_text(search_keyword_match.group(1))
                            
                # Extract additional new fields
                # Look for "BOQ Title"
                boq_title_match = re.search(r"BOQ\s*Title[^\w]*([^\n\r]+)", text_content, re.IGNORECASE)
                if boq_title_match and "BOQ Title" not in pdf_info:
                    pdf_info["BOQ Title"] = clean_text(boq_title_match.group(1))
                            
                # Look for "Searched Strings used in GeMARPTS"
                searched_strings_match = re.search(r"Searched\s*Strings\s*used\s*in\s*GeMARPTS[^\w]*([^\n\r]+)", text_content, re.IGNORECASE)
                if searched_strings_match and "Searched Strings used in GeMARPTS" not in pdf_info:
                    pdf_info["Searched Strings used in GeMARPTS"] = clean_text(searched_strings_match.group(1))
                            
                # Look for "Searched Result generated in GeMARPTS"
                searched_result_match = re.search(r"Searched\s*Result\s*generated\s*in\s*GeMARPTS[^\w]*([^\n\r]+)", text_content, re.IGNORECASE)
                if searched_result_match and "Searched Result generated in GeMARPTS" not in pdf_info:
                    pdf_info["Searched Result generated in GeMARPTS"] = clean_text(searched_result_match.group(1))
                            
                # Look for "Relevant Categories selected for notification" (additional match)
                relevant_categories_match2 = re.search(r"Relevant\s*Categories\s*selected\s*for\s*notification[^\w]*([^\n\r]+(?:\n[^\n\r]+)*?)(?=\n\s*[A-Z]|$)", text_content, re.IGNORECASE)
                if relevant_categories_match2 and "Relevant Categories selected for notification" not in pdf_info:
                    relevant_text2 = clean_text(relevant_categories_match2.group(1))
                    # Split by semicolon or comma if multiple categories exist
                    categories2 = [cat.strip() for cat in re.split(r'[,;]', relevant_text2) if cat.strip()]
                    pdf_info["Relevant Categories selected for notification"] = "; ".join(categories2)
                                            
                # Extract Bid End Date/Time using regex from PDF text (Golden Rule: only from PDF, not HTML)
                if "Bid End Date/Time" not in pdf_info:
                    # Look for various patterns of Bid End Date/Time in the text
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
                            break
                            
                if page.page_number == 1:
                    date_match = re.search(r"Dated:\s*(\d{2}-\d{2}-\d{4})", text_content, re.I)
                    if date_match and "Bid Start Date" not in pdf_info: pdf_info["Bid Start Date"] = date_match.group(1)
                            
                try:
                    tables = page.extract_tables()
                    for table in tables:
                        for row in table:
                            if not row or len(row) < 2: continue
                            k, v = clean_text(row[0]), clean_text(row[1])
                            if "EMD Detail" in k: current_context = "EMD"
                            elif "ePBG Detail" in k: current_context = "EPBG"
                            if "Advisory Bank" in k:
                                if current_context == "EMD": pdf_info["EMD Advisory bank"] = v
                                elif current_context == "EPBG": pdf_info["ePBG Advisory bank"] = v
                            for target in REQUIRED_COLUMNS:
                                # Skip Extension Count since it's calculated by the state machine, not from PDF
                                if target == "Extension Count":
                                    continue
                                # Only update if not already set (first value wins)
                                if target not in pdf_info:
                                    # Normalize both strings for comparison
                                    normalized_target = target.lower().replace(" ", "").replace(" ", "")
                                    normalized_k = k.lower().replace(" ", "").replace(" ", "")
                                                
                                    # Use normalized containment matching
                                    if normalized_target in normalized_k:
                                        pdf_info[target] = v
                except Exception as e:
                    # If table extraction fails, continue with text extraction only
                    print(f"Warning: Could not extract tables from page {page.page_number}: {str(e)}")
                    continue
        return pdf_info
    except Exception as e:
        print(f"PDF parse error: {e}")
        return {}


def extract_consignee_city_from_pdf(pdf):
    cities = []
    # Hum sirf un tables ko target karenge jo Consignee se shuru hoti hain
    target_headers = ["consignee", "reporting officer", "परेष्ती"]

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
                
                # 4. Get last meaningful word/phrase
                parts = clean.split()
                if not parts: continue
                
                # Agar last word 'CITY' ya 'RURAL' hai toh do word lo, nahi toh last word
                if parts[-1].lower() in ["city", "rural", "urban", "district"] and len(parts) > 1:
                    city = parts[-2] + " " + parts[-1]
                else:
                    city = parts[-1]
                
                if len(city) > 2:
                    cities.append(city.upper())

    final = list(dict.fromkeys(cities))
    return "; ".join(final) if final else "N/A"


def load_existing_excel_with_keywords():
    """Load existing Excel data including keywords sheet or return empty DataFrames"""
    if os.path.exists(EXCEL_PATH):
        try:
            all_bids = pd.read_excel(EXCEL_PATH, sheet_name="ALL_BIDS")
            relevant_bids = pd.read_excel(EXCEL_PATH, sheet_name="RELEVANT_BIDS")
            master_data = pd.read_excel(EXCEL_PATH, sheet_name="MASTER_DATA_PDF")
            
            # Try to read keywords sheet, return empty if it doesn't exist
            try:
                keywords_df = pd.read_excel(EXCEL_PATH, sheet_name="KEYWORDS")
            except:
                keywords_df = pd.DataFrame(columns=["keywords"])
            
            return all_bids, relevant_bids, master_data, keywords_df
        except:
            pass
    return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(columns=["keywords"])


def load_existing_excel():
    """Load existing Excel data or return empty DataFrames"""
    if os.path.exists(EXCEL_PATH):
        try:
            all_bids = pd.read_excel(EXCEL_PATH, sheet_name="ALL_BIDS")
            relevant_bids = pd.read_excel(EXCEL_PATH, sheet_name="RELEVANT_BIDS")
            master_data = pd.read_excel(EXCEL_PATH, sheet_name="MASTER_DATA_PDF")
            return all_bids, relevant_bids, master_data
        except:
            pass
    return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()


# Load state_city_map for consignee city fallback
import json
state_city_map = {}
try:
    with open(os.path.join(os.path.dirname(__file__), "..", "data", "state_city_map.json"), "r", encoding="utf-8") as f:
        state_city_map = json.load(f)
except Exception as e:
    print(f"Warning: Could not load state_city_map.json: {e}")

def lock_master_end_date(df_master):
    """Lock End Date for Extended bids in MASTER_DATA_PDF - HTML source only"""
    for idx, row in df_master.iterrows():
        if row.get("Bid Status") == "Extended":
            html_end = str(row.get("End Date", "")).strip()  # HTML End Date only
            if html_end and html_end.upper() != "N/A":
                df_master.at[idx, "End Date"] = html_end
    return df_master

def apply_consignee_city_fallback(df):
    """Apply fallback logic to use Office Name when Consignee City is invalid"""
    if df.empty or 'Consignee City' not in df.columns or 'Office Name' not in df.columns:
        return df
    
    # Get all valid cities from state_city_map
    all_valid_cities = set()
    for cities in state_city_map.values():
        all_valid_cities.update([city.upper().strip() for city in cities if city])
    
    # Define invalid/placeholder values that should trigger fallback
    invalid_values = {'N/A', 'NA', 'NAN', 'HOLIDAYS', 'HOLIDAY', 'OFFICE', 'OFFICE CLOSED', 
                      'CLOSED', 'TEMPORARY CLOSED', 'NOT SPECIFIED', 'NOT AVAILABLE', 
                      'NOT APPLICABLE', 'NOT MENTIONED', 'BLANK', 'NULL', 'NIL', 'NOT PROVIDED', 
                      'TBD', 'TO BE DECIDED', 'TO BE ANNOUNCED', 'UNSPECIFIED', 'UNKNOWN', 
                      'PENDING', 'TBA', 'TO BE DETERMINED', 'NONE', 'NOT KNOWN', 'NOT STATED', 
                      'NOT REPORTED', 'NOT DISCLOSED', 'NOT REVEALED', 'NOT MENTIONED', 
                      'NOT LISTED', 'NOT INCLUDED', 'NOT SPECIFIED', 'NOT DESIGNATED', 
                      'NOT IDENTIFIED', 'NOT DECLARED', 'NOT RECORDED', 'NOT FILLED', 
                      'NOT UPDATED', 'NOT CONFIRMED', 'NOT FINALIZED', 'NOT FIXED', 
                      'NOT SET', 'NOT ASSIGNED', 'NOT ALLOCATED', 'NOT SELECTED', 
                      'NOT CHOSEN', 'NOT PICKED', 'NOT OPTED', 'NOT TAKEN', 'NOT ACCEPTED', 
                      'NOT RECEIVED', 'NOT OBTAINED', 'NOT ACQUIRED', 'NOT GOTTEN', 
                      'NOT ATTAINED', 'NOT ACHIEVED', 'NOT REACHED', 'NOT MET', 'NOT SATISFIED', 
                      'NOT COMPLETED', 'NOT FINISHED', 'NOT DONE', 'NOT PERFORMED', 
                      'NOT EXECUTED', 'NOT CARRIED OUT', 'NOT CONDUCTED', 'NOT IMPLEMENTED', 
                      'NOT REALIZED', 'NOT ACCOMPLISHED', 'NOT FULFILLED', 'NOT EXECUTED', 
                      'NOT CARRIED THROUGH', 'NOT ACHIEVED', 'NOT REALISED', 'NOT DELIVERED', 
                      'NOT PRODUCED', 'NOT GENERATED', 'NOT CREATED', 'NOT FORMED', 
                      'NOT ESTABLISHED', 'NOT INSTITUTED', 'NOT INITIATED', 'NOT STARTED', 
                      'NOT COMMENCED', 'NOT BEGUN', 'NOT LAUNCHED', 'NOT INTRODUCED', 
                      'NOT PRESENTED', 'NOT SUBMITTED', 'NOT FILED', 'NOT LODGED', 
                      'NOT REGISTERED', 'NOT RECORDED', 'NOT DOCUMENTED', 'NOT LOGGED', 
                      'NOT NOTED', 'NOT REMEMBERED', 'NOT KEPT', 'NOT STORED', 'NOT SAVED', 
                      'NOT RETAINED', 'NOT PRESERVED', 'NOT MAINTAINED', 'NOT KEPT', 
                      'NOT HELD', 'NOT POSSESSED', 'NOT OWNED', 'NOT CONTROLLED', 
                      'NOT MANAGED', 'NOT HANDLED', 'NOT DEALT WITH', 'NOT TREATED', 
                      'NOT PROCESSED', 'NOT WORKED ON', 'NOT DEALT', 'NOT HANDLED', 
                      'NOT ADDRESSED', 'NOT RESOLVED', 'NOT SOLVED', 'NOT ANSWERED', 
                      'NOT REPLIED TO', 'NOT RESPONDED TO', 'NOT ACKNOWLEDGED', 
                      'NOT RECOGNIZED', 'NOT ACCEPTED', 'NOT ADMITTED', 'NOT ALLOWED', 
                      'NOT PERMITTED', 'NOT AUTHORIZED', 'NOT APPROVED', 'NOT SANCTIONED', 
                      'NOT ENDORSED', 'NOT SUPPORTED', 'NOT BACKED', 'NOT FAVORED', 
                      'NOT PROMOTED', 'NOT ENCOURAGED', 'NOT FOSTERED', 'NOT NURTURED', 
                      'NOT DEVELOPED', 'NOT ENHANCED', 'NOT IMPROVED', 'NOT UPGRADED', 
                      'NOT MODIFIED', 'NOT CHANGED', 'NOT ALTERED', 'NOT ADAPTED', 
                      'NOT CONVERTED', 'NOT TRANSFORMED', 'NOT REVISED', 'NOT UPDATED', 
                      'NOT CORRECTED', 'NOT FIXED', 'NOT REPAIRED', 'NOT RESTORED', 
                      'NOT RECOVERED', 'NOT RETRIEVED', 'NOT FETCHED', 'NOT OBTAINED', 
                      'NOT ACQUIRED', 'NOT GAINED', 'NOT SECURED', 'NOT OBTAINED', 
                      'NOT ACHIEVED', 'NOT EARNED', 'NOT WON', 'NOT GAINED', 'NOT ACQUIRED', 
                      'NOT OBTAINED', 'NOT RECEIVED', 'NOT GOTTEN', 'NOT TAKEN', 'NOT HAD', 
                      'NOT GOT', 'NOT ACQUIRED', 'NOT GAINED', 'NOT OBTAINED', 'NOT RECEIVED'}
    
    for idx, row in df.iterrows():
        consignee_city = str(row.get('Consignee City', '')).upper().strip() if pd.notna(row.get('Consignee City', '')) else ''
        office_name = str(row.get('Office Name', '')).upper().strip() if pd.notna(row.get('Office Name', '')) else ''
        
        # Check if consignee city is invalid (either in invalid_values set or not in valid cities list)
        if (consignee_city in invalid_values or 
            (consignee_city and consignee_city not in all_valid_cities and 
             len(consignee_city) > 2 and not consignee_city.isdigit())):  # Reasonable length check
            
            # Try to find if office name is a valid city
            if office_name and office_name in all_valid_cities:
                # Use office name as consignee city
                df.at[idx, 'Consignee City'] = office_name
            elif office_name and len(office_name) > 2 and not office_name.isdigit():
                # Check if office name contains a valid city as substring
                for valid_city in all_valid_cities:
                    if valid_city in office_name or office_name in valid_city:
                        df.at[idx, 'Consignee City'] = valid_city
                        break
    
    return df

def get_all_keywords_from_excel():
    """Get all unique keywords from the KEYWORDS sheet"""
    if os.path.exists(EXCEL_PATH):
        try:
            keywords_df = pd.read_excel(EXCEL_PATH, sheet_name="KEYWORDS")
            if not keywords_df.empty and "keywords" in keywords_df.columns:
                # Return unique keywords, removing any NaN values
                unique_keywords = keywords_df["keywords"].dropna().unique()
                return [kw.lower().strip() for kw in unique_keywords if str(kw).strip() != '']
        except:
            pass
    return []


def save_keywords_to_excel(keywords_list):
    """Save keywords to KEYWORDS sheet in Excel file"""
    os.makedirs(os.path.dirname(EXCEL_PATH), exist_ok=True)
    
    # Load existing data
    all_bids, relevant_bids, master_data, existing_keywords_df = load_existing_excel_with_keywords()
    
    # Get existing keywords to combine with new ones
    existing_keywords = []
    if not existing_keywords_df.empty and "keywords" in existing_keywords_df.columns:
        existing_keywords = existing_keywords_df["keywords"].dropna().tolist()
        # Convert to lowercase and strip for comparison
        existing_keywords = [str(kw).lower().strip() for kw in existing_keywords]
    
    # Combine existing and new keywords, removing duplicates while preserving order
    combined_keywords = []
    seen = set()
    
    # Add existing keywords first
    for kw in existing_keywords:
        if kw not in seen and kw.strip() != '':
            combined_keywords.append(kw)
            seen.add(kw)
    
    # Add new keywords that aren't already in the list
    for kw in keywords_list:
        kw_clean = str(kw).lower().strip()
        if kw_clean not in seen and kw_clean.strip() != '':
            combined_keywords.append(kw_clean)
            seen.add(kw_clean)
    
    # Create new keywords DataFrame
    new_keywords_df = pd.DataFrame({"keywords": combined_keywords})
    
    # Create Excel writer and save all sheets
    with pd.ExcelWriter(EXCEL_PATH, engine="openpyxl") as writer:
        all_bids.to_excel(writer, sheet_name="ALL_BIDS", index=False)
        relevant_bids.to_excel(writer, sheet_name="RELEVANT_BIDS", index=False)
        master_data.to_excel(writer, sheet_name="MASTER_DATA_PDF", index=False)
        new_keywords_df.to_excel(writer, sheet_name="KEYWORDS", index=False)

def save_all_data_to_excel(df_all, df_relevant, df_master, keywords_df=None):
    """Save all processed data to Excel file"""
    os.makedirs(os.path.dirname(EXCEL_PATH), exist_ok=True)
    
    # Define the required column order for each sheet
    master_columns_order = [
        "Bid No", "Keyword", "Score", "Why Relevant", "End Date", "Document Link", "Bid Start Date", "Bid End Date/Time", "Bid Opening Date/Time",
        "EMD Amount", "ePBG Percentage", "Bid Offer Validity (From End Date)", "Ministry/State Name", "Department Name",
        "Organisation Name", "Office Name", "Total Quantity", "GeM Primary Product Category", "BOQ Title",
        "Searched Strings used in GeMARPTS", "Searched Result generated in GeMARPTS", "Relevant Categories selected for notification",
        "Item Category", "Minimum Average Annual Turnover of the bidder (For 3 Years)", "OEM Average Turnover (Last 3 Years)",
        "Years of Past Experience Required for same/similar service", "MSE Relaxation for Years of Experience and Turnover",
        "Startup Relaxation for Years Of Experience", "Document required from seller",
        "Do you want to show documents uploaded by bidders to all bidders participated in bid?",
        "Minimum number of bids required to disable automatic bid extension", "Number of Auto Extension count", "Bid to RA enabled",
        "RA Qualification Rule", "Type of Bid", "Time allowed for Technical Clarifications during technical evaluation",
        "Inspection Required", "Estimated Bid Value", "Payment Timelines", "Duration of EPBG", "Eligible Seller Types",
        "Seller Restriction Reason", "Seller Type Confidence", "Consignee City",
        "Specification Document", "BOQ Detail Document", "Buyer Added Bid Specific ATC",
        "Bid Status", "Extension Count", "Verification Status", "Last Seen Date"
    ]
    
    all_bids_columns_order = [
        "Bid No", "Keyword", "Score", "Why Relevant", "End Date", "Document Link", "Bid Start Date", "Bid End Date/Time", "Bid Opening Date/Time",
        "EMD Amount", "ePBG Percentage", "Bid Offer Validity (From End Date)", "Ministry/State Name", "Department Name",
        "Organisation Name", "Office Name", "Total Quantity", "GeM Primary Product Category", "BOQ Title",
        "Searched Strings used in GeMARPTS", "Searched Result generated in GeMARPTS", "Relevant Categories selected for notification",
        "Item Category", "Minimum Average Annual Turnover of the bidder (For 3 Years)", "OEM Average Turnover (Last 3 Years)",
        "Years of Past Experience Required for same/similar service", "MSE Relaxation for Years of Experience and Turnover",
        "Startup Relaxation for Years Of Experience", "Document required from seller",
        "Do you want to show documents uploaded by bidders to all bidders participated in bid?",
        "Minimum number of bids required to disable automatic bid extension", "Number of Auto Extension count", "Bid to RA enabled",
        "RA Qualification Rule", "Type of Bid", "Time allowed for Technical Clarifications during technical evaluation",
        "Inspection Required", "Estimated Bid Value", "Payment Timelines", "Duration of EPBG", "Eligible Seller Types",
        "Seller Restriction Reason", "Seller Type Confidence", "Consignee City",
        "Specification Document", "BOQ Detail Document", "Buyer Added Bid Specific ATC",
        "Bid Status", "Extension Count", "Last Seen Date"
    ]
    
    relevant_bids_columns_order = [
        "Bid No", "Keyword", "Score", "Why Relevant", "End Date", "Document Link", "Bid Start Date", "Bid End Date/Time", "Bid Opening Date/Time",
        "EMD Amount", "ePBG Percentage", "Bid Offer Validity (From End Date)", "Ministry/State Name", "Department Name",
        "Organisation Name", "Office Name", "Total Quantity", "GeM Primary Product Category", "BOQ Title",
        "Searched Strings used in GeMARPTS", "Searched Result generated in GeMARPTS", "Relevant Categories selected for notification",
        "Item Category", "Minimum Average Annual Turnover of the bidder (For 3 Years)", "OEM Average Turnover (Last 3 Years)",
        "Years of Past Experience Required for same/similar service", "MSE Relaxation for Years of Experience and Turnover",
        "Startup Relaxation for Years Of Experience", "Document required from seller",
        "Do you want to show documents uploaded by bidders to all bidders participated in bid?",
        "Minimum number of bids required to disable automatic bid extension", "Number of Auto Extension count", "Bid to RA enabled",
        "RA Qualification Rule", "Type of Bid", "Time allowed for Technical Clarifications during technical evaluation",
        "Inspection Required", "Estimated Bid Value", "Payment Timelines", "Duration of EPBG", "Eligible Seller Types",
        "Seller Restriction Reason", "Seller Type Confidence", "Consignee City",
        "Specification Document", "BOQ Detail Document", "Buyer Added Bid Specific ATC",
        "Bid Status", "Extension Count", "Last Seen Date"
    ]
    
    # Reorder columns for each DataFrame if they exist in the data
    def reorder_columns(df, column_order):
        existing_cols = [col for col in column_order if col in df.columns]
        remaining_cols = [col for col in df.columns if col not in column_order]
        return df[existing_cols + remaining_cols]
    
    # Reorder columns for each sheet
    if not df_master.empty:
        df_master = reorder_columns(df_master, master_columns_order)
    if not df_all.empty:
        df_all = reorder_columns(df_all, all_bids_columns_order)
    if not df_relevant.empty:
        df_relevant = reorder_columns(df_relevant, relevant_bids_columns_order)
    
    # Create Excel writer and save all sheets
    with pd.ExcelWriter(EXCEL_PATH, engine="openpyxl") as writer:
        df_all.to_excel(writer, sheet_name="ALL_BIDS", index=False)
        df_relevant.to_excel(writer, sheet_name="RELEVANT_BIDS", index=False)
        df_master.to_excel(writer, sheet_name="MASTER_DATA_PDF", index=False)
        
        # Save keywords sheet (preserve existing keywords)
        if keywords_df is not None:
            # Use the keywords DataFrame passed to the function
            keywords_to_save = keywords_df
        else:
            # Load keywords from the existing file
            try:
                keywords_to_save = pd.read_excel(EXCEL_PATH, sheet_name="KEYWORDS")
            except Exception as e:
                print(f"Warning: Could not load existing keywords: {e}")
                keywords_to_save = pd.DataFrame({"keywords": []})
        
        keywords_to_save.to_excel(writer, sheet_name="KEYWORDS", index=False)

def remove_expired_bids(df):
    """Remove bids where End Date < today"""
    if df.empty or 'End Date' not in df.columns:
        return df
    
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    valid_rows = []
    
    for idx, row in df.iterrows():
        try:
            end_str = str(row['End Date']).replace("/", "-")
            if end_str and end_str != 'N/A':
                # Handle both date formats: DD-MM-YYYY and DD-MM-YYYY HH:MM:SS
                try:
                    end_dt = datetime.strptime(end_str, "%d-%m-%Y %H:%M:%S")
                except ValueError:
                    end_dt = datetime.strptime(end_str.split()[0], "%d-%m-%Y")
                
                if end_dt >= today:
                    valid_rows.append(row)
            else:
                valid_rows.append(row)  # Keep if no valid date
        except Exception as e:
            print(f"Warning: Could not parse End Date '{row.get('End Date', '')}': {e}")
            valid_rows.append(row)  # Keep if parsing fails
    
    return pd.DataFrame(valid_rows) if valid_rows else pd.DataFrame()


def run_scan(keywords: List[str], max_pages: int, use_previous_keywords: bool = False):
    """Background scanning task"""
    global scan_state
    
    try:
        from playwright.sync_api import sync_playwright
        
        # Process keywords based on use_previous_keywords flag
        processed_keywords = []
        
        # Get existing keywords from Excel if use_previous_keywords is True
        if use_previous_keywords:
            existing_keywords = get_all_keywords_from_excel()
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
        
        # Save updated keywords to Excel
        save_keywords_to_excel(processed_keywords)
        
        # Load ALL keywords from Excel for comprehensive matching
        all_keywords = get_all_keywords_from_excel()
        
        # Use processed keywords for scanning (for loop)
        keywords = processed_keywords
        
        TODAY = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        OPEN_THRESHOLD = 20  # Minimum score to be considered relevant (at least 1 keyword match)
        all_bids_list = []
        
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
                        
                        date_match = re.search(r"End Date:\s*(\d{2}[-/]\d{2}[-/]\d{4})", text)
                        if date_match:
                            date_str = date_match.group(1).replace("/", "-")
                            try:
                                end_dt = datetime.strptime(date_str, "%d-%m-%Y")
                                if end_dt < TODAY:
                                    continue
                            except Exception as e:
                                print(f"Warning: Could not parse date '{date_str}': {e}")
                                pass
                        else:
                            date_str = "N/A"
                        
                        bid_match = re.search(r"(GEM/\d+/B/\d+)", text)
                        if not bid_match:
                            # Try alternative pattern
                            bid_match = re.search(r"(GEM/\d+/[BR]/\d+)", text)
                            if not bid_match:
                                continue
                        
                        # Extract additional fields from HTML
                        item = ""
                        quantity = ""
                        ministry = ""
                        department = ""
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
                        
                        # Extract ministry and department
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
                                        if len(dept_lines) >= 2:
                                            break
                                if len(dept_lines) >= 2:
                                    ministry = dept_lines[0].replace('Department Name And Address:', '').strip()
                                    department = dept_lines[1].strip()
                                elif len(dept_lines) == 1:
                                    ministry = dept_lines[0].replace('Department Name And Address:', '').strip()
                        except:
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
                                                if len(lines) >= 2:
                                                    ministry = lines[0].strip()
                                                    department = lines[1].strip()
                                        except:
                                            # Fallback: try to extract from the full card text
                                            try:
                                                dept_start = text.find("Department Name And Address:")
                                                if dept_start != -1:
                                                    dept_part = text[dept_start:]
                                                    lines = [line.strip() for line in dept_part.split('\n') if 'Department Name And Address:' not in line and line.strip()]
                                                    if len(lines) >= 2:
                                                        ministry = lines[0].strip()
                                                        department = lines[1].strip()
                                            except:
                                                pass
                                    else:
                                        lines = parent_div.inner_text().split('\n')
                                        # Filter out empty lines
                                        lines = [line.strip() for line in lines if line.strip()]
                                        if len(lines) >= 2:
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
                        
                        # Extract end date/time
                        end_el = card.query_selector("span.end_date")
                        if end_el:
                            end_dt_full = end_el.inner_text().strip()
                        else:
                            # Try to find end date in the text
                            try:
                                end_date_match = re.search(r'End Date:[\s\S]*?([\d]{2}-[\d]{2}-[\d]{4}[\s\d:AMP]+)', text)
                                if end_date_match:
                                    end_dt_full = end_date_match.group(1).strip()
                            except:
                                pass
                        
                        link_el = card.query_selector("p.bid_no a")
                        raw_url = link_el.get_attribute("href") if link_el else ""
                        
                        # Find ALL matching keywords in the bid text
                        matched_keywords = []
                        for keyword in all_keywords:
                            if keyword.lower() in text.lower():
                                matched_keywords.append(keyword)
                        
                        # Calculate score based on number of matching keywords (20 points per keyword)
                        score = len(matched_keywords) * 20 if matched_keywords else 10
                        
                        # Set Why Relevant to matched keywords or search result
                        why_relevant = ",".join(matched_keywords) if matched_keywords else "Search Result"
                        
                        all_bids_list.append({
                            "Keyword": kw,
                            "Bid No": bid_match.group(1),
                            "Score": score,
                            "Why Relevant": why_relevant,
                            "Document Link": fix_gem_url(raw_url),
                            "End Date": date_str,
                            "Item Category": item,
                            "Total Quantity": quantity,
                            "Ministry/State Name": ministry,
                            "Department Name": department,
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
            
            # Load existing data
            with scan_lock:
                scan_state["progress"] = "Merging with existing data..."
            
            existing_all, existing_relevant, existing_master = load_existing_excel()
            
            # Create new DataFrames
            df_new = pd.DataFrame(all_bids_list)
            
            if not df_new.empty:
                # Add extension tracking columns to new bids
                df_new['Bid Status'] = ''
                df_new['Extension Count'] = 0
                df_new['Verification Status'] = 'Verified'  # New bids are verified
                df_new['Last Seen Date'] = TODAY.strftime('%d-%m-%Y')
                
                # Apply first scan logic to new bids
                for idx, row in df_new.iterrows():
                    bid_end_date_time = row.get('Bid End Date/Time', '')
                    end_date = row.get('End Date', '')
                    
                    # Apply state machine for first scan
                    new_status, new_extension_count = update_bid_extension_state(
                        original_end_date=bid_end_date_time,
                        prev_end_date='',  # No previous end date for first scan
                        new_end_date=end_date,
                        prev_status='New',
                        prev_extension_count=0,
                        bid_found_in_scan=True
                    )
                    
                    df_new.at[idx, 'Bid Status'] = new_status
                    df_new.at[idx, 'Extension Count'] = new_extension_count
                
                # Merge with existing (append only new bids)
                if not existing_all.empty:
                    # Add extension tracking columns to existing data if they don't exist
                    for col in ['Bid Status', 'Extension Count', 'Verification Status', 'Last Seen Date']:
                        if col not in existing_all.columns:
                            existing_all[col] = ''
                    
                    # Process existing bids for extension tracking
                    for idx, row in existing_all.iterrows():
                        bid_no = row['Bid No']
                        
                        # Get the existing bid's original and current end dates
                        existing_bid_end_date_time = row.get('Bid End Date/Time', '')
                        existing_end_date = row.get('End Date', '')
                        
                        # Get the existing extension count and auto extension limit
                        current_extension_count = int(row.get('Extension Count', 0) or 0)
                        auto_extension_count = int(row.get('Number of Auto Extension count', 0) or 0)
                        
                        # Find if this bid exists in new data
                        new_bid_row = df_new[df_new['Bid No'] == bid_no]
                        bid_found_in_scan = not new_bid_row.empty
                        
                        # 🔥 CRITICAL FIX: End Date must ONLY come from HTML, never from PDF
                        # Do NOT update End Date with PDF Bid End Date/Time
                        # End Date is HTML-sourced and should never be overwritten by PDF data
                        pass  # Intentionally do nothing - preserve HTML End Date
                        
                        # Use the final extension state machine function
                        new_end_date = new_bid_row.iloc[0]['End Date'] if bid_found_in_scan else ''
                        prev_status = row.get('Bid Status', 'New')
                        prev_extension_count = int(row.get('Extension Count', 0)) if pd.notna(row.get('Extension Count', 0)) and str(row.get('Extension Count', 0)).strip() != '' and str(row.get('Extension Count', 0)) != 'nan' else 0
                        
                        new_status, new_extension_count = update_bid_extension_state(
                            original_end_date=existing_bid_end_date_time,  # Original from PDF
                            prev_end_date=existing_end_date,
                            new_end_date=new_end_date,
                            prev_status=prev_status,
                            prev_extension_count=prev_extension_count,
                            bid_found_in_scan=bid_found_in_scan
                        )
                        
                        # Update the bid status and extension count
                        existing_all.at[idx, 'Bid Status'] = new_status
                        existing_all.at[idx, 'Extension Count'] = new_extension_count
                                                
                        # If the bid was extended (extension count increased OR status is Extended), update the End Date field
                        if bid_found_in_scan and new_end_date:
                            try:
                                # Parse both dates to compare
                                def parse_date(d):
                                    if pd.isna(d) or d == '' or str(d).upper() == 'N/A':
                                        return None
                                    try:
                                        # Handle datetime format (DD-MM-YYYY HH:MM:SS)
                                        if ' ' in str(d) and ':' in str(d):
                                            return datetime.strptime(str(d), '%d-%m-%Y %H:%M:%S')
                                        else:
                                            return datetime.strptime(str(d), '%d-%m-%Y')
                                    except ValueError:
                                        try:
                                            return datetime.strptime(str(d).split()[0], '%d-%m-%Y')
                                        except ValueError:
                                            return None
                                                        
                                new_dt = parse_date(new_end_date)
                                existing_dt = parse_date(existing_end_date)
                                                        
                                # Update if new date is later than existing date (extension)
                                # OR if dates are equal but extension count increased (extension occurred but date didn't change in HTML)
                                # OR if extension count increased but status became 'Extended' (bid was extended)
                                if new_dt and existing_dt:
                                    if new_dt > existing_dt:
                                        # New date is later - definitely an extension
                                        existing_all.at[idx, 'End Date'] = new_end_date
                                    elif new_dt == existing_dt and new_extension_count > prev_extension_count:
                                        # Dates are equal but extension count increased - update anyway
                                        existing_all.at[idx, 'End Date'] = new_end_date
                                elif new_extension_count > prev_extension_count:
                                    # Extension count increased even if dates are not available - update the date
                                    existing_all.at[idx, 'End Date'] = new_end_date
                                elif new_status == 'Extended' and new_extension_count > 0:
                                    # Status is Extended and extension count > 0, ensure End Date is updated
                                    existing_all.at[idx, 'End Date'] = new_end_date
                                elif new_status == 'Extended' and new_extension_count > prev_extension_count:
                                    # Status became Extended and extension count increased - update the date
                                    existing_all.at[idx, 'End Date'] = new_end_date
                            except Exception as e:
                                # If parsing fails, still update the date as the state machine indicated an extension
                                existing_all.at[idx, 'End Date'] = new_end_date
                                                
                        # Rule 7: STATUS NEVER REVERTS - once Extended, never becomes New again
                        # This is handled by the logic above
                                                
                        # Update Verification Status based on current date and end date (per requirements)
                        try:
                            end_date_str = str(row.get('End Date', ''))
                            if end_date_str and end_date_str != 'N/A':
                                end_dt = datetime.strptime(end_date_str, '%d-%m-%Y')
                                if TODAY <= end_dt:
                                    existing_all.at[idx, 'Verification Status'] = 'Verified'
                                else:
                                    # Today > End Date AND no new scan has updated End Date yet
                                    existing_all.at[idx, 'Verification Status'] = 'Pending Verification'
                            else:
                                existing_all.at[idx, 'Verification Status'] = 'Verified'
                        except:
                            existing_all.at[idx, 'Verification Status'] = 'Verified'
                        
                        # Verification Status: whenever a scan runs, all processed bids must be set to "Verified"
                        # This is handled by the fact that new bids get processed with Verified status
                        
                        # Always update Last Seen Date
                        existing_all.at[idx, 'Last Seen Date'] = TODAY.strftime('%d-%m-%Y')
                    
                    # Filter out new bids from df_new that already exist in existing_all
                    df_new = df_new[~df_new['Bid No'].isin(existing_all['Bid No'].tolist())]
                    df_all = pd.concat([existing_all, df_new], ignore_index=True)
                else:
                    df_all = df_new
                
                # Remove duplicates and expired bids
                # Remove duplicates based on Bid No, keeping the most recent data based on Last Seen Date
                def last_non_empty(series):
                    s = series.dropna()
                    s = s[s.astype(str).str.strip() != ""]
                    
                    if series.name == "End Date":
                        # prefer latest datetime
                        def parse(d):
                            try:
                                if ':' in str(d):
                                    return datetime.strptime(str(d), "%d-%m-%Y %H:%M:%S")
                                return datetime.strptime(str(d), "%d-%m-%Y")
                            except:
                                return datetime.min
                        
                        # Sort by date, latest wins
                        s = sorted(s, key=parse, reverse=True)
                        return s[0] if s else ""
                    
                    return s.iloc[-1] if not s.empty else ""
                
                df_all = (
                    df_all
                    .sort_values("Last Seen Date")
                    .groupby("Bid No", as_index=False)
                    .agg(last_non_empty)
                )
                df_all = remove_expired_bids(df_all)
                
                # Ensure extension tracking columns exist for all bids
                if not df_all.empty:
                    # Create columns if they don't exist
                    if 'Bid Status' not in df_all.columns:
                        df_all['Bid Status'] = ''
                    if 'Extension Count' not in df_all.columns:
                        df_all['Extension Count'] = 0
                    if 'Verification Status' not in df_all.columns:
                        df_all['Verification Status'] = 'Verified'
                    if 'Last Seen Date' not in df_all.columns:
                        df_all['Last Seen Date'] = TODAY.strftime('%d-%m-%Y')
                
                # Add seller eligibility mapping to all bids
                if not df_all.empty:
                    # Create columns if they don't exist
                    if 'Eligible Seller Types' not in df_all.columns:
                        df_all['Eligible Seller Types'] = ''
                    if 'Seller Restriction Reason' not in df_all.columns:
                        df_all['Seller Restriction Reason'] = ''
                    if 'Seller Type Confidence' not in df_all.columns:
                        df_all['Seller Type Confidence'] = ''
                    
                    # Apply seller eligibility mapping to each row
                    for idx, row in df_all.iterrows():
                        eligible_types, restriction_reason, confidence = determine_seller_eligibility(row)
                        df_all.at[idx, 'Eligible Seller Types'] = eligible_types
                        df_all.at[idx, 'Seller Restriction Reason'] = restriction_reason
                        df_all.at[idx, 'Seller Type Confidence'] = confidence
                
                # Filter relevant bids
                df_relevant = df_all[df_all["Score"] >= OPEN_THRESHOLD].copy()
                
                # Apply extension tracking logic to relevant bids (same as all bids)
                if not df_relevant.empty and not existing_relevant.empty:
                    # Add extension tracking columns to existing relevant data if they don't exist
                    for col in ['Bid Status', 'Extension Count', 'Verification Status', 'Last Seen Date']:
                        if col not in existing_relevant.columns:
                            existing_relevant[col] = ''
                    
                    # Process existing relevant bids for extension tracking
                    for idx, row in existing_relevant.iterrows():
                        bid_no = row['Bid No']
                        
                        # Get the existing bid's original and current end dates
                        existing_bid_end_date_time = row.get('Bid End Date/Time', '')
                        existing_end_date = row.get('End Date', '')
                        
                        # Get the existing extension count and auto extension limit
                        current_extension_count = int(row.get('Extension Count', 0)) if pd.notna(row.get('Extension Count', 0)) and str(row.get('Extension Count', 0)).strip() != '' and str(row.get('Extension Count', 0)) != 'nan' else 0
                        auto_extension_count = int(row.get('Number of Auto Extension count', 0)) if pd.notna(row.get('Number of Auto Extension count', 0)) and str(row.get('Number of Auto Extension count', 0)).strip() != '' and str(row.get('Number of Auto Extension count', 0)) != 'nan' else 0
                        
                        # Find if this bid exists in new relevant data
                        new_relevant_row = df_relevant[df_relevant['Bid No'] == bid_no]
                        bid_found_in_scan = not new_relevant_row.empty
                        
                        # 🔥 CRITICAL FIX: End Date must ONLY come from HTML, never from PDF
                        # Do NOT update End Date with PDF Bid End Date/Time
                        # End Date is HTML-sourced and should never be overwritten by PDF data
                        pass  # Intentionally do nothing - preserve HTML End Date
                        
                        # Use the final extension state machine function
                        new_end_date = new_relevant_row.iloc[0]['End Date'] if bid_found_in_scan else ''
                        prev_status = row.get('Bid Status', 'New')
                        prev_extension_count = int(row.get('Extension Count', 0)) if pd.notna(row.get('Extension Count', 0)) and str(row.get('Extension Count', 0)).strip() != '' and str(row.get('Extension Count', 0)) != 'nan' else 0
                        
                        new_status, new_extension_count = update_bid_extension_state(
                            original_end_date=existing_bid_end_date_time,  # Original from PDF
                            prev_end_date=existing_end_date,
                            new_end_date=new_end_date,
                            prev_status=prev_status,
                            prev_extension_count=prev_extension_count,
                            bid_found_in_scan=bid_found_in_scan
                        )
                        
                        # Update the bid status and extension count
                        existing_relevant.at[idx, 'Bid Status'] = new_status
                        existing_relevant.at[idx, 'Extension Count'] = new_extension_count
                        
                        # If the bid was extended (extension count increased OR status is Extended), update the End Date field
                        if bid_found_in_scan and new_end_date:
                            try:
                                # Parse both dates to compare
                                def parse_date(d):
                                    if pd.isna(d) or d == '' or str(d).upper() == 'N/A':
                                        return None
                                    try:
                                        # Handle datetime format (DD-MM-YYYY HH:MM:SS)
                                        if ' ' in str(d) and ':' in str(d):
                                            return datetime.strptime(str(d), '%d-%m-%Y %H:%M:%S')
                                        else:
                                            return datetime.strptime(str(d), '%d-%m-%Y')
                                    except ValueError:
                                        try:
                                            return datetime.strptime(str(d).split()[0], '%d-%m-%Y')
                                        except ValueError:
                                            return None
                                
                                new_dt = parse_date(new_end_date)
                                existing_dt = parse_date(existing_end_date)
                                
                                # Update if new date is later than existing date (extension)
                                # OR if dates are equal but extension count increased (extension occurred but date didn't change in HTML)
                                # OR if extension count increased but status became 'Extended' (bid was extended)
                                if new_dt and existing_dt:
                                    if new_dt > existing_dt:
                                        # New date is later - definitely an extension
                                        existing_relevant.at[idx, 'End Date'] = new_end_date
                                    elif new_dt == existing_dt and new_extension_count > prev_extension_count:
                                        # Dates are equal but extension count increased - update anyway
                                        existing_relevant.at[idx, 'End Date'] = new_end_date
                                elif new_extension_count > prev_extension_count:
                                    # Extension count increased even if dates are not available - update the date
                                    existing_relevant.at[idx, 'End Date'] = new_end_date
                                elif new_status == 'Extended' and new_extension_count > 0:
                                    # Status is Extended and extension count > 0, ensure End Date is updated
                                    existing_relevant.at[idx, 'End Date'] = new_end_date
                                elif new_status == 'Extended' and new_extension_count > prev_extension_count:
                                    # Status became Extended and extension count increased - update the date
                                    existing_relevant.at[idx, 'End Date'] = new_end_date
                            except Exception as e:
                                # If parsing fails, still update the date as the state machine indicated an extension
                                existing_relevant.at[idx, 'End Date'] = new_end_date
                    
                    # Filter out new relevant bids from df_relevant that already exist in existing_relevant
                    df_relevant = df_relevant[~df_relevant['Bid No'].isin(existing_relevant['Bid No'].tolist())]
                    df_relevant = pd.concat([existing_relevant, df_relevant], ignore_index=True)
                elif not existing_relevant.empty:
                    # If there's existing relevant data but no new data, mark all as expired
                    existing_relevant['Bid Status'] = 'Expired'
                    df_relevant = existing_relevant
                
                # Ensure extension tracking columns exist for relevant bids
                if not df_relevant.empty:
                    # Create columns if they don't exist
                    if 'Bid Status' not in df_relevant.columns:
                        df_relevant['Bid Status'] = ''
                    if 'Extension Count' not in df_relevant.columns:
                        df_relevant['Extension Count'] = 0
                    if 'Verification Status' not in df_relevant.columns:
                        df_relevant['Verification Status'] = 'Verified'
                    if 'Last Seen Date' not in df_relevant.columns:
                        df_relevant['Last Seen Date'] = TODAY.strftime('%d-%m-%Y')
                    
                    # Update Verification Status for relevant data
                    for idx, row in df_relevant.iterrows():
                        try:
                            end_date_str = str(row.get('End Date', ''))
                            if end_date_str and end_date_str != 'N/A':
                                end_dt = datetime.strptime(end_date_str, '%d-%m-%Y')
                                if TODAY <= end_dt:
                                    df_relevant.at[idx, 'Verification Status'] = 'Verified'
                                else:
                                    # Today is past the end date but scan hasn't run yet, so it's pending verification
                                    df_relevant.at[idx, 'Verification Status'] = 'Pending Verification'
                            else:
                                df_relevant.at[idx, 'Verification Status'] = 'Verified'
                        except:
                            df_relevant.at[idx, 'Verification Status'] = 'Verified'
                
                # Add seller eligibility mapping to relevant bids
                if not df_relevant.empty:
                    # Create columns if they don't exist
                    if 'Eligible Seller Types' not in df_relevant.columns:
                        df_relevant['Eligible Seller Types'] = ''
                    if 'Seller Restriction Reason' not in df_relevant.columns:
                        df_relevant['Seller Restriction Reason'] = ''
                    if 'Seller Type Confidence' not in df_relevant.columns:
                        df_relevant['Seller Type Confidence'] = ''
                    if 'Verification Status' not in df_relevant.columns:
                        df_relevant['Verification Status'] = 'Verified'
                    
                    # Apply seller eligibility mapping to each row
                    for idx, row in df_relevant.iterrows():
                        eligible_types, restriction_reason, confidence = determine_seller_eligibility(row)
                        df_relevant.at[idx, 'Eligible Seller Types'] = eligible_types
                        df_relevant.at[idx, 'Seller Restriction Reason'] = restriction_reason
                        df_relevant.at[idx, 'Seller Type Confidence'] = confidence
                        
                        # Update Verification Status for relevant data
                        try:
                            end_date_str = str(row.get('End Date', ''))
                            if end_date_str and end_date_str != 'N/A':
                                end_dt = datetime.strptime(end_date_str, '%d-%m-%Y')
                                if TODAY <= end_dt:
                                    df_relevant.at[idx, 'Verification Status'] = 'Verified'
                                else:
                                    # Today is past the end date but scan hasn't run yet, so it's pending verification
                                    df_relevant.at[idx, 'Verification Status'] = 'Pending Verification'
                            else:
                                df_relevant.at[idx, 'Verification Status'] = 'Verified'
                        except:
                            df_relevant.at[idx, 'Verification Status'] = 'Verified'
                
                # Add seller eligibility mapping to all bids (only create columns if needed)
                if not df_all.empty:
                    # Create columns if they don't exist
                    if 'Eligible Seller Types' not in df_all.columns:
                        df_all['Eligible Seller Types'] = ''
                    if 'Seller Restriction Reason' not in df_all.columns:
                        df_all['Seller Restriction Reason'] = ''
                    if 'Seller Type Confidence' not in df_all.columns:
                        df_all['Seller Type Confidence'] = ''
                
    
                
                # Update relevance of existing ALL_BIDS based on comprehensive keyword matching
                with scan_lock:
                    scan_state["progress"] = "Updating relevance of existing bids..."
                
                # Load all keywords to check existing bids
                all_keywords = get_all_keywords_from_excel()
                
                for idx, row in df_all.iterrows():
                    # Build bid text from relevant text columns only
                    text_fields = ['Item Category', 'BOQ Title', 'Ministry/State Name', 'Department Name', 'Organisation Name', 'Office Name', 'GeM Primary Product Category', 'Searched Strings used in GeMARPTS', 'Searched Result generated in GeMARPTS', 'Relevant Categories selected for notification', 'Document required from seller', 'Seller Restriction Reason', 'Consignee City']
                    bid_text = " ".join([str(row[col]) for col in text_fields if col in row.index and pd.notna(row[col])])
                    
                    # Find ALL matching keywords in the bid text
                    matched_keywords = []
                    for keyword in all_keywords:
                        if keyword.lower() in bid_text.lower():
                            matched_keywords.append(keyword)
                    
                    # Calculate score based on number of matching keywords
                    score = len(matched_keywords) * 20 if matched_keywords else 10
                    
                    # Update Why Relevant column
                    why_relevant = ",".join(matched_keywords) if matched_keywords else "Search Result"
                    
                    # Update the score and Why Relevant columns
                    df_all.at[idx, 'Score'] = score
                    df_all.at[idx, 'Why Relevant'] = why_relevant
                
                # Update df_relevant based on updated scores
                df_relevant = df_all[df_all["Score"] >= OPEN_THRESHOLD].copy()
                
                # PDF Processing for NEW relevant bids only
                with scan_lock:
                    scan_state["progress"] = "Parsing PDF documents..."
                
                session = requests.Session()
                for cookie in context.cookies():
                    session.cookies.set(cookie.get('name', ''), cookie.get('value', ''))
                
                master_rows = []
                new_relevant = df_relevant.copy()
                # Only process bids that are not already in existing master data
                if not existing_master.empty and 'Bid No' in existing_master.columns:
                    existing_master_bids = set(existing_master['Bid No'].tolist())
                    # Filter to only include new bids
                    new_relevant = new_relevant[~new_relevant['Bid No'].isin(existing_master_bids)]
                
                for i, (idx, row) in enumerate(new_relevant.iterrows(), 1):
                    with scan_lock:
                        scan_state["progress"] = f"Parsing PDF {i}/{len(new_relevant)}: {row['Bid No']}"
                    details = get_pdf_data(row["Document Link"], session)
                    master_rows.append({**row.to_dict(), **details})
                
                # Merge master data - only include existing master data that is still in relevant bids
                if master_rows:
                    df_new_master = pd.DataFrame(master_rows)
                    if not existing_master.empty:
                        # Filter existing master data to only include bids that are still in relevant bids
                        existing_relevant_master = existing_master[
                            existing_master['Bid No'].isin(df_relevant['Bid No'])
                        ].copy()
                        df_master = pd.concat([existing_relevant_master, df_new_master], ignore_index=True)
                    else:
                        df_master = df_new_master
                else:
                    # Only keep existing master data that is still in relevant bids
                    if not existing_master.empty:
                        df_master = existing_master[
                            existing_master['Bid No'].isin(df_relevant['Bid No'])
                        ].copy()
                    else:
                        df_master = pd.DataFrame()
                
                # 🔥 FORCE UPDATE End Date for Extended bids (GeM Business Rule)
                if not df_master.empty:
                    for idx, row in df_master.iterrows():
                        if row.get("Bid Status") == "Extended":
                            end_date = row.get("End Date", "")
                            html_end_date = row.get("Bid End Date/Time", "")
                            
                            if html_end_date and html_end_date != end_date:
                                df_master.at[idx, "End Date"] = html_end_date
                
                # 🔥 ORDER FIX: groupby FIRST, then update extended dates, then remove expired
                df_master = (
                    df_master
                    .sort_values("Last Seen Date")
                    .groupby("Bid No", as_index=False)
                    .agg(last_non_empty)
                ) if not df_master.empty else df_master
                
                # 🔥 FORCE End Date update for EXTENDED bids in MASTER (HTML source only)
                for idx, row in df_master.iterrows():
                    if row.get("Bid Status") == "Extended":
                        html_end = str(row.get("End Date", "")).strip()  # HTML End Date only
                        
                        # If HTML has a datetime
                        if html_end and html_end.upper() != "N/A":
                            df_master.at[idx, "End Date"] = html_end
                
                # 🔒 LOCK PDF COLUMNS - prevent empty values from overwriting non-empty ones
                PDF_COLUMNS = [
                    "Specification Document",
                    "BOQ Detail Document", 
                    "Buyer Added Bid Specific ATC"
                ]
                
                for col in PDF_COLUMNS:
                    if col in df_master.columns:
                        df_master[col] = df_master.groupby("Bid No")[col].transform(
                            lambda x: next((v for v in x if str(v).strip() and str(v).lower() != 'n/a'), "")
                        )
                
                # NOW remove expired from master
                df_master = remove_expired_bids(df_master)
                
                # Update relevance of existing MASTER_DATA_PDF based on comprehensive keyword matching
                if not df_master.empty:
                    with scan_lock:
                        scan_state["progress"] = "Updating relevance of existing master data..."
                    
                    # Load all keywords to check existing master data
                    all_keywords = get_all_keywords_from_excel()
                    
                    for idx, row in df_master.iterrows():
                        # Build bid text from relevant text columns only
                        text_fields = ['Item Category', 'BOQ Title', 'Ministry/State Name', 'Department Name', 'Organisation Name', 'Office Name', 'GeM Primary Product Category', 'Searched Strings used in GeMARPTS', 'Searched Result generated in GeMARPTS', 'Relevant Categories selected for notification', 'Document required from seller', 'Seller Restriction Reason', 'Consignee City']
                        bid_text = " ".join([str(row[col]) for col in text_fields if col in row.index and pd.notna(row[col])])
                        
                        # Find ALL matching keywords in the bid text
                        matched_keywords = []
                        for keyword in all_keywords:
                            if keyword.lower() in bid_text.lower():
                                matched_keywords.append(keyword)
                        
                        # Calculate score based on number of matching keywords
                        score = len(matched_keywords) * 20 if matched_keywords else 10
                        
                        # Update Why Relevant column
                        why_relevant = ",".join(matched_keywords) if matched_keywords else "Search Result"
                        
                        # Update the score and Why Relevant columns
                        df_master.at[idx, 'Score'] = score
                        df_master.at[idx, 'Why Relevant'] = why_relevant
                
                # Ensure extension tracking columns exist for master bids
                if not df_master.empty:
                    # Create columns if they don't exist
                    if 'Bid Status' not in df_master.columns:
                        df_master['Bid Status'] = ''
                    if 'Extension Count' not in df_master.columns:
                        df_master['Extension Count'] = 0
                    if 'Verification Status' not in df_master.columns:
                        df_master['Verification Status'] = 'Verified'
                    if 'Last Seen Date' not in df_master.columns:
                        df_master['Last Seen Date'] = TODAY.strftime('%d-%m-%Y')
                
                # Apply extension tracking logic to master data (same as all bids)
                if not df_master.empty and not existing_master.empty:
                    # Add extension tracking columns to existing master data if they don't exist
                    for col in ['Bid Status', 'Extension Count', 'Verification Status', 'Last Seen Date']:
                        if col not in existing_master.columns:
                            existing_master[col] = ''
                    
                    # Process existing master bids for extension tracking
                    for idx, row in existing_master.iterrows():
                        bid_no = row['Bid No']
                        
                        # Get the existing bid's original and current end dates
                        existing_bid_end_date_time = row.get('Bid End Date/Time', '')
                        existing_end_date = row.get('End Date', '')
                        
                        # Get the existing extension count and auto extension limit
                        current_extension_count = int(row.get('Extension Count', 0)) if pd.notna(row.get('Extension Count', 0)) and str(row.get('Extension Count', 0)).strip() != '' and str(row.get('Extension Count', 0)) != 'nan' else 0
                        auto_extension_count = int(row.get('Number of Auto Extension count', 0)) if pd.notna(row.get('Number of Auto Extension count', 0)) and str(row.get('Number of Auto Extension count', 0)).strip() != '' and str(row.get('Number of Auto Extension count', 0)) != 'nan' else 0
                        
                        # Find if this bid exists in new master data
                        new_master_row = df_master[df_master['Bid No'] == bid_no]
                        bid_found_in_scan = not new_master_row.empty
                        
                        # If bid has Bid End Date/Time and End Date is just date (without time), update End Date with full datetime
                        if existing_bid_end_date_time and existing_end_date:
                            # Check if End Date has time component (contains space and colon)
                            if ':' in str(existing_end_date) and ' ' in str(existing_end_date):
                                # End Date already has time, no need to update
                                pass
                            else:
                                # End Date is just date, update it with full datetime from Bid End Date/Time if available
                                if existing_bid_end_date_time and ':' in str(existing_bid_end_date_time):
                                    existing_master.at[idx, 'End Date'] = existing_bid_end_date_time
                        
                        # Use the final extension state machine function
                        new_end_date = new_master_row.iloc[0]['End Date'] if bid_found_in_scan else ''
                        prev_status = row.get('Bid Status', 'New')
                        prev_extension_count = int(row.get('Extension Count', 0)) if pd.notna(row.get('Extension Count', 0)) and str(row.get('Extension Count', 0)).strip() != '' and str(row.get('Extension Count', 0)) != 'nan' else 0
                        
                        new_status, new_extension_count = update_bid_extension_state(
                            original_end_date=existing_bid_end_date_time,  # Original from PDF
                            prev_end_date=existing_end_date,
                            new_end_date=new_end_date,
                            prev_status=prev_status,
                            prev_extension_count=prev_extension_count,
                            bid_found_in_scan=bid_found_in_scan
                        )
                        
                        # Update the bid status and extension count
                        existing_master.at[idx, 'Bid Status'] = new_status
                        existing_master.at[idx, 'Extension Count'] = new_extension_count
                        
                        # If the bid was extended (new end date is different from previous OR extension count increased), update the End Date field
                        if bid_found_in_scan and new_end_date:
                            try:
                                # Parse both dates to compare
                                def parse_date(d):
                                    if pd.isna(d) or d == '' or str(d).upper() == 'N/A':
                                        return None
                                    try:
                                        # Handle datetime format (DD-MM-YYYY HH:MM:SS)
                                        if ' ' in str(d) and ':' in str(d):
                                            return datetime.strptime(str(d), '%d-%m-%Y %H:%M:%S')
                                        else:
                                            return datetime.strptime(str(d), '%d-%m-%Y')
                                    except ValueError:
                                        try:
                                            return datetime.strptime(str(d).split()[0], '%d-%m-%Y')
                                        except ValueError:
                                            return None
                                
                                new_dt = parse_date(new_end_date)
                                existing_dt = parse_date(existing_end_date)
                                
                                # Update if new date is later than existing date (extension)
                                # OR if dates are equal but extension count increased (extension occurred but date didn't change in HTML)
                                # OR if extension count increased but status became 'Extended' (bid was extended)
                                if new_dt and existing_dt:
                                    if new_dt > existing_dt:
                                        # New date is later - definitely an extension
                                        existing_master.at[idx, 'End Date'] = new_end_date
                                    elif new_dt == existing_dt and new_extension_count > prev_extension_count:
                                        # Dates are equal but extension count increased - update anyway
                                        existing_master.at[idx, 'End Date'] = new_end_date
                                elif new_extension_count > prev_extension_count:
                                    # Extension count increased even if dates are not available - update the date
                                    existing_master.at[idx, 'End Date'] = new_end_date
                                elif new_status == 'Extended' and new_extension_count > 0:
                                    # Status is Extended and extension count > 0, ensure End Date is updated
                                    existing_master.at[idx, 'End Date'] = new_end_date
                                elif new_status == 'Extended' and new_extension_count > prev_extension_count:
                                    # Status became Extended and extension count increased - update the date
                                    existing_master.at[idx, 'End Date'] = new_end_date
                            except Exception as e:
                                # If parsing fails, still update the date as the state machine indicated an extension
                                existing_master.at[idx, 'End Date'] = new_end_date
                    
                    # Filter out new master bids from df_master that already exist in existing_master
                    df_master = df_master[~df_master['Bid No'].isin(existing_master['Bid No'].tolist())]
                    df_master = pd.concat([existing_master, df_master], ignore_index=True)
                    
                    # 🔒 LOCK MASTER END DATE - prevent any overwrites after merge
                    df_master = lock_master_end_date(df_master)
                elif not existing_master.empty:
                    # If there's existing master data but no new data, mark all as expired
                    existing_master['Bid Status'] = 'Expired'
                    df_master = existing_master
                
                # Apply extension tracking logic to new master data that has PDF information
                # This handles the case where new bids have PDF data for the first time
                if not df_master.empty:
                    for idx, row in df_master.iterrows():
                        bid_no = row['Bid No']
                        
                        # Check if this is a new bid that doesn't exist in existing master
                        # and has both End Date and Bid End Date/Time available
                        end_date = row.get('End Date', '')
                        bid_end_date_time = row.get('Bid End Date/Time', '')
                        
                        # 🔥 CRITICAL FIX: End Date must ONLY come from HTML, never from PDF
                        # Do NOT update End Date with PDF Bid End Date/Time
                        # End Date is HTML-sourced and should never be overwritten by PDF data
                        pass  # Intentionally do nothing - preserve HTML End Date
                        
                        # If Bid Status is empty or it's a new bid with PDF info, apply first scan logic
                        current_status = row.get('Bid Status', '')
                        if pd.isna(current_status) or current_status == '' or current_status == 'New':
                            # Apply first scan logic using update_bid_extension_state
                            new_status, new_extension_count = update_bid_extension_state(
                                original_end_date=bid_end_date_time,  # From PDF
                                prev_end_date='',  # No previous end date for first scan
                                new_end_date=end_date,  # From HTML
                                prev_status='New',
                                prev_extension_count=0,
                                bid_found_in_scan=True
                            )
                                                    
                            df_master.at[idx, 'Bid Status'] = new_status
                            df_master.at[idx, 'Extension Count'] = new_extension_count
                
                # Add seller eligibility mapping to master data
                if not df_master.empty:
                    # Create columns if they don't exist
                    if 'Eligible Seller Types' not in df_master.columns:
                        df_master['Eligible Seller Types'] = ''
                    if 'Seller Restriction Reason' not in df_master.columns:
                        df_master['Seller Restriction Reason'] = ''
                    if 'Seller Type Confidence' not in df_master.columns:
                        df_master['Seller Type Confidence'] = ''
                    
                    # Apply seller eligibility mapping to each row
                    for idx, row in df_master.iterrows():
                        eligible_types, restriction_reason, confidence = determine_seller_eligibility(row)
                        df_master.at[idx, 'Eligible Seller Types'] = eligible_types
                        df_master.at[idx, 'Seller Restriction Reason'] = restriction_reason
                        df_master.at[idx, 'Seller Type Confidence'] = confidence
                        
                        # Update Verification Status for master data
                        try:
                            end_date_str = str(row.get('End Date', ''))
                            if end_date_str and end_date_str != 'N/A':
                                end_dt = datetime.strptime(end_date_str, '%d-%m-%Y')
                                if TODAY <= end_dt:
                                    df_master.at[idx, 'Verification Status'] = 'Verified'
                                else:
                                    # Today is past the end date but scan hasn't run yet, so it's pending verification
                                    df_master.at[idx, 'Verification Status'] = 'Pending Verification'
                            else:
                                df_master.at[idx, 'Verification Status'] = 'Verified'
                        except:
                            df_master.at[idx, 'Verification Status'] = 'Verified'
                
                browser.close()
                
                # Save to Excel
                with scan_lock:
                    scan_state["progress"] = "Saving to Excel..."
                
                # Apply consignee city fallback logic to all dataframes
                df_all = apply_consignee_city_fallback(df_all)
                df_relevant = apply_consignee_city_fallback(df_relevant)
                df_master = apply_consignee_city_fallback(df_master)
                
                # Synchronize extension data across all sheets to ensure consistency
                df_all, df_relevant, df_master = synchronize_extension_data(df_all, df_relevant, df_master)
                
                # 🔒 FINAL LOCK - MASTER End Date must remain HTML-sourced for Extended bids
                df_master = lock_master_end_date(df_master)
                
                # Save all processed data to Excel
                save_all_data_to_excel(df_all, df_relevant, df_master)
                
                # Update scan state to show final status
                with scan_lock:
                    scan_state["progress"] = "Scan completed and data saved"
                
                with scan_lock:
                    scan_state["status"] = "completed"
                    scan_state["message"] = f"Found {len(df_new)} new bids. Total: {len(df_all)} bids."
                    scan_state["completed_at"] = datetime.now().isoformat()
            else:
                browser.close()
                with scan_lock:
                    scan_state["status"] = "completed"
                    scan_state["message"] = "No new bids found."
                    scan_state["completed_at"] = datetime.now().isoformat()
                    
    except Exception as e:
        with scan_lock:
            scan_state["status"] = "error"
            scan_state["message"] = str(e)
            scan_state["completed_at"] = datetime.now().isoformat()

# ================= BID EXTENSION STATE MACHINE =================

def update_bid_extension_state(
    *,
    original_end_date: str,  # PDF Bid End Date/Time
    prev_end_date: str,      # Previous HTML End Date
    new_end_date: str,       # New HTML End Date
    prev_status: str,
    prev_extension_count: int,
    bid_found_in_scan: bool
):
    """
    FINAL STATE MACHINE FOR GeM BID EXTENSION
    Following exact business rules:
    
    First scan:
    - HTML End Date == PDF Bid End Date/Time → Status = New
    - HTML End Date > PDF Bid End Date/Time → Status = Extended, Count = 1
    - HTML End Date < PDF → Status = New
    
    Subsequent scans:
    - HTML End Date increases → Status = Extended, Count +1
    - HTML End Date unchanged → Status unchanged
    - Once Extended, never revert to New
    """

    def parse(d):
        try:
            d_str = str(d).strip()
            if not d_str or d_str.lower() == 'nan' or d_str == 'nat' or d_str.upper() == 'N/A':
                return None
            if ':' in d_str:
                return datetime.strptime(d_str, "%d-%m-%Y %H:%M:%S")
            else:
                return datetime.strptime(d_str, "%d-%m-%Y")
        except:
            try:
                return datetime.strptime(str(d).split(" ")[0], "%d-%m-%Y")
            except:
                return None

    pdf_dt = parse(original_end_date)    # PDF source only
    prev_html_dt = parse(prev_end_date)  # HTML source only
    new_html_dt = parse(new_end_date)    # HTML source only

    # 🔴 If bid not found in scan → Status = Expired
    if not bid_found_in_scan:
        return "Expired", prev_extension_count

    # SAFETY - if no new HTML date, preserve current status
    if not new_html_dt:
        return prev_status, prev_extension_count

    # 🟢 FIRST SCAN LOGIC (no previous HTML date)
    if not prev_html_dt:
        # Compare new HTML date with PDF date
        if pdf_dt and new_html_dt:
            if new_html_dt == pdf_dt:
                # HTML End Date == PDF Bid End Date/Time → Status = New
                return "New", 0
            elif new_html_dt > pdf_dt:
                # HTML End Date > PDF Bid End Date/Time → Status = Extended, Count = 1
                return "Extended", 1
            else:
                # HTML End Date < PDF → Status = New
                return "New", 0
        else:
            # If we can't compare properly, default to New
            return "New", 0

    # 🔄 SUBSEQUENT SCANS
    # Compare new HTML date with previous HTML date
    if new_html_dt == prev_html_dt:
        # HTML End Date unchanged → Status unchanged
        return prev_status, prev_extension_count
    elif new_html_dt > prev_html_dt:
        # HTML End Date increases → Status = Extended, Extension Count +1
        return "Extended", prev_extension_count + 1
    
    # Once status becomes Extended → NEVER revert to New
    if prev_status == "Extended":
        return "Extended", prev_extension_count

    return prev_status, prev_extension_count


# ================= EXTENSION SYNCHRONIZATION =================

def synchronize_extension_data(df_all, df_relevant, df_master):
    """
    Synchronize bid status and extension count across all three sheets to ensure consistency.
    The MASTER_DATA_PDF sheet is considered the authoritative source for extension data.
    """
    
    # Use MASTER_DATA_PDF as the authoritative source for extension data
    if not df_master.empty and 'Bid No' in df_master.columns:
        # Create a mapping of bid_no -> (status, extension_count, master_end_date)
        extension_mapping = {}
        for idx, row in df_master.iterrows():
            bid_no = row['Bid No']
            status = row.get('Bid Status', '')
            extension_count = row.get('Extension Count', 0)
            master_end_date = row.get('End Date', '')
            extension_mapping[bid_no] = (status, extension_count, master_end_date)
        
        # Update ALL_BIDS sheet with authoritative data
        if not df_all.empty and 'Bid No' in df_all.columns:
            for idx, row in df_all.iterrows():
                bid_no = row['Bid No']
                if bid_no in extension_mapping:
                    status, extension_count, master_end_date = extension_mapping[bid_no]

                    df_all.at[idx, 'Bid Status'] = status
                    df_all.at[idx, 'Extension Count'] = extension_count

                    # 🔥 CRITICAL FIX - GeM Business Rule
                    if status == "Extended":
                        # Do NOT override End Date from MASTER - trust HTML data
                        pass
                    else:
                        if master_end_date and str(master_end_date).strip().upper() != "N/A":
                            df_all.at[idx, 'End Date'] = master_end_date
        
        # Update RELEVANT_BIDS sheet with authoritative data
        if not df_relevant.empty and 'Bid No' in df_relevant.columns:
            for idx, row in df_relevant.iterrows():
                bid_no = row['Bid No']
                if bid_no in extension_mapping:
                    status, extension_count, master_end_date = extension_mapping[bid_no]

                    df_relevant.at[idx, 'Bid Status'] = status
                    df_relevant.at[idx, 'Extension Count'] = extension_count

                    # 🔥 CRITICAL FIX - GeM Business Rule
                    if status == "Extended":
                        # Do NOT override End Date from MASTER - trust HTML data
                        pass
                    else:
                        if master_end_date and str(master_end_date).strip().upper() != "N/A":
                            df_relevant.at[idx, 'End Date'] = master_end_date
        
        # MASTER_DATA_PDF → DO NOT TOUCH End Date
        for idx, row in df_master.iterrows():
            bid_no = row['Bid No']
            if bid_no in extension_mapping:
                status, extension_count, _ = extension_mapping[bid_no]  # Don't use master_end_date
                df_master.at[idx, 'Bid Status'] = status
                df_master.at[idx, 'Extension Count'] = extension_count
                # 🔒 NO End Date assignment here - MASTER End Date is immutable
    
    return df_all, df_relevant, df_master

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

@app.post("/scan/start")
def start_scan(request: ScanRequest, background_tasks: BackgroundTasks):
    global scan_state
    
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
    
    background_tasks.add_task(run_scan, request.keywords, request.max_pages or 10, request.use_previous_keywords)
    return {"message": "Scan started", "keywords": request.keywords}

@app.get("/scan/status")
def get_scan_status():
    with scan_lock:
        return scan_state.copy()

# Helper function to get keywords from KEYWORDS sheet
def get_keywords_from_excel():
    """Get keywords from KEYWORDS sheet"""
    if os.path.exists(EXCEL_PATH):
        try:
            # Try to read the KEYWORDS sheet
            keywords_df = pd.read_excel(EXCEL_PATH, sheet_name="KEYWORDS")
            if not keywords_df.empty and "keywords" in keywords_df.columns:
                # Return unique keywords, removing any NaN values
                unique_keywords = keywords_df["keywords"].dropna().unique()
                return [kw for kw in unique_keywords if str(kw).strip() != '']
        except Exception as e:
            print(f"Error reading keywords sheet: {str(e)}")
            pass
    return []


@app.get("/keywords/list")
def get_keywords_list():
    """Get list of keywords from KEYWORDS sheet"""
    try:
        keywords = get_keywords_from_excel()
        return {"keywords": keywords}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/data/master")
def get_master_data():
    """Read Excel and return as JSON"""
    if not os.path.exists(EXCEL_PATH):
        return {"all_bids": [], "relevant_bids": [], "master_data": []}
    
    try:
        all_bids = pd.read_excel(EXCEL_PATH, sheet_name="ALL_BIDS").fillna("").to_dict(orient="records")
        relevant_bids = pd.read_excel(EXCEL_PATH, sheet_name="RELEVANT_BIDS").fillna("").to_dict(orient="records")
        master_data = pd.read_excel(EXCEL_PATH, sheet_name="MASTER_DATA_PDF").fillna("").to_dict(orient="records")
        return {
            "all_bids": all_bids,
            "relevant_bids": relevant_bids,
            "master_data": master_data,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/contracts/insights")
def get_contract_insights(request: dict):
    """API endpoint to get contract insights for given bid categories"""
    from datetime import datetime, timedelta
    
    # Extract bid categories from request
    bid_categories = request.get("bid_categories", [])
    
    # If bid_categories is empty, try to get categories from Master Data based on bid numbers
    if not bid_categories:
        # Get bid numbers from the request
        bid_numbers = request.get("bid_numbers", [])
        if bid_numbers:
            # Load master data from Excel
            if os.path.exists(EXCEL_PATH):
                try:
                    master_df = pd.read_excel(EXCEL_PATH, sheet_name="MASTER_DATA_PDF")
                    
                    # Filter master data for the given bid numbers
                    filtered_data = master_df[master_df["Bid No"].isin(bid_numbers)]
                    
                    # Determine categories using the priority logic
                    bid_categories = []
                    for _, row in filtered_data.iterrows():
                        relevant_categories = str(row.get("Relevant Categories selected for notification", "") or "")
                        searched_result = str(row.get("Searched Result generated in GeMARPTS", "") or "")
                        item_category = str(row.get("Item Category", "") or "")
                        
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
                    print(f"Error reading master data: {str(e)}")
    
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

# Load GeM category list from Excel file
GEM_CATEGORIES_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "GeM_Categories.xlsx")
GEM_CATEGORY_SET = set()

if os.path.exists(GEM_CATEGORIES_FILE):
    gem_categories_df = pd.read_excel(GEM_CATEGORIES_FILE)
    
    # The GeM_Categories.xlsx file has 'Category Name' column
    category_column = 'Category Name'
    
    for category in gem_categories_df[category_column]:
        if pd.notna(category) and str(category).strip() != '--Select--':  # Skip the default select option
            # Normalize the category: lowercase, singular, trimmed
            cat = str(category).lower().strip()
            # Remove common plural forms and standardize
            if cat.endswith('ies'):
                cat = cat[:-3] + 'y'
            elif cat.endswith('es'):
                cat = cat[:-2]
            elif cat.endswith('s') and not cat.endswith('ss'):
                cat = cat[:-1]
            GEM_CATEGORY_SET.add(cat)
            
            # Also add individual words from the category name as potential keywords
            words = cat.split()
            for word in words:
                word = word.strip().rstrip(')').rstrip('(').rstrip(',')  # Remove trailing punctuation
                if len(word) >= 3 and word.isalpha():  # Only add alphabetic words of 3+ chars
                    GEM_CATEGORY_SET.add(word)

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
    """Save selected keywords to Excel KEYWORDS sheet"""
    try:
        keywords_to_save = request.get("keywords", [])
        if not keywords_to_save:
            raise HTTPException(status_code=400, detail="No keywords provided")
        
        # Load existing keywords from Excel
        existing_keywords = get_all_keywords_from_excel()
        existing_keywords_set = set(existing_keywords)
        
        # Filter out already existing keywords
        new_keywords = []
        for kw in keywords_to_save:
            kw_clean = str(kw).strip().lower()
            if kw_clean and kw_clean not in existing_keywords_set:
                new_keywords.append(kw_clean)
                existing_keywords_set.add(kw_clean)
        
        if not new_keywords:
            return {
                "message": "No new keywords to save",
                "saved_count": 0,
                "skipped_count": len(keywords_to_save)
            }
        
        # Combine existing and new keywords
        all_keywords = existing_keywords + new_keywords
        
        # Save to Excel
        keywords_df = pd.DataFrame({"keywords": all_keywords})
        
        # Load existing data to preserve other sheets
        all_bids, relevant_bids, master_data, _ = load_existing_excel_with_keywords()
        
        # Save all sheets
        with pd.ExcelWriter(EXCEL_PATH, engine="openpyxl") as writer:
            all_bids.to_excel(writer, sheet_name="ALL_BIDS", index=False)
            relevant_bids.to_excel(writer, sheet_name="RELEVANT_BIDS", index=False)
            master_data.to_excel(writer, sheet_name="MASTER_DATA_PDF", index=False)
            keywords_df.to_excel(writer, sheet_name="KEYWORDS", index=False)
        
        return {
            "message": f"Successfully saved {len(new_keywords)} new keywords",
            "saved_count": len(new_keywords),
            "skipped_count": len(keywords_to_save) - len(new_keywords),
            "new_keywords": new_keywords
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error saving keywords: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
