from typing import Dict, List, Optional

import requests
import re
from bs4 import BeautifulSoup


def fetch_bid_result_html(showbid_id: str) -> str:
    url = f"https://bidplus.gem.gov.in/bidding/bid/getBidResultView/{showbid_id}/participated"
    headers = {"User-Agent": "Mozilla/5.0"}
    response = requests.get(url, headers=headers, timeout=20)
    response.raise_for_status()
    return response.text


def _get_status_from_row(row) -> str:
    for td in row.find_all("td"):
        text = td.text.strip()
        if "Disqualified" in text:
            return "Disqualified"
        if "Qualified" in text:
            return "Qualified"
    return "Unknown"


def _get_rank_from_row(row) -> Optional[str]:
    for td in row.find_all("td"):
        text = td.text.strip()
        if text in {"L1", "L2", "L3"}:
            return text
    return None


def parse_bid_result_html(html: str) -> Dict[str, any]:
    soup = BeautifulSoup(html, "html.parser")

    # Bid details section (extract GEM bid number)
    bid_no = None
    bid_title = soup.select_one("#collapseOne .panel-title a")
    if bid_title:
        title_text = bid_title.get_text(" ", strip=True)
        match = re.search(r"\bGEM/\d{4}/[A-Z]/\d+\b", title_text)
        if match:
            bid_no = match.group(0)
    if not bid_no:
        text_blob = soup.get_text(" ", strip=True)
        match = re.search(r"\bGEM/\d{4}/[A-Z]/\d+\b", text_blob)
        if match:
            bid_no = match.group(0)

    # Technical evaluation section
    qualified: List[str] = []
    disqualified: List[str] = []
    technical_rows = soup.select("#collapseTwo table tbody tr")

    technical_map: Dict[str, str] = {}
    for row in technical_rows:
        seller_tag = row.select_one("td.sellername span.cid")
        if not seller_tag:
            continue
        seller = seller_tag.text.strip()
        status = _get_status_from_row(row)
        technical_map[seller] = status
        if status == "Qualified":
            qualified.append(seller)
        elif status == "Disqualified":
            disqualified.append(seller)

    # Financial evaluation section
    financial_rows = soup.select("#collapseThree table tbody tr")
    financial: List[Dict[str, Optional[str]]] = []
    for row in financial_rows:
        cols = row.find_all("td")
        if len(cols) < 2:
            continue
        seller = cols[1].text.strip()
        price_tag = row.select_one(".bid_price")
        price = price_tag.text.strip() if price_tag else None
        rank = _get_rank_from_row(row)
        financial.append({
            "seller": seller,
            "price": price,
            "rank": rank,
        })

    winner_name = None
    for f in financial:
        if f.get("rank") == "L1":
            winner_name = f.get("seller")
            break

    total_applied = len(qualified) + len(disqualified)
    total_qualified = len(qualified)
    total_disqualified = len(disqualified)
    is_financial_open = len(financial) > 0
    is_result_complete = bool(winner_name)

    return {
        "bid_no": bid_no,
        "total_applied": total_applied,
        "total_qualified": total_qualified,
        "total_disqualified": total_disqualified,
        "is_financial_open": is_financial_open,
        "is_result_complete": is_result_complete,
        "winner_name": winner_name,
        "technical_map": technical_map,
        "financial": financial,
    }


def _normalize_seller_name(name: str) -> str:
    if not name:
        return ""
    cleaned = re.sub(r"\([^)]*\)", " ", name)
    cleaned = re.sub(r"\bUnder\s+PMA\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip().lower()


def build_participants(
    technical_map: Dict[str, str],
    financial: List[Dict[str, Optional[str]]],
    company_name: Optional[str],
) -> List[Dict[str, Optional[str]]]:
    participants: Dict[str, Dict[str, Optional[str]]] = {}
    key_to_display: Dict[str, str] = {}

    for seller, status in technical_map.items():
        key = _normalize_seller_name(seller)
        if not key:
            continue
        key_to_display.setdefault(key, seller)
        participants[key] = {
            "seller_name": key_to_display[key],
            "technical_status": status,
            "price": None,
            "rank": None,
            "is_winner": False,
            "is_my_company": False,
        }

    for row in financial:
        seller = row.get("seller") or ""
        key = _normalize_seller_name(seller)
        if not key:
            continue
        key_to_display.setdefault(key, seller)
        if key not in participants:
            participants[key] = {
                "seller_name": key_to_display[key],
                "technical_status": "Unknown",
                "price": None,
                "rank": None,
                "is_winner": False,
                "is_my_company": False,
            }
        # Prefer financial display name when rank is present
        if row.get("rank"):
            participants[key]["seller_name"] = seller
        participants[key]["price"] = row.get("price")
        participants[key]["rank"] = row.get("rank")
        participants[key]["is_winner"] = row.get("rank") == "L1"

    if company_name:
        company_norm = company_name.strip().lower()
        for p in participants.values():
            seller_norm = (p.get("seller_name") or "").lower()
            if company_norm and (company_norm in seller_norm or seller_norm in company_norm):
                p["is_my_company"] = True

    return list(participants.values())
