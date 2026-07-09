"""
Contracts routes for GeM Insights API
"""
from fastapi import APIRouter, HTTPException, Header

router = APIRouter()

# Import necessary functions
from services.database import DB_CONNECTOR
from datetime import datetime, timedelta
import requests
from bs4 import BeautifulSoup
import re
import time

@router.post("/contracts/insights")
def get_contract_insights(request: dict, authorization: str = Header(None)):
    """API endpoint to get contract insights for given bid categories - requires authentication"""
    from datetime import datetime, timedelta
    
    # Extract user_id from token - try both request body and Authorization header
    user_id = None
    token = None
    
    # First check if token is in request body
    if 'token' in request:
        token = request['token']
    
    # If not in request body, check Authorization header
    if not token and authorization:
        if authorization.startswith("Bearer "):
            token = authorization[7:]
        else:
            token = authorization
    
    # Validate token if found
    if token:
        # Import validation function from auth
        from .auth import validate_token
        user_id = validate_token(token)
    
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
                from services.database import DB_MANAGER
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
    
    # Set default date range to last 30 days
    today = datetime.now()
    thirty_days_ago = today - timedelta(days=30)
    
    from_date = thirty_days_ago.strftime("%d-%m-%Y")
    to_date = today.strftime("%d-%m-%Y")
    
    # Create a session for the request
    session = requests.Session()
    
    # Call the existing automatic category binding function
    results = automatic_category_binding(unique_categories, from_date, to_date, session)
    
    return results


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


def match_bid_categories_to_dropdown(bid_categories, categories_map):
    """Match bid categories to dropdown options using safe matching logic"""
    matched_categories = {}
    
    for bid_category in bid_categories:
        # First try exact normalized match
        normalized_bid = normalize_category_text(bid_category)
        normalized_key = normalized_bid.lower()
        
        if normalized_key in categories_map:
            matched_categories[bid_category] = categories_map[normalized_key]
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
        else:
            # Log warning if no match found
            print(f"Warning: No matching category found for bid category: {bid_category}")
    
    return matched_categories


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


def fetch_all_contracts_by_category(buyer_category, from_date, to_date, session):
    """Fetch all contracts for a specific category using pagination"""
    all_contracts = []
    page = 0
    
    while True:
        html_content = fetch_contract_page(from_date, to_date, buyer_category, page, session)
        
        if not html_content:
            break
        
        contracts = parse_contracts(html_content)
        
        # If no contracts found on this page, we've reached the end
        if not contracts:
            break
        
        all_contracts.extend(contracts)
        
        # Add rate limiting to prevent GeM throttling
        time.sleep(1 + (page % 2))  # Sleep 1-2 seconds between requests
        
        # Move to next page
        page += 1
        
        # Limit to prevent infinite loops (adjust as needed)
        if page > 50:  # Reasonable limit to prevent infinite loops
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
        
    return results


@router.get("/contracts/categories")
def get_contract_categories():
    """Get available contract categories"""
    session = requests.Session()
    categories_map = fetch_category_dropdown(session)
    return {"categories": list(categories_map.keys())}


@router.get("/contracts/states-cities")
def get_states_and_cities():
    """Get states and cities mapping for contract search"""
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
        
        return {
            "success": True,
            "data": state_city_map,
            "count": len(state_city_map)
        }
    except Exception as e:
        print(f"Error fetching states and cities: {e}")
        raise HTTPException(status_code=500, detail=str(e))
