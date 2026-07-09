"""
Helper functions for GeM Insights API
"""
import re
from datetime import datetime

# Define state_city_map as a global variable that will be populated externally
state_city_map = {}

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


def apply_consignee_city_fallback(data):
    """
    Fallback logic to derive Consignee City from Office / Organisation Name
    Works for both dict and pandas DataFrame
    """
    
    # ---------- Helpers ----------
    def get_state_city_lookup():
        # Try to load state_city_map from the database module
        raw_map = {}
        try:
            from services.database import load_state_city_map, state_city_map
            # Ensure the map is loaded
            if not state_city_map:
                load_state_city_map()
            
            if state_city_map:  # Only process if state_city_map is populated
                raw_map = state_city_map
        except Exception as e:
            # If direct import doesn't work, try accessing global from this module
            if globals().get('state_city_map'):
                raw_map = globals()['state_city_map']

        state_to_cities = {}
        valid_cities = set()
        valid_states = set()
        for state_name, cities in (raw_map or {}).items():
            s_norm = normalize_token(state_name)
            if not s_norm:
                continue
            valid_states.add(s_norm)
            city_set = set()
            for city in cities or []:
                c_norm = normalize_token(city)
                if c_norm:
                    city_set.add(c_norm)
                    valid_cities.add(c_norm)
            state_to_cities[s_norm] = city_set

        return state_to_cities, valid_states, valid_cities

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

        # 1) Direct exact match (case insensitive)
        if text_norm in valid_cities:
            return text_norm

        # 2) Word-by-word exact match (reverse order for better priority)
        tokens = text_norm.split()
        for t in reversed(tokens):
            if t in valid_cities:
                return t

        # 3) Phrase-boundary match only (avoid false positives like SAMAGRA -> AGRA)
        text_padded = f" {text_norm} "
        for city in valid_cities:
            city_norm = normalize_token(city)
            if city_norm and f" {city_norm} " in text_padded:
                return city

        return None

    def detect_state_from_texts(texts, valid_states):
        """
        Detect state mentioned in any text block.
        Priority:
        1) exact match
        2) word-by-word match
        3) phrase boundary match
        """
        for text in texts:
            if not text:
                continue
            text_norm = normalize_token(text)
            if not text_norm:
                continue

            if text_norm in valid_states:
                return text_norm

            tokens = text_norm.split()
            for t in tokens:
                if t in valid_states:
                    return t

            text_padded = f" {text_norm} "
            for state in valid_states:
                if state and f" {state} " in text_padded:
                    return state
        return None

    state_to_cities, valid_states, valid_cities = get_state_city_lookup()

    # ---------- DICT MODE ----------
    if isinstance(data, dict):
        c_key = 'Consignee City' if 'Consignee City' in data else 'consignee_city'
        o_key = 'Office Name' if 'Office Name' in data else 'office_name'
        g_key = 'Organisation Name' if 'Organisation Name' in data else 'organisation_name'
        d_key = 'Department Name' if 'Department Name' in data else 'department_name'
        m_key = 'Ministry/State Name' if 'Ministry/State Name' in data else 'ministry_state_name'

        state_hint = detect_state_from_texts(
            [
                data.get(m_key, ''),
                data.get(d_key, ''),
                data.get(g_key, ''),
                data.get(o_key, ''),
            ],
            valid_states,
        )
        allowed_cities = state_to_cities.get(state_hint, valid_cities) if state_hint else valid_cities

        city = normalize_token(str(data.get(c_key, '')))
        if not is_missing(city) and city in allowed_cities:
            return data

        found = (
            find_city(data.get(o_key, ''), allowed_cities)
            or find_city(data.get(g_key, ''), allowed_cities)
            or find_city(data.get(d_key, ''), allowed_cities)
            or find_city(data.get(m_key, ''), allowed_cities)
        )

        if found:
            data[c_key] = found
        else:
            data[c_key] = "N/A"

        return data

    # ---------- DATAFRAME MODE ----------
    if data.empty or 'Consignee City' not in data.columns:
        return data

    for idx, row in data.iterrows():
        state_hint = detect_state_from_texts(
            [
                row.get('Ministry/State Name', row.get('ministry_state_name', '')),
                row.get('Department Name', row.get('department_name', '')),
                row.get('Organisation Name', row.get('organisation_name', '')),
                row.get('Office Name', row.get('office_name', '')),
            ],
            valid_states,
        )
        allowed_cities = state_to_cities.get(state_hint, valid_cities) if state_hint else valid_cities

        city = normalize_token(str(row.get('Consignee City', '')))
        if not is_missing(city) and city in allowed_cities:
            continue

        found = (
            find_city(row.get('Office Name', row.get('office_name', '')), allowed_cities)
            or find_city(row.get('Organisation Name', row.get('organisation_name', '')), allowed_cities)
            or find_city(row.get('Department Name', row.get('department_name', '')), allowed_cities)
            or find_city(row.get('Ministry/State Name', row.get('ministry_state_name', '')), allowed_cities)
        )

        if found:
            data.at[idx, 'Consignee City'] = found
        else:
            data.at[idx, 'Consignee City'] = 'N/A'

    return data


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
