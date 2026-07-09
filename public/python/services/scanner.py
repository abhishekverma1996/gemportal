"""
Bid scanning services for GeM Insights API
"""
from playwright.sync_api import sync_playwright
import pandas as pd
import requests
import re
import time
import logging
import json
from datetime import datetime, timezone
from typing import List, Optional

from services.pdf_parser import get_pdf_data, map_pdf_to_db_fields
from services.database import DB_MANAGER

# Import helper functions
from utils.helpers import fix_gem_url

# Import extension decision logic
from utils.helpers import decide_extension_state, _parse_dt

# Import keyword functions
from api.routes.keywords import get_all_keywords_from_database, save_keywords_to_database

# Import seller eligibility function
from utils.helpers import determine_seller_eligibility

# Note: scan_state and scan_lock will be passed from the scan route
# to ensure shared state between the route and scanner service

logger = logging.getLogger(__name__)


def _extract_total_pages_from_text(text: str) -> Optional[int]:
    """Read GeM pagination summary like: Showing 1 - 10 records of 20 record."""
    if not text:
        return None

    match = re.search(
        r"Showing\s+(\d+)\s*[-–]\s*(\d+)\s+records?\s+of\s+(\d+)\s+records?",
        text,
        re.I,
    )
    if not match:
        match = re.search(
            r"Showing\s+(\d+)\s*[-–]\s*(\d+)\s+records?\s+of\s+(\d+)\s+record",
            text,
            re.I,
        )
    if not match:
        return None

    start = int(match.group(1))
    end = int(match.group(2))
    total_records = int(match.group(3))
    page_size = max(end - start + 1, 1)
    return max((total_records + page_size - 1) // page_size, 1)


def _get_total_pages(page) -> Optional[int]:
    try:
        return _extract_total_pages_from_text(page.inner_text("body"))
    except Exception:
        return None


def _first_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        for item in value:
            text = str(item or "").strip()
            if text:
                return text
        return ""
    return str(value).strip()


def _format_api_datetime(value) -> str:
    raw = _first_text(value)
    if not raw:
        return ""
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed.strftime("%d-%m-%Y %I:%M %p").lstrip("0").replace(" 0", " ")
    except Exception:
        return raw


def _parse_api_datetime(value):
    raw = _first_text(value)
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed
    except Exception:
        return None


def _get_cookie_value(cookies, name: str) -> str:
    for cookie in cookies or []:
        if cookie.get("name") == name:
            return str(cookie.get("value") or "").strip()
    return ""


def _get_csrf_token(page) -> str:
    try:
        token = page.evaluate(
            r"""
            () => {
              const selectors = [
                'input[name="csrf_bd_gem_nk"]',
                'input#csrf_bd_gem_nk',
                'meta[name="csrf_bd_gem_nk"]',
                'meta[name="csrf-token"]',
                'meta[name="csrf"]',
              ];

              for (const selector of selectors) {
                const el = document.querySelector(selector);
                if (el) {
                  const value = (el.value || el.content || el.getAttribute('value') || '').trim();
                  if (value) return value;
                }
              }

              const windowKeys = ['csrf_bd_gem_nk', 'csrfToken', 'csrf_token'];
              for (const key of windowKeys) {
                const value = window[key];
                if (typeof value === 'string' && value.trim()) return value.trim();
              }

              const storageKeys = ['csrf_bd_gem_nk', 'csrfToken', 'csrf_token'];
              for (const key of storageKeys) {
                const localValue = window.localStorage.getItem(key);
                if (localValue && localValue.trim()) return localValue.trim();
                const sessionValue = window.sessionStorage.getItem(key);
                if (sessionValue && sessionValue.trim()) return sessionValue.trim();
              }

              const html = document.documentElement ? document.documentElement.innerHTML : '';
              const patterns = [
                /csrf_bd_gem_nk["']?\s*[:=]\s*["']([^"']+)["']/i,
                /csrfToken["']?\s*[:=]\s*["']([^"']+)["']/i,
                /csrf_token["']?\s*[:=]\s*["']([^"']+)["']/i,
              ];
              for (const pattern of patterns) {
                const match = html.match(pattern);
                if (match && match[1]) return match[1].trim();
              }
              return '';
            }
            """
        )
        return str(token or "").strip()
    except Exception:
        return ""


def _extract_api_text(doc: dict) -> str:
    return _first_text(doc.get("bd_category_name"))


def _is_ra_bid(doc: dict) -> bool:
    bid_no = _first_text(doc.get("b_bid_number")).upper()
    parent_bid_no = _first_text(doc.get("b_bid_number_parent")).upper()

    if parent_bid_no:
        return True
    if "/R/" in bid_no:
        return True
    if _first_text(doc.get("b_bid_to_ra")) in {"1", "true", "True"}:
        return True
    return False


def _fetch_api_bids(session: requests.Session, keyword: str, page_no: int, csrf_token: str):
    payload = {
        "page": page_no,
        "param": {
            "searchBid": keyword,
            "searchType": "fullText",
        },
        "filter": {
            "bidStatusType": "ongoing_bids",
            "byType": "all",
            "highBidValue": "",
            "byEndDate": {"from": "", "to": ""},
            "sort": "Bid-End-Date-Oldest",
        },
    }

    response = session.post(
        "https://bidplus.gem.gov.in/all-bids-data",
        data={
            "payload": json.dumps(payload, separators=(",", ":")),
            "csrf_bd_gem_nk": csrf_token,
        },
        headers={
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Origin": "https://bidplus.gem.gov.in",
            "Referer": "https://bidplus.gem.gov.in/all-bids",
            "X-Requested-With": "XMLHttpRequest",
        },
        timeout=60,
    )
    response.raise_for_status()
    data = response.json()
    root = (data or {}).get("response") or {}
    docs = (root.get("response") or {}).get("docs") or []
    total_found = int((root.get("response") or {}).get("numFound") or 0)
    return docs, total_found


def _doc_to_scan_row(doc: dict, keyword: str) -> dict:
    bid_no = _first_text(doc.get("b_bid_number")) or _first_text(doc.get("bid_no"))
    doc_id = _first_text(doc.get("id")) or _first_text(doc.get("b_id"))
    start_dt = _format_api_datetime(doc.get("final_start_date_sort"))
    end_dt = _format_api_datetime(doc.get("final_end_date_sort"))
    item_title = _first_text(doc.get("bbt_title")) or _first_text(doc.get("bd_category_name"))

    return {
        "Keyword": keyword,
        "Bid No": bid_no,
        "Score": 10,
        "Document Link": f"https://bidplus.gem.gov.in/showbidDocument/{doc_id}" if doc_id else "",
        "End Date": end_dt or start_dt,
        "Item Category": item_title,
        "Total Quantity": _first_text(doc.get("b_total_quantity")),
        "Ministry/State Name": _first_text(doc.get("ba_official_details_minName")),
        "Department Name": _first_text(doc.get("ba_official_details_deptName")),
        "Organisation Name": _first_text(doc.get("ba_official_details_orgName")),
        "Office Name": _first_text(doc.get("ba_official_details_officeName")),
        "Bid Start Date/Time": start_dt,
        "Bid Opening Date/Time": start_dt,
        "Bid End Date/Time": end_dt,
        "api_text": _extract_api_text(doc),
    }


def _reset_scan_state(browser, scan_state, scan_lock, status: str, message: str):
    browser.close()
    with scan_lock:
        scan_state["status"] = status
        scan_state["message"] = message
        scan_state["completed_at"] = datetime.now().isoformat()


def _set_scan_progress(scan_state, scan_lock, message: str):
    with scan_lock:
        scan_state["progress"] = message


def _extract_label_value(text: str, label: str) -> str:
    pattern = rf"{re.escape(label)}[:\s]*([^\n]+)"
    match = re.search(pattern, text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return ""


def _extract_department_info(card, page, text: str):
    ministry = ""
    department = ""
    organisation = ""
    office = ""

    try:
        dept_div = card.query_selector('.col-md-5')
        if dept_div:
            dept_text = dept_div.inner_text()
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

            if len(dept_lines) >= 1:
                ministry = dept_lines[0].replace('Department Name And Address:', '').strip()
            if len(dept_lines) >= 2:
                department = dept_lines[1].strip()
            if len(dept_lines) >= 3:
                organisation = dept_lines[2].strip()
            if len(dept_lines) >= 4:
                office = dept_lines[3].strip()

            if not organisation or not office:
                org_match = re.search(r'(?:Organisation|Organization)[:\s]*([^\n]+)', dept_text, re.IGNORECASE)
                if org_match:
                    organisation = org_match.group(1).strip()

                office_match = re.search(r'(?:Office|Unit)[:\s]*([^\n]+)', dept_text, re.IGNORECASE)
                if office_match:
                    office = office_match.group(1).strip()
    except Exception as e:
        logger.warning("Could not extract department info: %s", e)
        dept_label = card.query_selector("text=Department Name And Address:")
        if dept_label:
            try:
                parent_div = dept_label.query_selector("xpath=../following-sibling::div")
                if not parent_div:
                    try:
                        parent_elem = page.evaluate_handle("el => document.querySelector('.col-md-5')")
                        if parent_elem:
                            container_text = page.locator('.col-md-5').inner_text(timeout=5000) if page.locator('.col-md-5').count() > 0 else ''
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

    return ministry, department, organisation, office


def _extract_start_datetime(card, text: str) -> str:
    start_dt = ""
    start_el = card.query_selector("span.start_date")
    if start_el:
        start_dt = start_el.inner_text().strip()
    else:
        try:
            start_date_match = re.search(r'Start Date:[\s\S]*?([\d]{2}-[\d]{2}-[\d]{4}[\s\d:AMP]+)', text)
            if start_date_match:
                start_dt = start_date_match.group(1).strip()
        except:
            pass
    return start_dt


def _extract_end_datetime(card, text: str, date_str: str) -> str:
    end_dt_full = ""
    end_el = card.query_selector("span.end_date")
    if end_el:
        end_dt_full = end_el.inner_text().strip()
    else:
        try:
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
                    break
            else:
                end_date_match = re.search(r'End Date:[\s\S]*?([\d]{2}-[\d]{2}-[\d]{4})', text)
                if end_date_match:
                    end_dt_full = end_date_match.group(1).strip()
        except Exception:
            end_dt_full = ""

    if end_dt_full and re.match(r'^\d{2}-\d{2}-\d{4}\s+\d{1,2}:\d{2}$', end_dt_full):
        try:
            mer_match = re.search(
                r'End Date:[\s\S]*?(\d{2}-\d{2}-\d{4}\s+\d{1,2}:\d{2})\s*(AM|PM)',
                text,
                re.I
            )
            if mer_match:
                dt_part = mer_match.group(1).strip()
                meridiem = mer_match.group(2).upper()
                if dt_part == end_dt_full:
                    end_dt_full = f"{end_dt_full} {meridiem}"
        except Exception:
            pass

    return end_dt_full


def _page_has_no_results(page, cards_count: int = 0) -> bool:
    """Detect empty search result states after a successful 200 OK page load."""
    try:
        if cards_count > 0:
            return False

        body_text = page.inner_text("body") if page else ""
        text = body_text.lower()
        return any(
            marker in text
            for marker in (
                "no bid found",
                "no bids found",
                "no result",
                "no results",
                "no record found",
                "no records found",
                "no data found",
            )
        )
    except Exception:
        return cards_count == 0

# ================= WEBSITE AVAILABILITY CHECK =================
def check_gem_availability(page):
    """Check if GeM website is available by navigating to the main page"""
    try:
        # Navigate to the main page and check for successful response
        page.goto("https://bidplus.gem.gov.in/all-bids", timeout=15000)
        
        # Wait for some basic elements to load to confirm page is working
        page.wait_for_selector("input[type='search'], .search-box, .bid-search", timeout=10000)
        
        # Check if we can see the search bar or bid listings
        search_input = page.query_selector("input[type='search']")
        if search_input:
            return True
        
        # Alternative check for bid listing elements
        bid_cards = page.query_selector_all("div.card, .bid-list-item")
        if bid_cards:
            return True
        
        return True  # If we reached here, basic page is accessible
        
    except Exception as e:
        logger.warning("GeM website availability check failed: %s", e)
        return False


def run_scan(keywords: List[str], user_id: int, use_previous_keywords: bool = False, stop_event=None, scan_state=None, scan_lock=None):
    """Background scanning task"""
    # Note: scan_state is passed as parameter, no need for global declaration
    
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
        
        # Treat direct GeM bid-number searches as force-relevant targets for this run.
        direct_bid_targets = {
            str(k).strip().upper()
            for k in processed_keywords
            if str(k).strip().upper().startswith("GEM/") and "/B/" in str(k).strip().upper()
        }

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
            
            # Check if scan should be stopped
            if stop_event and stop_event.is_set():
                _reset_scan_state(browser, scan_state, scan_lock, "idle", "Scan stopped by user")
                return
            
            # Check if GeM website is available before proceeding with scan
            with scan_lock:
                scan_state["progress"] = "Checking GeM website availability..."
            
            if not check_gem_availability(page):
                browser.close()
                with scan_lock:
                    scan_state["status"] = "error"
                    scan_state["message"] = "GeM website is currently unavailable. Please try again later."
                    scan_state["completed_at"] = datetime.now().isoformat()
                return  # Exit the scan function without making any database changes
            
            logger.info("GeM website is available. Proceeding with scan.")

            cookies = context.cookies()
            csrf_token = _get_csrf_token(page)
            if not csrf_token:
                raise RuntimeError("Missing GeM CSRF token")

            session = requests.Session()
            session.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json, text/plain, */*",
                "Referer": "https://bidplus.gem.gov.in/all-bids",
                "Origin": "https://bidplus.gem.gov.in",
                "X-Requested-With": "XMLHttpRequest",
            })
            for cookie in cookies:
                session.cookies.set(cookie.get("name", ""), cookie.get("value", ""))
            
            for kw_idx, kw in enumerate(keywords):
                # Check if scan should be stopped
                if stop_event and stop_event.is_set():
                    _reset_scan_state(browser, scan_state, scan_lock, "idle", "Scan stopped by user")
                    return
                
                with scan_lock:
                    scan_state["progress"] = f"Searching keyword: {kw} ({kw_idx + 1}/{len(keywords)})"

                try:
                    docs, total_found = _fetch_api_bids(session, kw, 1, csrf_token)
                except Exception as api_error:
                    logger.warning("API search failed for keyword '%s': %s", kw, api_error)
                    continue

                total_pages = max((total_found + 9) // 10, 1) if total_found else 0
                if total_pages:
                    logger.debug("Keyword '%s' total pages detected: %s", kw, total_pages)

                seen_bid_nos = set()
                for p_num in range(1, total_pages + 1):
                    if stop_event and stop_event.is_set():
                        _reset_scan_state(browser, scan_state, scan_lock, "idle", "Scan stopped by user")
                        return

                    with scan_lock:
                        scan_state["progress"] = f"Keyword '{kw}' - API page {p_num}/{total_pages}"

                    try:
                        page_docs = docs if p_num == 1 else _fetch_api_bids(session, kw, p_num, csrf_token)[0]
                    except Exception as api_page_error:
                        logger.warning("API page fetch failed for keyword '%s' page %s: %s", kw, p_num, api_page_error)
                        break

                    if not page_docs:
                        break

                    for doc in page_docs:
                        if stop_event and stop_event.is_set():
                            _reset_scan_state(browser, scan_state, scan_lock, "idle", "Scan stopped by user")
                            return

                        if _is_ra_bid(doc):
                            continue

                        api_row = _doc_to_scan_row(doc, kw)
                        bid_no = api_row.get("Bid No", "")
                        if not bid_no or bid_no in seen_bid_nos:
                            continue
                        seen_bid_nos.add(bid_no)

                        bid_end_dt = _parse_api_datetime(doc.get("final_end_date_sort"))
                        if bid_end_dt and bid_end_dt < TODAY:
                            continue

                        api_text = api_row.pop("api_text", "")
                        matched_keywords = []
                        text_lower = api_text.lower()
                        for keyword in all_keywords:
                            if keyword.lower() in text_lower:
                                matched_keywords.append(keyword)

                        is_direct_bid_match = bid_no.strip().upper() in direct_bid_targets
                        score = 20 if (matched_keywords or is_direct_bid_match) else 10
                        api_row["Score"] = score
                        api_row["Keyword"] = kw
                        api_row["End Date"] = api_row.get("Bid End Date/Time") or api_row.get("End Date") or ""

                        all_bids_list.append(api_row.copy())
                        if matched_keywords or is_direct_bid_match:
                            relevant_bids_list.append(api_row.copy())

                continue
                
                try:
                    page.goto("https://bidplus.gem.gov.in/all-bids", timeout=60000)
                    page.fill("input[type='search']", kw)
                    page.keyboard.press("Enter")
                    import time
                    time.sleep(6)
                except Exception:
                    continue
                
                p_num = 1
                total_pages = _get_total_pages(page)
                if total_pages:
                    logger.debug("Keyword '%s' total pages detected: %s", kw, total_pages)
                seen_page_signatures = set()
                while True:
                    # Check if scan should be stopped
                    if stop_event and stop_event.is_set():
                        _reset_scan_state(browser, scan_state, scan_lock, "idle", "Scan stopped by user")
                        return
                    
                    if total_pages is None:
                        total_pages = _get_total_pages(page)
                        if total_pages:
                            logger.debug("Keyword '%s' total pages detected: %s", kw, total_pages)

                    with scan_lock:
                        if total_pages:
                            scan_state["progress"] = f"Keyword '{kw}' - Page {p_num}/{total_pages}"
                        else:
                            scan_state["progress"] = f"Keyword '{kw}' - Page {p_num}"
                    
                    try:
                        page.wait_for_selector("div.card", timeout=30000)
                    except Exception as e:
                        logger.warning("Could not find cards on page %s: %s", p_num, e)
                        retry_success = False
                        # Refresh current page and retry once
                        try:
                            logger.debug("Refreshing page %s for keyword '%s' and retrying.", p_num, kw)
                            page.reload(timeout=60000)
                            page.wait_for_selector("input[type='search']", timeout=15000)
                            page.fill("input[type='search']", kw)
                            page.keyboard.press("Enter")
                            time.sleep(6)
                            # Navigate back to the same page number
                            if p_num > 1:
                                for _ in range(1, p_num):
                                    next_btn = page.query_selector("a.page-link.next")
                                    if not next_btn:
                                        break
                                    next_btn.click()
                                    time.sleep(4 + (p_num % 2))
                            # After refresh, try again on the same page
                            page.wait_for_selector("div.card", timeout=30000)
                            retry_success = True
                        except Exception as retry_error:
                            logger.warning("Retry failed on page %s: %s", p_num, retry_error)
                        if not retry_success:
                            if _page_has_no_results(page):
                                logger.info("No results found for keyword '%s' on page %s. Moving to next keyword.", kw, p_num)
                                break
                            if p_num == 1:
                                logger.info("No cards found for keyword '%s' on first page. Moving to next keyword.", kw)
                                break
                            continue
                    
                    cards = page.query_selector_all("div.card")
                    if not cards:
                        logger.info("No cards returned for keyword '%s' on page %s. Moving to next keyword.", kw, p_num)
                        break

                    page_bid_nos = []
                    for card_for_signature in cards:
                        signature_text = card_for_signature.inner_text()
                        signature_match = re.search(r"(GEM/[^\s]+)", signature_text)
                        if signature_match:
                            page_bid_nos.append(signature_match.group(1))

                    page_signature = tuple(page_bid_nos)
                    if page_signature and page_signature in seen_page_signatures:
                        logger.debug("Stopping keyword '%s' at page %s: repeated page results detected.", kw, p_num)
                        break
                    if page_signature:
                        seen_page_signatures.add(page_signature)

                    
                    for card in cards:
                        text = card.inner_text()
                        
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
                                    continue
                            except Exception as e:
                                logger.warning("Could not parse date '%s': %s", date_str, e)
                                date_str = "N/A"
                        else:
                            date_str = "N/A"
                        
                        # Simple Bid No extraction - always starts with GEM/
                        bid_match = re.search(r"(GEM/[^\s]+)", text)
                        if not bid_match:
                            logger.warning("Could not extract Bid No from text: %s...", text[:200])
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
                        item_match_text = ""
                        if item_el:
                            try:
                                # Prefer full text from data-content if available (avoids truncation).
                                link_el = item_el.query_selector("a")
                                if link_el:
                                    data_content = link_el.get_attribute("data-content") or ""
                                    original_title = link_el.get_attribute("data-original-title") or ""
                                    if data_content.strip():
                                        item = data_content.strip()
                                    elif original_title.strip():
                                        item = original_title.strip()
                                    else:
                                        raise ValueError("Empty item attributes")

                                    item_match_text = " ".join(
                                        part.strip()
                                        for part in (data_content, original_title, item)
                                        if part and part.strip()
                                    )
                                else:
                                    raise ValueError("No item link")
                            except:
                                try:
                                    # Extract text after 'Items:'
                                    full_text = item_el.inner_text()
                                    # Split by 'Items:' and get the value part
                                    parts = full_text.split('Items:')
                                    if len(parts) > 1:
                                        item = parts[1].replace('&nbsp;', ' ').strip()
                                        item_match_text = item
                                except:
                                    # Fallback to original method
                                    full_text = item_el.inner_text()
                                    item = full_text.replace('Items:', '').replace('&nbsp;', ' ').strip()
                                    item_match_text = item
                        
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
                        ministry, department, organisation, office = _extract_department_info(card, page, text)
                        
                        # Extract start date/time
                        start_dt = _extract_start_datetime(card, text)
                        
                        # Extract end date/time with time component (enhanced)
                        end_dt_full = _extract_end_datetime(card, text, date_str)
                        
                        link_el = card.query_selector("p.bid_no a")
                        raw_url = link_el.get_attribute("href") if link_el else ""
                        
                        # Find ALL matching keywords in the bid text (include full Items text)
                        matched_keywords = []
                        text_lower = f"{text} {item} {item_match_text}".lower()
                        for keyword in all_keywords:
                            if keyword.lower() in text_lower:
                                matched_keywords.append(keyword)
                        
                        # EXCEL-STYLE LOGIC: Store ALL bids in all_bids table
                        # But only store relevant bids (keyword matches) in bids table
                        
                        bid_no = bid_match.group(1)
                        is_direct_bid_match = bid_no.strip().upper() in direct_bid_targets

                        # Calculate score: direct bid search should always be relevant.
                        score = 20 if (matched_keywords or is_direct_bid_match) else 10
                        
                        # ALL_BIDS: Store every bid (HTML data only)
                        all_bids_list.append({
                            "Keyword": kw,
                            "Bid No": bid_no,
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
                        
                        # BIDS (RELEVANT): store keyword matches and direct single-bid searches.
                        if matched_keywords or is_direct_bid_match:
                            relevant_bids_list.append({
                                "Keyword": kw,
                                "Bid No": bid_no,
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
                    
                    if total_pages and p_num >= total_pages:
                        logger.debug("Stopping keyword '%s' at page %s: reached detected total pages (%s).", kw, p_num, total_pages)
                        break

                    next_btn = page.query_selector("a.page-link.next")
                    if not next_btn:
                        logger.debug("Stopping keyword '%s' at page %s: next button not found.", kw, p_num)
                        break

                    try:
                        next_class = (next_btn.get_attribute("class") or "").lower()
                        next_aria_disabled = (next_btn.get_attribute("aria-disabled") or "").lower()
                        parent_class = (
                            page.evaluate(
                                "(el) => el.parentElement ? el.parentElement.className : ''",
                                next_btn,
                            )
                            or ""
                        ).lower()

                        if (
                            "disabled" in next_class
                            or "disabled" in parent_class
                            or next_aria_disabled == "true"
                        ):
                            logger.debug("Stopping keyword '%s' at page %s: next button disabled.", kw, p_num)
                            break

                        previous_signature = page_signature
                        next_btn.click()
                        import time
                        time.sleep(4 + (p_num % 2))  # Sleep 4-5 seconds randomly to avoid detection

                        next_cards = page.query_selector_all("div.card")
                        next_page_bid_nos = []
                        for next_card in next_cards:
                            next_text = next_card.inner_text()
                            next_match = re.search(r"(GEM/[^\s]+)", next_text)
                            if next_match:
                                next_page_bid_nos.append(next_match.group(1))

                        next_signature = tuple(next_page_bid_nos)
                        if previous_signature and next_signature and next_signature == previous_signature:
                            logger.debug("Stopping keyword '%s' at page %s: next click did not advance results.", kw, p_num)
                            break

                        p_num += 1
                    except Exception as page_error:
                        logger.debug("Stopping keyword '%s' at page %s: next click failed: %s", kw, p_num, page_error)
                        break
            
            # FINAL PROCESSING: Save and Update Bids
            with scan_lock:
                scan_state["progress"] = "Saving results to database..."

            # 1. Save ALL scanned bids to all_bids table (HTML data only)
            if all_bids_list:
                df_all = pd.DataFrame(all_bids_list)
                DB_MANAGER.save_all_bids(df_all, user_id)

            # 2. Process Relevant Bids (HTML + PDF + Extension Logic)
            new_bids_count = 0
            updated_bids_count = 0
            if relevant_bids_list:
                session = requests.Session()
                for cookie in context.cookies():
                    session.cookies.set(cookie.get('name', ''), cookie.get('value', ''))
                
                for i, row in enumerate(relevant_bids_list, 1):
                    bid_no = row["Bid No"]
                    with scan_lock:
                        scan_state["progress"] = f"Processing relevant bid {i}/{len(relevant_bids_list)}: {bid_no}"

                    try:
                        # Check if bid already exists in database
                        existing_bid = DB_MANAGER.get_bid_by_no(bid_no)
                        is_update = existing_bid is not None
                        
                        # Check if we need to process this bid
                        # Process if: last_seen_date is not today AND bid is not Expired
                        today_date = datetime.now().strftime('%d-%m-%Y')
                        needs_processing = False
                        
                        if is_update:
                            last_seen = existing_bid.get("last_seen_date", "")
                            bid_status = existing_bid.get("bid_status", "New")
                            
                            # Extract just the date part from last_seen_date (could be datetime or date string)
                            if last_seen:
                                # If it's a datetime, extract date part
                                if isinstance(last_seen, datetime):
                                    last_seen_date_only = last_seen.strftime('%d-%m-%Y')
                                else:
                                    # If it's a string, try to extract date part
                                    last_seen_str = str(last_seen).split(' ')[0] if ' ' in str(last_seen) else str(last_seen)
                                    # Convert from YYYY-MM-DD to DD-MM-YYYY for comparison
                                    try:
                                        dt = datetime.strptime(last_seen_str, '%Y-%m-%d')
                                        last_seen_date_only = dt.strftime('%d-%m-%Y')
                                    except:
                                        last_seen_date_only = last_seen_str
                            else:
                                last_seen_date_only = ""
                            
                            # Process if last_seen_date is not today AND not Expired
                            if last_seen_date_only != today_date and bid_status != "Expired":
                                needs_processing = True
                        else:
                            # New bid
                            needs_processing = True
                        
                        if is_update and not needs_processing:
                            # Already processed today, skip
                            continue
                        
                        if is_update and needs_processing:
                            updated_bids_count += 1
                            # UPDATE CASE: Only update HTML fields, skip PDF processing
                            with scan_lock:
                                scan_state["progress"] = f"Updating HTML data for bid {i}/{len(relevant_bids_list)}: {bid_no}"
                            
                            # Use existing bid data and only update HTML fields
                            final_bid = existing_bid.copy()
                            # Update mutable HTML fields
                            final_bid.update({
                                "keyword": row["Keyword"],
                                "score": row["Score"],
                                "end_date": row["End Date"],
                                "bid_start_datetime": row["Bid Start Date/Time"],
                                "ministry_state_name": row["Ministry/State Name"],
                                "department_name": row["Department Name"],
                                "organisation_name": row["Organisation Name"],
                                "office_name": row["Office Name"],
                                "total_quantity": row["Total Quantity"],
                                "item_category": row["Item Category"],
                                "last_seen_date": datetime.now().strftime('%d-%m-%Y'),
                                "user_id": user_id
                            })
                        else:
                            # NEW BID CASE or RE-PROCESS CASE: Process both HTML and PDF data
                            if not is_update:
                                new_bids_count += 1
                            
                            with scan_lock:
                                scan_state["progress"] = f"Processing PDF for bid {i}/{len(relevant_bids_list)}: {bid_no}"
                            
                            # Check if we have existing PDF data
                            if is_update and existing_bid.get("pdf_processed", False):
                                # Use existing PDF data, just update HTML fields
                                final_bid = existing_bid.copy()
                                final_bid.update({
                                    "keyword": row["Keyword"],
                                    "score": row["Score"],
                                    "end_date": row["End Date"],
                                    "bid_start_datetime": row["Bid Start Date/Time"],
                                    "ministry_state_name": row["Ministry/State Name"],
                                    "department_name": row["Department Name"],
                                    "organisation_name": row["Organisation Name"],
                                    "office_name": row["Office Name"],
                                    "total_quantity": row["Total Quantity"],
                                    "item_category": row["Item Category"],
                                    "last_seen_date": datetime.now().strftime('%d-%m-%Y'),
                                    "user_id": user_id
                                })
                            else:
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
                        
                        # Get existing DB state for extension logic
                        db_end_dt = None
                        db_ext_count = 0
                        db_status = "New"
                        
                        if existing_bid:
                            db_end_dt = existing_bid.get("end_date")
                            db_ext_count = existing_bid.get("extension_count", 0)
                            db_status = existing_bid.get("bid_status", "New")
                        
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
                        
                        # 🔥 FIXED: Use actual DB state instead of None for extension detection
                        # This ensures proper extension counting and status updates
                        ext_result = decide_extension_state(
                            pdf_end_dt=pdf_baseline,
                            html_end_dt=html_datetime_str,
                            db_end_dt=db_end_dt,                 # ✅ REAL DB VALUE
                            db_extension_count=db_ext_count,
                            db_status=db_status
                        )
                        
                        final_bid['bid_status'] = ext_result['bid_status']
                        final_bid['extension_count'] = ext_result['extension_count']

                        # E. Save/Update based on whether it's new or existing
                        if is_update:
                            # UPDATE CASE: Only update HTML fields using update_scan_bid_html
                            logger.info(
                                "Updating bid %s: status=%s, extensions=%s",
                                bid_no,
                                ext_result["bid_status"],
                                ext_result["extension_count"],
                            )
                            DB_MANAGER.update_scan_bid_html(
                                bid_no=bid_no,
                                new_status=ext_result['bid_status'],
                                extension_count=ext_result['extension_count'],
                                new_end_date=html_current_datetime,
                                verification_status='Verified',
                                last_seen_date=final_bid['last_seen_date']
                            )
                            # Also update other mutable fields through save_full_bid
                            DB_MANAGER.save_full_bid(final_bid)
                        else:
                            # NEW BID CASE: Full save including PDF data
                            logger.info(
                                "Saving new bid %s: status=%s, extensions=%s",
                                bid_no,
                                ext_result["bid_status"],
                                ext_result["extension_count"],
                            )
                            DB_MANAGER.save_full_bid(final_bid)
                            
                            # Also update HTML fields for consistency
                            DB_MANAGER.update_scan_bid_html(
                                bid_no=bid_no,
                                new_status=ext_result['bid_status'],
                                extension_count=ext_result['extension_count'],
                                new_end_date=html_current_datetime,
                                verification_status='Verified',
                                last_seen_date=final_bid['last_seen_date']
                            )
                            
                    except Exception as e:
                        logger.exception("Error processing relevant bid %s", bid_no)
                        # Continue to next bid even if this one fails
                        continue

            # 3. Mark bids as expired if they are in the database but not found in the current scan
            # Only run this if the scan was successful (website was available)
            if all_bids_list is not None and len(all_bids_list) > 0:  # This indicates the scan ran successfully and found bids
                # Create a set of bid numbers found in the current scan
                found_bid_nos = set()
                for bid_data in all_bids_list:
                    bid_no = bid_data.get("Bid No", "")
                    if bid_no:
                        found_bid_nos.add(bid_no)
                
                # Get all bids from database for this user
                db_bids_df = DB_MANAGER.get_all_bids(user_id)
                
                if not db_bids_df.empty:
                    expired_count = 0
                    # Only mark as expired the bids that were originally found with the same keyword
                    for _, db_bid in db_bids_df.iterrows():
                        db_bid_no = db_bid.get("bid_no", "")
                        if db_bid_no and db_bid_no not in found_bid_nos:
                            # Check if bid is already expired - don't update again
                            current_status = db_bid.get("bid_status", "New")
                            if current_status == "Expired":
                                continue
                            
                            # Only mark as expired if the bid was originally found with the same keyword
                            # This ensures we don't expire bids from other keywords
                            original_keyword = db_bid.get("keyword", "")
                            # Check if this bid was originally found during a scan with one of our current keywords
                            bid_belongs_to_current_scan = False
                            
                            # Check if this bid's original keyword is in our current processed keywords
                            for current_kw in processed_keywords:
                                if original_keyword.lower() == current_kw.lower():
                                    bid_belongs_to_current_scan = True
                                    break
                            
                            # Only mark as expired if this bid belongs to the current keyword scan
                            if bid_belongs_to_current_scan:
                                # Bid exists in DB but not found in current scan
                                # Expire only if end date is in the past
                                original_end_date = db_bid.get("end_date", "") or db_bid.get("bid_end_datetime", "") or ""
                                end_dt = _parse_dt(original_end_date)
                                if end_dt and end_dt.date() < datetime.now().date():
                                    # Use a safe date format that won't cause conversion issues
                                    safe_last_seen_date = datetime.now().strftime('%Y-%m-%d')

                                    DB_MANAGER.update_scan_bid_html(
                                        bid_no=db_bid_no,
                                        new_status="Expired",
                                        extension_count=db_bid.get("extension_count", 0),
                                        new_end_date=original_end_date,  # Preserve original end_date
                                        verification_status=db_bid.get("verification_status", "Verified"),
                                        last_seen_date=safe_last_seen_date
                                    )
                                    expired_count += 1
                                    logger.info("Marked bid %s as expired (keyword: %s)", db_bid_no, original_keyword)
                    
                    if expired_count > 0:
                        logger.info("Total expired bids marked: %s", expired_count)
                    else:
                        logger.info("No bids marked as expired in this scan")

            # 4. Generate notifications for this user after scan data is finalized
            try:
                DB_MANAGER.connector.execute_non_query(
                    "EXEC dbo.GenerateUserNotifications @user_id = ?",
                    (user_id,)
                )
                logger.info("Notification generation completed for user_id=%s", user_id)
            except Exception as notif_error:
                # Keep scan successful even if notification generation fails
                logger.warning("Notification generation failed for user_id=%s: %s", user_id, notif_error)

            browser.close()
            with scan_lock:
                scan_state["status"] = "completed"
                
                # Provide more informative completion message
                if new_bids_count > 0:
                    scan_state["progress"] = f"Scan completed - {new_bids_count} new bids found, {updated_bids_count} existing bids updated"
                    scan_state["message"] = f"Found {new_bids_count} new bids and updated {updated_bids_count} existing bids."
                elif updated_bids_count > 0:
                    scan_state["progress"] = f"Scan completed - No new bids found, updated {updated_bids_count} existing bids"
                    scan_state["message"] = f"Updated {updated_bids_count} existing bids. No new bids found for these keywords."
                else:
                    scan_state["progress"] = "Scan completed - No changes detected"
                    scan_state["message"] = "No new or updated bids found for these keywords."
                
                scan_state["completed_at"] = datetime.now().isoformat()
    except Exception as e:
        error_msg = str(e)
        logger.exception("CRITICAL ERROR in scan function")
        
        # Provide more descriptive error messages
        if "bid_no" in error_msg.lower() or "bid no" in error_msg.lower():
            error_msg = "Missing or invalid Bid No in scan data. Please check the GeM portal data."
        elif "keyerror" in error_msg.lower():
            error_msg = "Required data field missing in scan results. Please try again."
        elif "timeout" in error_msg.lower():
            error_msg = "Scan timed out. Please try again with fewer pages."
        elif "website is currently unavailable" in error_msg.lower():
            # This error is already handled by the availability check
            return
        else:
            error_msg = f"Scan failed: {error_msg}"
        
        with scan_lock:
            scan_state["status"] = "error"
            scan_state["message"] = error_msg
            scan_state["completed_at"] = datetime.now().isoformat()
            logger.error("SCAN ERROR: %s", error_msg)
