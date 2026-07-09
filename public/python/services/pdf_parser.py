"""
PDF parsing services for GeM Insights API
"""
import pdfplumber
import io
import re
from datetime import datetime

# Import helper functions
from utils.helpers import normalize_token, apply_consignee_city_fallback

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
    "Participation restricted to Government seller": "participation_restricted_to_government_seller",
    "Additional Qualification/Data Required": "additional_qualification_links",
    "Pre Bid Detail": "pre_bid_detail",
    "Bid Opening Date/Time": "bid_opening_datetime",
    "Bid End Date/Time": "bid_end_datetime",
    "End Date": "end_date",
}


# Define required columns from original gem_api.py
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
    "Participation restricted to Government seller",
    # Documents
    "Specification Document", "BOQ Detail Document", "Buyer Added Bid Specific ATC",
    "Additional Qualification/Data Required", "Pre Bid Detail",
    # Tracking
    "Bid Status", "Verification Status", "Last Seen Date", "Consignee City"
]


_CITY_LOOKUP_CACHE = None
_PIN_TO_CITY_CACHE = None


def _normalize_multiline_text(text: str) -> str:
    if not text:
        return ""
    text = str(text).replace("\r", "\n")
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def _clean_multiline_cell(cell_value) -> str:
    normalized = _normalize_multiline_text(cell_value)
    lines = [clean_text(line) for line in normalized.splitlines() if clean_text(line)]
    return "\n".join(lines)


def _format_pre_bid_detail(date_time: str, venue: str) -> str:
    dt = _clean_multiline_cell(date_time)
    venue_text = _clean_multiline_cell(venue)
    if not dt or not venue_text:
        return ""
    return f"Pre-Bid\nDate and Time -\n{dt}\nPre-Bid Venue -\n{venue_text}"


def _is_pre_bid_header_row(row) -> bool:
    if not row or len(row) < 2:
        return False
    left_header = _clean_multiline_cell(row[0]).lower()
    right_header = _clean_multiline_cell(row[1]).lower()
    if "pre-bid" not in left_header and "pre bid" not in left_header:
        return False
    if "date" not in left_header and "time" not in left_header:
        return False
    return "venue" in right_header


def _is_pre_bid_value_row(row) -> bool:
    if not row or len(row) < 2:
        return False
    left_value = _clean_multiline_cell(row[0])
    right_value = _clean_multiline_cell(row[1])
    if not left_value or not right_value:
        return False
    return bool(re.search(r"\b\d{2}-\d{2}-\d{4}\b", left_value))


def _detect_financial_section(label: str, current_section: str) -> str:
    text = clean_text(label).lower()
    if not text:
        return current_section
    if "emd detail" in text:
        return "EMD"
    if "epbg detail" in text or "epbg" in text:
        return "EPBG"
    return current_section


def _extract_financial_table_row(row, current_section: str, pdf_info: dict) -> str:
    if not row or len(row) < 2:
        return current_section

    key_text = clean_text(row[0])
    value_text = clean_text(row[1])
    if not key_text:
        return current_section

    section = _detect_financial_section(key_text, current_section)
    key_lower = key_text.lower()

    if "advisory bank" in key_lower and value_text:
        if section == "EMD":
            pdf_info["EMD Advisory bank"] = value_text
        elif section == "EPBG":
            pdf_info["ePBG Advisory bank"] = value_text

    if ("emd amount" in key_lower or ("emd" in key_lower and "amount" in key_lower)) and value_text:
        pdf_info["EMD Amount"] = value_text

    if ("epbg percentage" in key_lower or ("epbg" in key_lower and "percentage" in key_lower)) and value_text:
        pdf_info["ePBG Percentage"] = value_text

    if ("duration of epbg" in key_lower or ("epbg" in key_lower and "required" in key_lower and "month" in key_lower)) and value_text:
        pdf_info["Duration of EPBG"] = value_text

    return section


def _extract_financial_details_from_text(text: str, current_section: str, pdf_info: dict) -> str:
    normalized = _normalize_multiline_text(text)
    if not normalized:
        return current_section

    lines = [clean_text(line) for line in normalized.splitlines() if clean_text(line)]
    section = current_section

    def next_value(start_idx: int) -> str:
        for idx in range(start_idx + 1, len(lines)):
            candidate = lines[idx]
            lowered = candidate.lower()
            if not candidate:
                continue
            if "detail" in lowered and ("emd" in lowered or "epbg" in lowered):
                break
            if any(token in lowered for token in ["advisory bank", "emd amount", "epbg percentage", "duration of epbg"]):
                break
            return candidate
        return ""

    def inline_value(line: str) -> str:
        parts = [part.strip() for part in re.split(r"\s*[\|:]\s*", line) if part.strip()]
        if len(parts) >= 2:
            return parts[-1]
        return ""

    def value_after_label(line: str, label_pattern: str) -> str:
        match = re.search(label_pattern, line, re.I)
        if not match:
            return ""
        value = clean_text(match.group(1))
        value = re.sub(r"^[\d\W_]+", "", value).strip()
        return value

    for idx, line in enumerate(lines):
        lowered = line.lower()

        if "emd detail" in lowered:
            section = "EMD"
            continue
        if "epbg detail" in lowered:
            section = "EPBG"
            continue

        if "advisory bank" in lowered:
            value = (
                value_after_label(line, r"advisory\s*bank\s*[:\-\/]?\s*(.+)$")
                or value_after_label(line, r".*advisory\s*bank\s+(.+)$")
                or inline_value(line)
                or next_value(idx)
            )
            if not value:
                continue
            if section == "EMD" and "EMD Advisory bank" not in pdf_info:
                pdf_info["EMD Advisory bank"] = value
            elif section == "EPBG" and "ePBG Advisory bank" not in pdf_info:
                pdf_info["ePBG Advisory bank"] = value
            continue

        if ("emd amount" in lowered or ("emd" in lowered and "amount" in lowered)) and "EMD Amount" not in pdf_info:
            value = inline_value(line) or next_value(idx)
            if value and re.search(r"\d", value):
                pdf_info["EMD Amount"] = value
            continue

        if ("epbg percentage" in lowered or ("epbg" in lowered and "percentage" in lowered)) and "ePBG Percentage" not in pdf_info:
            value = inline_value(line) or next_value(idx)
            if value and re.search(r"\d", value):
                pdf_info["ePBG Percentage"] = value
            continue

        if ("duration of epbg" in lowered or ("epbg" in lowered and "duration" in lowered)) and "Duration of EPBG" not in pdf_info:
            value = inline_value(line) or next_value(idx)
            if value and re.search(r"\d", value):
                pdf_info["Duration of EPBG"] = value
            continue

    return section


def _extract_pre_bid_from_table(table) -> str:
    if not table or len(table) < 2:
        return ""

    for row_idx in range(len(table) - 1):
        header_row = table[row_idx] or []
        value_row = table[row_idx + 1] or []
        if _is_pre_bid_header_row(header_row) and _is_pre_bid_value_row(value_row):
            return _format_pre_bid_detail(value_row[0], value_row[1])

    return ""


def _extract_pre_bid_from_atc_text(text: str) -> str:
    normalized = _normalize_multiline_text(text)
    if not normalized:
        return ""

    clause_matches = re.finditer(
        r"(?ms)^\s*(\d+)\.\s+(.*?)(?=^\s*\d+\.\s+|^\s*[A-Z][A-Za-z /&()-]{3,}\s*$|$)",
        normalized,
    )
    for match in clause_matches:
        clause = clean_text(match.group(2))
        if "pre-bid" in clause.lower() or "pre bid" in clause.lower():
            return clause

    sentence_match = re.search(
        r"(?is)([^.\n]*pre[\s-]*bid[^.\n]*(?:[.\n]|$))",
        normalized,
    )
    if sentence_match:
        return clean_text(sentence_match.group(1))

    return ""


def extract_pre_bid_detail(atc_text: str) -> str:
    atc_based = _extract_pre_bid_from_atc_text(atc_text)
    if atc_based:
        return atc_based

    return ""


def _load_city_lookup():
    global _CITY_LOOKUP_CACHE
    if _CITY_LOOKUP_CACHE is not None:
        return _CITY_LOOKUP_CACHE
    try:
        from services.database import DB_MANAGER
        rows = DB_MANAGER.connector.execute_query(
            """
            SELECT id, state_name, city_name
            FROM state_city_mapping
            WHERE is_active = 1
            """
        ) or []
    except Exception:
        rows = []

    state_to_cities = {}
    all_cities = set()
    for r in rows:
        state = normalize_token(r.get("state_name", ""))
        city = normalize_token(r.get("city_name", ""))
        if not state or not city:
            continue
        state_to_cities.setdefault(state, set()).add(city)
        all_cities.add(city)

    _CITY_LOOKUP_CACHE = (state_to_cities, all_cities)
    return _CITY_LOOKUP_CACHE


def _load_pin_to_city_map():
    global _PIN_TO_CITY_CACHE
    if _PIN_TO_CITY_CACHE is not None:
        return _PIN_TO_CITY_CACHE

    try:
        from services.database import DB_MANAGER
        rows = DB_MANAGER.connector.execute_query(
            """
            SELECT cp.pincode, scm.state_name, scm.city_name
            FROM city_pincode_mapping cp
            INNER JOIN state_city_mapping scm ON scm.id = cp.city_id
            WHERE cp.is_active = 1 AND scm.is_active = 1
            """
        ) or []
    except Exception:
        rows = []

    pin_map = {}
    for r in rows:
        pin = str(r.get("pincode", "")).strip()
        state = normalize_token(r.get("state_name", ""))
        city = normalize_token(r.get("city_name", ""))
        if pin and state and city:
            pin_map.setdefault(pin, set()).add((state, city))

    _PIN_TO_CITY_CACHE = pin_map
    return _PIN_TO_CITY_CACHE


def _detect_state_hint(pdf_info: dict) -> str:
    state_to_cities, _all_cities = _load_city_lookup()
    valid_states = set(state_to_cities.keys())
    texts = [
        str(pdf_info.get("Ministry/State Name", "") or ""),
        str(pdf_info.get("Department Name", "") or ""),
        str(pdf_info.get("Organisation Name", "") or ""),
        str(pdf_info.get("Office Name", "") or ""),
    ]
    for text in texts:
        t = normalize_token(text)
        if not t:
            continue
        if t in valid_states:
            return t
        padded = f" {t} "
        for st in valid_states:
            if f" {st} " in padded:
                return st
        for token in t.split():
            if token in valid_states:
                return token
    return ""


def _find_city_in_text(text: str, allowed_cities: set) -> str:
    if not text:
        return ""
    normalized = normalize_token(text)
    # GeM often masks address text like "***********Mumbai". Replace mask/noise
    # characters with spaces so the real city can still be matched.
    cleaned_masked = re.sub(r"[^A-Z0-9 ]+", " ", normalized)

    variants = []
    for value in (normalized, cleaned_masked):
        value = " ".join(value.split())
        if value and value not in variants:
            variants.append(value)

    for t in variants:
        if t in allowed_cities:
            return t

        tokens = t.split()
        for token in reversed(tokens):
            if token in allowed_cities and len(token) > 2:
                return token

        padded = f" {t} "
        for city in allowed_cities:
            if city and len(city) > 2 and f" {city} " in padded:
                return city

    return ""


def extract_consignee_city_from_pdf(pdf, pdf_info=None, return_debug=False):
    """
    Strict city extraction order:
    1) Consignee Address pin -> city_pincode_mapping -> state_city_mapping
    2) Consignee Address text city match
    3) Ministry/Department/Organisation/Office
    4) Beneficiary section
    else N/A
    """
    pdf_info = pdf_info or {}
    state_to_cities, all_cities = _load_city_lookup()
    pin_map = _load_pin_to_city_map()

    state_hint = _detect_state_hint(pdf_info)
    allowed_cities = state_to_cities.get(state_hint, all_cities) if state_hint else all_cities

    address_snippets = []
    beneficiary_snippets = []
    target_headers = ["consignee", "reporting officer", "beneficiary", "?????"]

    debug = {
        "state_hint": state_hint or "",
        "address_candidates": [],
        "beneficiary_candidates": [],
        "field_candidates": {},
        "selected_source": "",
    }

    for page in pdf.pages:
        page_text = page.extract_text() or ""
        lines = [clean_text(x) for x in page_text.splitlines() if clean_text(x)]
        for i, line in enumerate(lines):
            low = line.lower()
            if "beneficiary" in low or "?????" in line:
                snippet = " ".join(lines[i:i+6])
                beneficiary_snippets.append(snippet)

        tables = page.extract_tables() or []
        for table in tables:
            if not table or len(table) < 2:
                continue
            addr_idx = -1
            for row in table[:3]:
                row_text = " ".join([str(c or "") for c in row]).lower()
                if any(h in row_text for h in target_headers):
                    for i, cell in enumerate(row):
                        cell_txt = str(cell or "").lower()
                        if "address" in cell_txt or "???" in cell_txt:
                            addr_idx = i
                            break
                if addr_idx != -1:
                    break

            if addr_idx == -1:
                continue

            for row in table:
                val = clean_text(str(row[addr_idx] or ""))
                if not val:
                    continue
                if "address" in val.lower():
                    continue
                address_snippets.append(val)

    # 1) PIN based resolution from consignee address
    for text in address_snippets:
        debug["address_candidates"].append(text)
        pins = re.findall(r"\b\d{6}\b", text)
        for pin in pins:
            matches = pin_map.get(pin, set())
            if not matches:
                continue
            if state_hint:
                for st, city in matches:
                    if st == state_hint:
                        debug["selected_source"] = f"address_pin:{pin}"
                        return (city, debug) if return_debug else city
            city = next(iter(matches))[1]
            debug["selected_source"] = f"address_pin:{pin}"
            return (city, debug) if return_debug else city

    # 2) Address text resolution
    for text in address_snippets:
        city = _find_city_in_text(text, allowed_cities)
        if city:
            debug["selected_source"] = "address_text"
            return (city, debug) if return_debug else city

    # 3) 4 primary fields
    for key in ["Ministry/State Name", "Department Name", "Organisation Name", "Office Name"]:
        field_val = str(pdf_info.get(key, ""))
        debug["field_candidates"][key] = field_val
        city = _find_city_in_text(field_val, allowed_cities)
        if city:
            debug["selected_source"] = f"field:{key}"
            return (city, debug) if return_debug else city

    # 4) Beneficiary fallback
    for text in beneficiary_snippets:
        debug["beneficiary_candidates"].append(text)
        city = _find_city_in_text(text, allowed_cities)
        if city:
            debug["selected_source"] = "beneficiary"
            return (city, debug) if return_debug else city

    debug["selected_source"] = "none"
    return ("N/A", debug) if return_debug else "N/A"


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
            
            # Consignee City will be finalized after all metadata extraction
            # (so state/office/beneficiary context can be used safely).
            pdf_info["Consignee City"] = "N/A"
                
            # Debug: Show office/organisation names for fallback reference
            
            # 🔥 COMPREHENSIVE SINGLE-PASS PDF PROCESSING
            
            spec_link = None
            boq_link = None
            atc_link = None
            atc_text = ""
            capture = False
            capture_additional = False
            additional_links = []
            additional_base_url = None
            pending_pre_bid_header = False
            saw_pre_bid_section = False
            current_financial_section = ""
            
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
                        if "pre bid detail" in lower or "pre bid detail(s)" in lower:
                            saw_pre_bid_section = True
                        
                        # Start capturing when ATC heading is found
                        # Do not continue here so we still process links on the same page.
                        if "buyer added bid specific atc" in lower:
                            capture = True
                        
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
                                    break

                        current_financial_section = _extract_financial_details_from_text(
                            text_content, current_financial_section, pdf_info
                        )

                        # Capture Additional Qualification/Data Required section links
                        section_markers = [
                            "additional qualification/data required",
                            "additional qualification",
                            "data required",
                            "अतिरिक्त योग्यता",
                            "आवश्यक डेटा",
                            "additional qualification/data",
                        ]
                        # Detect section start
                        if any(m in lower for m in section_markers):
                            capture_additional = True

                        if capture_additional:
                            # Stop capturing when a new numbered section likely starts
                            if re.search(r"^\s*\d+\.\s", text_content, re.MULTILINE) and any(m in lower for m in section_markers) is False:
                                capture_additional = False
                            else:
                                # Extract URLs and filenames ending with common doc extensions
                                for match in re.findall(r"(https?://[^\s\)\]]+)", text_content):
                                    additional_links.append(match.rstrip(".,;"))
                                for match in re.findall(r"\b[\w\-\(\)]+?\.(pdf|docx|xlsx|xls|csv)\b", text_content, re.I):
                                    # match is extension; extract full token with extension
                                    token_matches = re.findall(r"\b[\w\-\(\)]+?\." + match + r"\b", text_content, re.I)
                                    additional_links.extend(token_matches)

                        # Extract Participation restricted to Government seller
                        if "Participation restricted to Government seller" not in pdf_info:
                            pr_match = re.search(
                                r"Participation\s*restricted\s*to\s*Government\s*seller\s*[:\\-]?\s*([^\r\n]+)",
                                text_content,
                                re.I
                            )
                            if pr_match:
                                pdf_info["Participation restricted to Government seller"] = clean_text(pr_match.group(1))
                            else:
                                # Fallback: find line and use the next non-empty line
                                lines = [clean_text(l) for l in (text_content or "").splitlines() if clean_text(l)]
                                for idx, line in enumerate(lines):
                                    if re.search(r"Participation\s*restricted\s*to\s*Government\s*seller", line, re.I):
                                        if idx + 1 < len(lines):
                                            pdf_info["Participation restricted to Government seller"] = lines[idx + 1]
                                        else:
                                            pdf_info["Participation restricted to Government seller"] = ""
                                        break
                        
                        # Extract Primary Product Category
                        if "GeM Primary Product Category" not in pdf_info:
                            primary_category_match = re.search(r"Primary\s*Product\s*Category.*?([\w\s]+?)(?:\n|$)", text_content, re.IGNORECASE)
                            if primary_category_match:
                                pdf_info["GeM Primary Product Category"] = clean_text(primary_category_match.group(1))
                        
                        # Extract Relevant Categories
                        if "GeM Relevant Categories" not in pdf_info:
                            relevant_categories_match = re.search(r"Relevant\s*Categories\s*selected\s*for\s*notification.*?([\w\s,;]+?)(?:\n[A-Z]|$)", text_content, re.IGNORECASE)
                            if relevant_categories_match:
                                relevant_text = clean_text(relevant_categories_match.group(1))
                                categories = [cat.strip() for cat in re.split(r'[,;]', relevant_text) if cat.strip()]
                                pdf_info["GeM Relevant Categories"] = "; ".join(categories)
                        
                        # Extract Search Keyword
                        if "GeM Search Keyword" not in pdf_info:
                            search_keyword_match = re.search(r"(?:GeMARPTS\s*searched\s*strings|Searched\s*Strings\s*used\s*in\s*GeMARPTS).*?([\w\s]+?)(?:\n|$)", text_content, re.IGNORECASE)
                            if search_keyword_match:
                                pdf_info["GeM Search Keyword"] = clean_text(search_keyword_match.group(1))
                        
                        # Extract BOQ Title
                        if "BOQ Title" not in pdf_info:
                            boq_title_match = re.search(r"BOQ\s*Title.*?([\w\s]+?)(?:\n|$)", text_content, re.IGNORECASE)
                            if boq_title_match:
                                pdf_info["BOQ Title"] = clean_text(boq_title_match.group(1))
                        

                        
                        # Extract various other fields
                        if "Searched Strings used in GeMARPTS" not in pdf_info:
                            searched_strings_match = re.search(r"Searched\s*Strings\s*used\s*in\s*GeMARPTS[^\w]*([^\n\r]+)", text_content, re.IGNORECASE)
                            if searched_strings_match:
                                pdf_info["Searched Strings used in GeMARPTS"] = clean_text(searched_strings_match.group(1))
                        
                        if "Searched Result generated in GeMARPTS" not in pdf_info:
                            searched_result_match = re.search(r"Searched\s*Result\s*generated\s*in\s*GeMARPTS[^\w]*([^\n\r]+)", text_content, re.IGNORECASE)
                            if searched_result_match:
                                pdf_info["Searched Result generated in GeMARPTS"] = clean_text(searched_result_match.group(1))
                        
                        if "Relevant Categories selected for notification" not in pdf_info:
                            relevant_categories_match2 = re.search(r"Relevant\s*Categories\s*selected\s*for\s*notification[^\w]*([^\n\r]+(?:\n[^\n\r]+)*?)(?=\n\s*[A-Z]|$)", text_content, re.IGNORECASE)
                            if relevant_categories_match2:
                                relevant_text2 = clean_text(relevant_categories_match2.group(1))
                                categories2 = [cat.strip() for cat in re.split(r'[,;]', relevant_text2) if cat.strip()]
                                pdf_info["Relevant Categories selected for notification"] = "; ".join(categories2)
                        
                        # Extract Bid Start Date from first page
                        if page.page_number == 1 and "Bid Start Date" not in pdf_info:
                            date_match = re.search(r"Dated:\s*(\d{2}-\d{2}-\d{4})", text_content, re.I)
                            if date_match:
                                pdf_info["Bid Start Date"] = date_match.group(1)
                        
                        # Extract EMD and EPBG details from tables
                        try:
                            tables = page.extract_tables()
                            if tables:
                                for table in tables:
                                    if not table:
                                        continue
                                    if "Pre Bid Detail" not in pdf_info:
                                        pre_bid_detail = _extract_pre_bid_from_table(table)
                                        if pre_bid_detail:
                                            pdf_info["Pre Bid Detail"] = pre_bid_detail
                                            pending_pre_bid_header = False
                                        elif pending_pre_bid_header and _is_pre_bid_value_row(table[0] if table else None):
                                            pdf_info["Pre Bid Detail"] = _format_pre_bid_detail(table[0][0], table[0][1])
                                            pending_pre_bid_header = False
                                        elif any(_is_pre_bid_header_row(row or []) for row in table):
                                            pending_pre_bid_header = True
                                    for row in table:
                                        if not row or len(row) < 2: continue
                                        k, v = clean_text(row[0]), clean_text(row[1])
                                        current_financial_section = _extract_financial_table_row(
                                            row, current_financial_section, pdf_info
                                        )
                                        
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

                        # Track base URL for additional qualification documents (biddoc folder)
                        if "bidplus.gem.gov.in/resources/" in u and "/biddoc/" in u:
                            base = uri.rsplit("/", 1)[0] + "/"
                            additional_base_url = base
                                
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
                                
                        # FINAL RULE - ATC FILE (support multiple GeM URL patterns)
                        elif (
                            not atc_link
                            and (
                                "fulfilment.gem.gov.in" in u
                                or ("atc" in u and "gem.gov.in" in u)
                                or ("buyer_added_bid_specific_atc" in u and "gem.gov.in" in u)
                                or ("additional" in u and "terms" in u and "gem.gov.in" in u)
                            )
                        ):
                            atc_link = uri

                # FINAL assignment - no defaults
                if spec_link:
                    pdf_info["Specification Document"] = spec_link
                if boq_link:
                    pdf_info["BOQ Detail Document"] = boq_link
                
                # ATC fallback: if hyperlink not captured, try extracting URL from ATC text block
                if not atc_link and atc_text.strip():
                    atc_text_url = re.search(r"https?://[^\s)>\]}]+", atc_text, re.IGNORECASE)
                    if atc_text_url:
                        atc_link = atc_text_url.group(0).rstrip(".,;")

                if atc_link:
                    pdf_info["Buyer Added Bid Specific ATC"] = atc_link
                elif atc_text.strip():
                    pdf_info["Buyer Added Bid Specific ATC"] = clean_text(atc_text)

                if "Pre Bid Detail" not in pdf_info and atc_text.strip() and not saw_pre_bid_section:
                    pre_bid_detail = extract_pre_bid_detail(atc_text)
                    if pre_bid_detail:
                        pdf_info["Pre Bid Detail"] = pre_bid_detail

                if additional_links:
                    # If we didn't capture a base URL earlier, try to infer it from any full links we already have
                    if not additional_base_url:
                        for link in additional_links:
                            if re.match(r"^https?://", link, re.I) and "/biddoc/" in link:
                                additional_base_url = link.rsplit("/", 1)[0] + "/"
                                break

                    # de-dup while preserving order
                    seen = set()
                    ordered = []
                    for link in additional_links:
                        normalized = link
                        if not re.match(r"^https?://", normalized, re.I) and additional_base_url:
                            normalized = additional_base_url + normalized.lstrip("/")
                        if normalized in seen:
                            continue
                        seen.add(normalized)
                        ordered.append(normalized)
                    pdf_info["Additional Qualification/Data Required"] = "; ".join(ordered)
            except Exception as e:
                print(f"Warning: Could not extract hyperlinks: {e}")
                # No default values set - fields remain empty
                
            # Final strict consignee city resolution (no garbage office strings)
            try:
                pdf_info["Consignee City"] = extract_consignee_city_from_pdf(pdf, pdf_info)
                if not pdf_info["Consignee City"]:
                    pdf_info["Consignee City"] = "N/A"
            except Exception as e:
                print(f"Warning: Could not finalize consignee city: {e}")
                pdf_info["Consignee City"] = "N/A"

            # No default values assigned - only insert actual PDF extracted data
            # Fields will remain empty/NULL if not found in PDF
                    
            return pdf_info
    except Exception as e:
        print(f"Error extracting PDF data: {e}")
        # Return empty dict when PDF parsing fails - no default values
        return {}


def clean_text(text):
    if not text: return ""
    text = re.sub(r'[^\x00-\x7F]+', ' ', str(text))
    return " ".join(text.split()).strip()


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
        db_column = PDF_TO_DB_MAP.get(column, column.lower().replace(" ", "_").replace("/", "_").replace("(", "").replace(")", "").replace("-", ""))
        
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
