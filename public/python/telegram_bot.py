import os
import json
import re
import asyncio
import pandas as pd
import requests
from dotenv import load_dotenv

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.helpers import escape_markdown
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters

# Add constants for help and examples
HELP_TEXT = (
    "*📋 Help & Guide*\n\n"
    "I can help you find relevant GeM bids based on your requirements.\n\n"
    "*📍 State Wise Bids*\n"
    "Find bids in your state with location-based filtering.\n\n"
    "*🏙 City Wise Bids*\n"
    "Find bids in your specific city.\n\n"
    "*🔑 Keyword Search*\n"
    "Search bids using specific keywords like products or services.\n\n"
    "*🔥 Trending / Hot*\n"
    "See the most extended bids (popular trends).\n\n"
    "*💡 Pro Tips*\n"
    "• Use 'boq' to filter for bills of quantities\n"
    "• Use 'bidvalue' to filter by estimated value\n"
    "• Use 'extended' to see already extended bids\n"
    "• Combine filters: `/state up boq 5cr`"
)

EXAMPLES_TEXT = (
    "*📘 Examples & Syntax*\n\n"
    "*Basic Searches*\n"
    "• `/state up` - All bids in Uttar Pradesh\n"
    "• `/city delhi` - All bids in Delhi\n"
    "• `/keyword camera` - Bids containing 'camera'\n\n"
    "*Filter Combinations*\n"
    "• `/state maharashtra boq` - BOQ bids in Maharashtra\n"
    "• `/state up camera 5cr` - Camera bids up to ₹5 crore in UP\n"
    "• `/city mumbai camera 1cr to 3cr` - Camera bids between ₹1-3 crore in Mumbai\n\n"
    "*Special Filters*\n"
    "• `boq` - Bills of Quantities only\n"
    "• `bidvalue` - Filter by estimated bid value\n"
    "• `extended` - Already extended bids only\n"
    "• `to` - Range filter (e.g., `1cr to 5cr`)\n\n"
    "*Seller Presets*\n"
    "• University/College: 'university', 'college', 'institute'\n"
    "• Hospital/Medical: 'hospital', 'medical'\n"
    "• PSU/Govt Dept: 'psu', 'corporation', 'limited'\n"
    "• IT/Surveillance: 'it', 'network', 'surveillance'"
)

# ======================= ENV =======================
load_dotenv()
PAGE_SIZE = 5


# ======================= BOT =======================

class GemIntelligenceBot:

    def __init__(self):
        self.api_base_url = "http://127.0.0.1:8001"
        # Session is kept in telegram context only
        
        # Load state-city mapping from database via API (single source of truth)
        try:
            endpoints = [
                f"{self.api_base_url}/api/contracts/states-cities",
                f"{self.api_base_url}/api/states-cities",
            ]
            last_error = None
            for endpoint in endpoints:
                try:
                    response = requests.get(endpoint, timeout=10)
                    if response.status_code != 200:
                        last_error = f"{endpoint} returned {response.status_code}"
                        continue
                    result = response.json()
                    if not result.get("success"):
                        last_error = f"{endpoint} returned unsuccessful response"
                        continue
                    self.state_city_map = result["data"]
                    print(f"Loaded {len(self.state_city_map)} states from database API")
                    last_error = None
                    break
                except Exception as inner_err:
                    last_error = f"{endpoint} failed: {inner_err}"
            if last_error:
                raise Exception(last_error)
        except Exception as e:
            print(f"FATAL: Could not load state_city_map from database API: {e}")
            print("State-city mapping is required for bot functionality")
            self.state_city_map = {}
            # No fallback - database is now the single source of truth

    def _with_auth(self, payload, context):
        if context:
            if "user_id" in context.user_data:
                payload["user_id"] = context.user_data["user_id"]
        return payload

    # ======================= AUTHENTICATION =======================

    async def require_login(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Check if user is logged in, if not ask them to login"""
        if "token" not in context.user_data or "user_id" not in context.user_data:
            await update.message.reply_text(
                "🔒 Please login first\nUse:\nlogin username:password"
            )
            return False
        return True

    async def handle_login(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle login message"""
        message_text = update.message.text.strip()
        
        # Parse login message format: "login username:password"
        if not message_text.lower().startswith("login "):
            await update.message.reply_text(
                "Please use the format:\nlogin username:password"
            )
            return
        
        login_part = message_text[6:].strip()  # Remove "login " part
        if ":" not in login_part:
            await update.message.reply_text(
                "Invalid format. Please use:\nlogin username:password"
            )
            return
        
        try:
            username, password = login_part.split(":", 1)
            username = username.strip()
            password = password.strip()
            
            if not username or not password:
                await update.message.reply_text(
                    "Username and password cannot be empty.\nUse:\nlogin username:password"
                )
                return
            
            # Call the signin API
            login_data = {
                "username": username,
                "password": password
            }
            
            response = requests.post(f"{self.api_base_url}/api/signin", json=login_data, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                if result.get("success"):
                    # Store token and user_id in context
                    context.user_data["token"] = result["token"]
                    context.user_data["user_id"] = result["user_id"]
                    await update.message.reply_text(
                        f"✅ Login successful!\nWelcome {username}!"
                    )
                    await self.start(update, context)
                else:
                    await update.message.reply_text(
                        f"❌ Login failed: {result.get('message', 'Invalid credentials')}"
                    )
            else:
                await update.message.reply_text(
                    f"❌ Login failed: HTTP {response.status_code}"
                )
                
        except Exception as e:
            await update.message.reply_text(f"❌ Login error: {str(e)}")

    async def handle_logout(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle logout command"""
        # Clear stored credentials
        if "token" in context.user_data:
            del context.user_data["token"]
        if "user_id" in context.user_data:
            del context.user_data["user_id"]
        await update.message.reply_text("✅ Successfully logged out!")

    # ======================= TOKEN-AUTHENTICATED API CALLS =======================

    def get_authenticated_headers(self, token: str):
        """Get headers for authenticated API calls"""
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

    def get_bids_from_api(self, user_id: int, token: str):
        """Get bids data from API using token authentication"""
        try:
            url = f"{self.api_base_url}/api/user/{user_id}/all-bids"
            headers = self.get_authenticated_headers(token)
            
            response = requests.get(url, headers=headers, timeout=15)
            
            # Handle token expiry
            if response.status_code == 401:
                raise Exception("TOKEN_EXPIRED")
            
            if response.status_code == 200:
                result = response.json()
                if result.get("success"):
                    bids_data = result["data"]
                    # Convert to DataFrame for compatibility with existing code
                    df = pd.DataFrame(bids_data)
                    
                    # Add required columns if missing
                    if "end_date" in df.columns:
                        # Handle the DD-MM-YYYY HH:MM AM/PM format
                        df["__end"] = pd.to_datetime(df["end_date"], errors="coerce", format="%d-%m-%Y %I:%M %p", dayfirst=False)
                    else:
                        df["__end"] = pd.NaT
                    
                    if "estimated_bid_value" in df.columns:
                        df["__val"] = pd.to_numeric(df["estimated_bid_value"], errors="coerce").fillna(0)
                    else:
                        df["__val"] = 0
                    
                    # Remove expired bids
                    if "bid_status" in df.columns:
                        df = df[df["bid_status"] != "Expired"]
                    
                    # NaN safety - fill missing values with appropriate defaults
                    text_columns = [
                        "keyword", "item_category", "boq_title", "organisation_name",
                        "department_name", "consignee_city", "bid_no", "total_quantity",
                        "bid_to_ra_enabled", "emd_amount", "document_link"
                    ]
                    for col in text_columns:
                        if col in df.columns:
                            df[col] = df[col].fillna("N/A").astype(str)
                    
                    # Handle numeric columns
                    numeric_columns = ["score", "estimated_bid_value"]
                    for col in numeric_columns:
                        if col in df.columns:
                            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
                    
                    return df
            
            print(f"API request failed with status {response.status_code}")
            return pd.DataFrame()
            
        except Exception as e:
            if str(e) == "TOKEN_EXPIRED":
                raise e  # Re-raise token expired exception for handling
            print(f"Error fetching bids from API: {e}")
            return pd.DataFrame()

    def get_user_specific_keywords(self, user_id: int, token: str):
        """Get user-specific keywords from API using token authentication"""
        try:
            url = f"{self.api_base_url}/api/users/{user_id}/keywords"
            headers = self.get_authenticated_headers(token)
            
            response = requests.get(url, headers=headers, timeout=10)
            
            # Handle token expiry
            if response.status_code == 401:
                raise Exception("TOKEN_EXPIRED")
            
            if response.status_code == 200:
                result = response.json()
                if result.get("success"):
                    return [kw["keyword_text"] for kw in result["data"]]
            
            return []
            
        except Exception as e:
            if str(e) == "TOKEN_EXPIRED":
                raise e  # Re-raise token expired exception for handling
            return []

    def read_df(self):
        """Legacy method - now uses API with default user"""
        return pd.DataFrame()  # This is deprecated since we use token-authenticated calls

    # ======================= UTILS =======================    

    def parse_amount(self, text):
        m = re.search(r"(\d+(\.\d+)?)(cr|crore|l|lakh)", text.lower())
        if not m:
            return None
        value = float(m.group(1))
        unit = m.group(3)
        return value * (1e7 if unit.startswith("cr") else 1e5)

    def format_currency(self, v):
        try:
            v = float(v)
            if v >= 1e7:
                return f"₹{v/1e7:.2f} Cr"
            if v >= 1e5:
                return f"₹{v/1e5:.2f} Lakh"
            return f"₹{int(v):,}"
        except:
            return "₹0"

    def resolve_state(self, text):
        """Resolve state name from text using improved matching logic"""
        if not text:
            return None
            
        t = text.lower().replace(" ", "").replace(".", "")

        # Build normalized lookup for actual state keys
        normalized_states = {}
        for s in self.state_city_map:
            key = s.lower().replace(" ", "").replace(".", "")
            if key not in normalized_states:
                normalized_states[key] = s

        # Common abbreviations / short forms
        abbrev_map = {
            "up": "Uttar Pradesh",
            "mp": "Madhya Pradesh",
            "tn": "Tamil Nadu",
            "ts": "Telangana",
            "ap": "Andhra Pradesh",
            "mh": "Maharashtra",
            "gj": "Gujarat",
            "rj": "Rajasthan",
            "br": "Bihar",
            "wb": "West Bengal",
            "pb": "Punjab",
            "hr": "Haryana",
            "jk": "Jammu and Kashmir",
            "jh": "Jharkhand",
            "uk": "Uttarakhand",
            "dl": "Delhi",
            "ka": "Karnataka",
            "kl": "Kerala",
            "ga": "Goa",
            "or": "Odisha",
            "od": "Odisha",
            "cg": "Chhattisgarh",
            "as": "Assam",
            "hp": "Himachal Pradesh",
            "brd": "Bihar",
        }
        if t in abbrev_map:
            target = abbrev_map[t].lower().replace(" ", "").replace(".", "")
            if target in normalized_states:
                return normalized_states[target]
        
        # Direct match first
        if t in normalized_states:
            return normalized_states[t]
        
        # Substring matching (both directions)
        for k, s in normalized_states.items():
            if t in k or k in t:
                return s
                
        return None

    def resolve_city(self, tokens):
        """Resolve city name from token list. Returns (CITY_UPPER, remaining_tokens)"""
        if not tokens:
            return None, []

        # Build normalized city lookup
        city_lookup = {}
        for cities in self.state_city_map.values():
            for c in cities:
                if not c:
                    continue
                key = str(c).lower().replace(" ", "").replace(".", "")
                if key and key not in city_lookup:
                    city_lookup[key] = str(c)

        # Try longest prefix match (for multi-word cities)
        for end in range(len(tokens), 0, -1):
            candidate = "".join(tokens[:end]).lower().replace(".", "")
            if candidate in city_lookup:
                return city_lookup[candidate].upper(), tokens[end:]

        # Fallback to substring match on first token
        first = tokens[0].lower().replace(".", "")
        for key, val in city_lookup.items():
            if first in key or key in first:
                return val.upper(), tokens[1:]

        return None, tokens[1:]

    # ======================= FILTER ENGINE =======================

    def apply_filters(self, df, tokens):
        tokens = [t.lower() for t in tokens]

        # 1️⃣ BOQ LOGIC (SOFT FILTER – NEVER EMPTY STATE)
        boq_requested = "boq" in tokens
        
        if boq_requested:
            # RELAXED BOQ FILTER - Include "expendable items" 
            boq_mask = (
                df["BOQ Title"].notna() &
                (~df["BOQ Title"].str.lower().isin([
                    "n/a", "na", "nan"
                    # Removed "expendable items" and "expended items" from exclusion list
                ])) &
                (df["BOQ Title"].str.strip() != "")
            )

            boq_df = df[boq_mask]

            # 👉 IMPORTANT PART 👇
            if not boq_df.empty:
                # BOQ bids exist → prefer them
                df = boq_df
            else:
                # BOQ bids don't exist → IGNORE BOQ filter
                # df remains as-is (state results stay)
                pass

        # Check for 'extended' filter
        if 'extended' in tokens:
            df = df[df["Bid Status"] == "Extended"]

        # 5️⃣ BID VALUE LOGIC
        if "to" in tokens:
            try:
                i = tokens.index("to")
                min_v = self.parse_amount(tokens[i - 1])
                max_v = self.parse_amount(tokens[i + 1])
                if min_v and max_v:
                    df = df[(df["__val"] >= min_v) & (df["__val"] <= max_v)]
            except:
                pass
        else:
            for t in tokens:
                v = self.parse_amount(t)
                if v:
                    df = df[df["__val"] <= v]

        # 2️⃣ KEYWORD FALLBACK LOGIC (MANDATORY)
        ignore = {"boq", "to", "bidvalue", "extended"}
        keys = [t for t in tokens if t not in ignore and not self.parse_amount(t)]

        if keys:
            pattern = "|".join(map(re.escape, keys))
            
            # STEP A (PRIMARY SEARCH): Search keyword in primary columns
            primary_conditions = []
            if "Keyword" in df.columns:
                primary_conditions.append(df["Keyword"].str.lower().str.contains(pattern, na=False))
            if "Item Category" in df.columns:
                primary_conditions.append(df["Item Category"].str.lower().str.contains(pattern, na=False))
            if "BOQ Title" in df.columns:
                primary_conditions.append(df["BOQ Title"].str.lower().str.contains(pattern, na=False))
            
            if primary_conditions:
                primary_combined_condition = primary_conditions[0]
                for condition in primary_conditions[1:]:
                    primary_combined_condition = primary_combined_condition | condition
                level1_df = df[primary_combined_condition]
                
                # IF Step A returns results → use them
                if not level1_df.empty:
                    df = level1_df
                else:
                    # STEP B (FALLBACK SEARCH – ONLY if Step A returns ZERO rows): Search keyword in secondary columns
                    fallback_conditions = []
                    if "Ministry / State Name" in df.columns:
                        fallback_conditions.append(df["Ministry / State Name"].str.lower().str.contains(pattern, na=False))
                    if "Department Name" in df.columns:
                        fallback_conditions.append(df["Department Name"].str.lower().str.contains(pattern, na=False))
                    if "Organisation Name" in df.columns:
                        fallback_conditions.append(df["Organisation Name"].str.lower().str.contains(pattern, na=False))
                    if "Office Name" in df.columns:
                        fallback_conditions.append(df["Office Name"].str.lower().str.contains(pattern, na=False))
                    
                    if fallback_conditions:
                        fallback_combined_condition = fallback_conditions[0]
                        for condition in fallback_conditions[1:]:
                            fallback_combined_condition = fallback_combined_condition | condition
                        level2_df = df[fallback_combined_condition]
                        
                        # Use Step B results even if keyword is not in Keyword column
                        df = level2_df

        # 6️⃣ Apply sorting
        if "bidvalue" in tokens:
            df = df.sort_values("__val", ascending=False)
        else:
            df = df.sort_values("__end")

        return df

    # ======================= PAGINATION =======================

    async def paginate(self, msg, df, payload):
        if df.empty:
            return
            
        offset = payload.get("o", 0)
        page = df.iloc[offset: offset + PAGE_SIZE]

        # Handle both Message and CallbackQuery objects
        if hasattr(msg, 'message') and msg.message:  # This is a CallbackQuery
            reply_func = msg.message.reply_text
        else:  # This is a Message object
            reply_func = msg.reply_text

        for _, r in page.iterrows():
            bid_text = self.format_bid(r)
            safe_text = escape_markdown(bid_text, version=2)
            await reply_func(safe_text, parse_mode="MarkdownV2")

        if len(df) > offset + PAGE_SIZE:
            # Create a new payload with updated offset
            updated_payload = payload.copy()
            updated_payload["o"] = offset + PAGE_SIZE
            
            # Serialize and ensure it's under the limit
            callback_data = json.dumps(updated_payload, separators=(',', ':'))
            
            # If too long, try to shorten by truncating filters if they're too long
            if len(callback_data.encode('utf-8')) > 60:  # Leave some room for safety
                # Make a copy and try to truncate the filters if they exist
                short_payload = updated_payload.copy()
                if "f" in short_payload and isinstance(short_payload["f"], list):
                    # Keep only the first few filters to save space
                    short_payload["f"] = short_payload["f"][:2]  # Limit to first 2 filters
                    callback_data = json.dumps(short_payload, separators=(',', ':'))
                
                # If still too long, we need to be more aggressive
                if len(callback_data.encode('utf-8')) > 64:
                    # Create minimal payload with only essential data
                    minimal_payload = {
                        "t": updated_payload.get("t", "state"),
                        "s": updated_payload.get("s"),
                        "c": updated_payload.get("c"),
                        "o": updated_payload["o"]
                    }
                    # Only add filters if there are any and they're short
                    if "f" in updated_payload and updated_payload["f"]:
                        # Just take the first filter and make sure it's short
                        first_filter = updated_payload["f"][0] if isinstance(updated_payload["f"], list) else updated_payload["f"]
                        if len(str(first_filter)) < 20:  # If the first filter is short enough
                            minimal_payload["f"] = [first_filter] if isinstance(first_filter, str) else first_filter
                    
                    callback_data = json.dumps(minimal_payload, separators=(',', ':'))

            # Create keyboard with both More and context-aware Back buttons
            back_callback = "back_to_states" if payload.get("t") == "state" else "back_to_main"
            kb = [[
                InlineKeyboardButton(
                    "More ⏭️",
                    callback_data=callback_data
                ),
                InlineKeyboardButton(
                    "Back 🔙",
                    callback_data=back_callback
                )
            ]]
            await reply_func("👇 More bids", reply_markup=InlineKeyboardMarkup(kb))

    def push(self, payload, screen):
        payload.setdefault("stack", []).append(screen)
        return payload

    def pop(self, payload):
        if "stack" in payload and payload["stack"]:
            payload["stack"].pop()
        else:
            payload["stack"] = ["home"]
        return payload["stack"][-1] if payload["stack"] else "home", payload

    async def router(self, q, payload, context=None):
        t = payload.get("t", "home")
        
        if t == "home":
            await self.show_home(q, context)
        elif t == "state":
            await self.show_state_list(q, payload)
        elif t == "state_bids":
            await self.show_state_bids(q, payload, context)
        elif t == "top_score":
            await self.show_top_score(q, payload, context)
        elif t == "expiring":
            await self.show_expiring(q, payload, context)
        elif t == "boq":
            await self.show_boq(q, payload, context)
        elif t == "hot":
            await self.show_hot(q, payload, context)
        
    async def show_home(self, q, context=None):
        # Get user-specific keywords (try to get from API if logged in)
        keywords = "—"  # Default value
        
        # Try to get user_id and token from context if available
        user_id = None
        token = None
        
        # Since this is a callback query, we need to get the user context differently
        # We'll assume that if there's no stored user data, we can't fetch personalized keywords
        # In a real implementation, we'd need to pass user context through payloads
        
        intro_text = (
            "🤖 *MSSPL GeM Intelligence Bot*\n\n"
            
            "📌 *Currently Tracking*\n"
            f"{keywords}\n\n"
            
            "🔍 *How to search*\n"
            "`/state up`\n"
            "`/state up kanpur camera boq 5cr`\n"
            "`/city lucknow camera 1cr to 3cr`\n"
            "`/keyword camera boq bidvalue`\n"
            "`/hot` - See trending bids\n\n"
            
            "📊 *You will get*\n"
            "• Relevant GeM bids only\n"
            "• Filtered by location, keyword & value\n"
            "• BOQ & RA details where available\n"
            "• Pagination for large results\n\n"
            
            "_Just type naturally. Bot understands._"
        )
        
        kb = [
            ["📍 State Wise Bids", "⭐ Top Score Bids"],
            ["⏳ Expiring in 3 Days", "📦 BOQ Based Bids"],
            ["🔥 Trending / Hot", "ℹ️ Help"]
        ]
        
        btn_map = {
            "📍 State Wise Bids": "state",
            "⭐ Top Score Bids": "top_score",
            "⏳ Expiring in 3 Days": "expiring",
            "📦 BOQ Based Bids": "boq",
            "🔥 Trending / Hot": "hot",
            "ℹ️ Help": "help"
        }
        
        keyboard = []
        for row in kb:
            keyboard_row = []
            for btn in row:
                if btn == "ℹ️ Help":
                    keyboard_row.append(InlineKeyboardButton(btn, callback_data="home_help"))
                else:
                    new_payload = {"t": btn_map[btn], "stack": ["home"]}
                    new_payload = self._with_auth(new_payload, context)
                    keyboard_row.append(InlineKeyboardButton(btn, callback_data=json.dumps(new_payload)))
            keyboard.append(keyboard_row)
        
        await q.edit_message_text(
            intro_text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
    
    async def show_state_list(self, q, payload):
        all_states = sorted(self.state_city_map.keys())
        kb = self.build_state_keyboard(all_states, page=0)
        await q.edit_message_text(
            "📍 *Select State*",
            parse_mode="Markdown",
            reply_markup=kb
        )
    
    async def show_state_bids(self, q, payload, context=None):
        # Get user ID from Telegram ID (need to store it somewhere or pass it)
        # For now, we'll use the user_id from the payload if available, otherwise default
        user_id = payload.get("user_id", 1)
        token = None
        
        state = payload.get("s")
        
        # Check if state is provided and valid
        if not state:
            await q.edit_message_text("❌ State information missing. Please re-select a state.")
            return
            
        if state not in self.state_city_map:
            await q.edit_message_text("❌ Invalid state selected. Please try again.")
            return
        
        if context:
            token = context.user_data.get("token")
        if not token:
            await q.edit_message_text("🔒 Please login first\nUse:\nlogin username:password")
            return
        df = self.get_bids_from_api(user_id, token)
        if df.empty:
            await q.edit_message_text("❌ No bids data available.")
            return
            
        if "Consignee City" not in df.columns:
            await q.edit_message_text("❌ Consignee City data not available.")
            return
            
        cities = self.state_city_map[state]
        df = df[df["Consignee City"].isin([c.upper() for c in cities])]
        df = df.sort_values("__end")
        
        if df.empty:
            await q.edit_message_text("❌ No bids found.")
            return
        
        await self.paginate(q, df, payload)

    async def show_top_score(self, q, payload, context=None):
        # Get user context from payload if available, otherwise from context parameter
        user_id = payload.get("user_id")
        token = payload.get("token")
        
        # If not in payload, try to get from context
        if not user_id and context:
            user_id = context.user_data.get("user_id")
        if not token and context:
            token = context.user_data.get("token")
        
        if not user_id or not token:
            await q.edit_message_text("🔒 Please login first\nUse:\nlogin username:password")
            return
        
        try:
            df = self.df_top_score(user_id, token)
        except Exception as e:
            if str(e) == "TOKEN_EXPIRED":
                # Clear credentials and ask user to login again
                if context:
                    if "token" in context.user_data:
                        del context.user_data["token"]
                    if "user_id" in context.user_data:
                        del context.user_data["user_id"]
                await q.edit_message_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                return
            else:
                await q.edit_message_text("❌ Error fetching bids data.")
                return
                
        if df.empty:
            await q.edit_message_text("❌ No high-score bids found.")
            return
        await self.paginate(q, df, payload)
    
    async def show_expiring(self, q, payload, context=None):
        # Get user context from payload if available, otherwise from context parameter
        user_id = payload.get("user_id")
        token = payload.get("token")
        
        # If not in payload, try to get from context
        if not user_id and context:
            user_id = context.user_data.get("user_id")
        if not token and context:
            token = context.user_data.get("token")
        
        if not user_id or not token:
            await q.edit_message_text("🔒 Please login first\nUse:\nlogin username:password")
            return
        
        try:
            df = self.df_expiring(user_id, token)
        except Exception as e:
            if str(e) == "TOKEN_EXPIRED":
                # Clear credentials and ask user to login again
                if context:
                    if "token" in context.user_data:
                        del context.user_data["token"]
                    if "user_id" in context.user_data:
                        del context.user_data["user_id"]
                await q.edit_message_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                return
            else:
                await q.edit_message_text("❌ Error fetching bids data.")
                return
                
        if df.empty:
            await q.edit_message_text("❌ No bids expiring in next 3 days.")
            return
        await self.paginate(q, df, payload)
    
    async def show_boq(self, q, payload, context=None):
        # Get user context from payload if available, otherwise from context parameter
        user_id = payload.get("user_id")
        token = payload.get("token")
        
        # If not in payload, try to get from context
        if not user_id and context:
            user_id = context.user_data.get("user_id")
        if not token and context:
            token = context.user_data.get("token")
        
        if not user_id or not token:
            await q.edit_message_text("🔒 Please login first\nUse:\nlogin username:password")
            return
        
        try:
            df = self.df_boq(user_id, token)
        except Exception as e:
            if str(e) == "TOKEN_EXPIRED":
                # Clear credentials and ask user to login again
                if context:
                    if "token" in context.user_data:
                        del context.user_data["token"]
                    if "user_id" in context.user_data:
                        del context.user_data["user_id"]
                await q.edit_message_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                return
            else:
                await q.edit_message_text("❌ Error fetching bids data.")
                return
                
        if df.empty:
            await q.edit_message_text("❌ No BOQ-based bids found.")
            return
        await self.paginate(q, df, payload)
    
    async def show_hot(self, q, payload, context=None):
        # Get user context from payload
        user_id = payload.get("user_id")
        token = payload.get("token")
        if not user_id and context:
            user_id = context.user_data.get("user_id")
        if not token and context:
            token = context.user_data.get("token")
        
        if not user_id or not token:
            await q.edit_message_text("🔒 Please login first\nUse:\nlogin username:password")
            return
        
        try:
            df = self.df_hot(user_id, token)
        except Exception as e:
            if str(e) == "TOKEN_EXPIRED":
                # Clear credentials and ask user to login again
                await q.edit_message_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                return
            else:
                await q.edit_message_text("❌ Error fetching bids data.")
                return
                
        if df.empty:
            await q.edit_message_text("❌ No trending bids found.")
            return
        await self.paginate(q.message, df, payload)
    
    def df_top_score(self, user_id: int, token: str):
        df = self.get_bids_from_api(user_id, token)
        if "score" in df.columns:
            return df[(df["score"] > 20) & (df["bid_status"] != "Expired")].sort_values("score", ascending=False).head(20)
        else:
            return df.head(20)  # Return first 20 if score column doesn't exist
    
    def df_expiring(self, user_id: int, token: str):
        df = self.get_bids_from_api(user_id, token)
        today = pd.Timestamp.now().normalize()
        three_days_later = today + pd.Timedelta(days=3)
        return df[
            (df["__end"] >= today) & 
            (df["__end"] <= three_days_later) & 
            (df["bid_status"] != "Expired")
        ].sort_values("__end")
    
    def df_boq(self, user_id: int, token: str):
        df = self.get_bids_from_api(user_id, token)
        if "boq_title" in df.columns:
            return df[
                (~df["boq_title"].isin(["N/A", "NA", ""])) & 
                (df["boq_title"].notna()) & 
                (df["boq_title"].str.strip() != "") &
                (df["bid_status"] != "Expired")
            ].sort_values("__val", ascending=False)
        else:
            return pd.DataFrame()  # Return empty if no BOQ column
    
    def df_hot(self, user_id: int, token: str):
        df = self.get_bids_from_api(user_id, token)
        if "extension_count" in df.columns:
            return df[
                (df["bid_status"] == "Extended") & 
                (df["extension_count"] >= 1)
            ].sort_values("extension_count", ascending=False).head(15)
        else:
            return df.head(15)  # Return first 15 if no extension count

    async def more(self, update: Update, context):
        q = update.callback_query
        await q.answer()

        # Check if the callback data is JSON format or simple string
        try:
            d = json.loads(q.data)

            # Pagination handler only: ignore non-pagination callbacks
            if "o" not in d:
                return

            # Hydrate user_id from payload if present
            if "user_id" in d and "user_id" not in context.user_data:
                context.user_data["user_id"] = d.get("user_id")
            
            # Check if user is logged in
            if "user_id" not in context.user_data or "token" not in context.user_data:
                await q.edit_message_text("🔒 Please login first\nUse:\nlogin username:password")
                return
            
            user_id = context.user_data["user_id"]
            token = context.user_data["token"]
            
            try:
                df = self.get_bids_from_api(user_id, token)
            except Exception as e:
                if str(e) == "TOKEN_EXPIRED":
                    # Clear credentials and ask user to login again
                    if "token" in context.user_data:
                        del context.user_data["token"]
                    if "user_id" in context.user_data:
                        del context.user_data["user_id"]
                    await q.edit_message_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                    return
                else:
                    await q.edit_message_text("❌ Error fetching bids data.")
                    return
            
            if df.empty:
                await q.edit_message_text("❌ No bids data available.")
                return

            if d["t"] == "state":
                state_key = d.get("s")
                if state_key and state_key in self.state_city_map:
                    if "consignee_city" in df.columns:
                        df = df[df["consignee_city"].isin([c.upper() for c in self.state_city_map[state_key]])]
                    else:
                        await q.edit_message_text("❌ Consignee City data not available.")
                        return
                else:
                    await q.edit_message_text("State information lost. Please re-run your command.")
                    return
            elif d["t"] == "city":
                city_key = d.get("c")
                if city_key:
                    if "consignee_city" in df.columns:
                        df = df[df["consignee_city"].str.upper() == city_key]
                    else:
                        await q.edit_message_text("❌ Consignee City data not available.")
                        return
                else:
                    await q.edit_message_text("City information lost. Please re-run your command.")
                    return
            elif d["t"] == "keyword":
                # For keyword type, we don't need to filter by location again
                pass
            elif d["t"] == "hot":
                # For hot/trending bids
                try:
                    df = self.df_hot(user_id, token)
                except Exception as e:
                    if str(e) == "TOKEN_EXPIRED":
                        # Clear credentials and ask user to login again
                        if "token" in context.user_data:
                            del context.user_data["token"]
                        if "user_id" in context.user_data:
                            del context.user_data["user_id"]
                        await q.edit_message_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                        return
                    else:
                        await q.edit_message_text("❌ Error fetching bids data.")
                        return

            # Get the filters - handle both old and simplified payloads
            filters = d.get("f", [])  # Default to empty list if not present
            df = self.apply_filters(df, filters)
            
            await self.paginate(q.message, df, d)
        except json.JSONDecodeError:
            # If it's not JSON, it's a simple callback data like "home_help", "quick_boq", etc.
            # This case is handled by the handle_callback method
            # We don't need to do anything here
            pass

    # ======================= COMMANDS =======================

    async def handle_state_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /state command with optional filters"""
        # Check if user is logged in
        if not await self.require_login(update, context):
            return
        
        user_id = context.user_data["user_id"]
        token = context.user_data["token"]
        
        original_text = update.message.text
        text = update.message.text.split(maxsplit=1)[1].strip().lower()

        # Use first token as state input, rest as filters
        tokens = text.split()
        state_token = tokens[0] if tokens else ""
        filter_text = " ".join(tokens[1:]) if len(tokens) > 1 else ""

        state = self.resolve_state(state_token)
        
        if not state:
            await update.message.reply_text("❌ State not found.")
            return
            
        try:
            df = self.get_bids_from_api(user_id, token)
        except Exception as e:
            if str(e) == "TOKEN_EXPIRED":
                # Clear credentials and ask user to login again
                if "token" in context.user_data:
                    del context.user_data["token"]
                if "user_id" in context.user_data:
                    del context.user_data["user_id"]
                await update.message.reply_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                return
            else:
                await update.message.reply_text("❌ Error fetching bids data.")
                return
        
        if df.empty:
            await update.message.reply_text("❌ No bids data available.")
            return
        
        state_cities = [city.upper() for city in self.state_city_map[state]]
        if "consignee_city" in df.columns:
            df['Consignee City Upper'] = df['consignee_city'].str.upper()
            df = df[df['Consignee City Upper'].isin(state_cities)]
        else:
            await update.message.reply_text("❌ Consignee City data not available.")
            return
        
        tokens = filter_text.split() if filter_text else []
        
        df = self.apply_filters(df, tokens)
        
        if df.empty:
            await update.message.reply_text("❌ No bids found.")
            return

        await self.paginate(update.message, df, {"t": "state", "s": state, "user_id": user_id})
    
    async def handle_city_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /city command with optional filters"""
        # Check if user is logged in
        if not await self.require_login(update, context):
            return
        
        user_id = context.user_data["user_id"]
        token = context.user_data["token"]
        
        tokens = context.args
        if not tokens:
            return await update.message.reply_text("Please specify a city name.")

        city, filter_tokens = self.resolve_city(tokens)
        if not city:
            return await update.message.reply_text("❌ City not found.")

        try:
            df = self.get_bids_from_api(user_id, token)
        except Exception as e:
            if str(e) == "TOKEN_EXPIRED":
                # Clear credentials and ask user to login again
                if "token" in context.user_data:
                    del context.user_data["token"]
                if "user_id" in context.user_data:
                    del context.user_data["user_id"]
                await update.message.reply_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                return
            else:
                await update.message.reply_text("❌ Error fetching bids data.")
                return
                
        if df.empty:
            return await update.message.reply_text("No bids data available.")
            
        if "consignee_city" not in df.columns:
            return await update.message.reply_text("Consignee City data not available.")
            
        df['Consignee City Upper'] = df['consignee_city'].str.upper().str.replace(" ", "", regex=False).str.replace(".", "", regex=False)
        city_norm = city.upper().replace(" ", "").replace(".", "")
        df = df[df['Consignee City Upper'] == city_norm]
        df = self.apply_filters(df, filter_tokens)

        if df.empty:
            return await update.message.reply_text("No bids found.")

        await self.paginate(update.message, df, {"t": "city", "c": city, "f": filter_tokens, "o": 0, "user_id": user_id})
    
    async def handle_keyword_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /keyword command with filters"""
        # Check if user is logged in
        if not await self.require_login(update, context):
            return
        
        user_id = context.user_data["user_id"]
        token = context.user_data["token"]
        
        tokens = context.args
        if not tokens:
            return await update.message.reply_text("Please specify keywords.")

        try:
            df = self.get_bids_from_api(user_id, token)
        except Exception as e:
            if str(e) == "TOKEN_EXPIRED":
                # Clear credentials and ask user to login again
                if "token" in context.user_data:
                    del context.user_data["token"]
                if "user_id" in context.user_data:
                    del context.user_data["user_id"]
                await update.message.reply_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                return
            else:
                await update.message.reply_text("❌ Error fetching bids data.")
                return
                
        if df.empty:
            return await update.message.reply_text("No bids data available.")
            
        df = self.apply_filters(df, tokens)

        if df.empty:
            return await update.message.reply_text("No bids found.")

        await self.paginate(update.message, df, {"t": "keyword", "f": tokens, "o": 0, "user_id": user_id})
    
    async def handle_help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        await update.message.reply_text(HELP_TEXT, parse_mode="Markdown")
    
    async def handle_hot_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /hot command for trending bids"""
        # Check if user is logged in
        if not await self.require_login(update, context):
            return
        
        user_id = context.user_data["user_id"]
        token = context.user_data["token"]
        
        try:
            df = self.df_hot(user_id, token)
        except Exception as e:
            if str(e) == "TOKEN_EXPIRED":
                # Clear credentials and ask user to login again
                if "token" in context.user_data:
                    del context.user_data["token"]
                if "user_id" in context.user_data:
                    del context.user_data["user_id"]
                await update.message.reply_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                return
            else:
                await update.message.reply_text("❌ Error fetching bids data.")
                return
        
        if df.empty:
            await update.message.reply_text("❌ No trending bids found.")
            return

        # Send with pagination
        await self.paginate(update.message, df, {"t": "hot", "f": [], "o": 0, "user_id": user_id})
    
    async def send_paginated_results(self, update, df, payload):
        """Send paginated results for command handlers"""
        # Create a mock callback query object for pagination
        class MockCallbackQuery:
            def __init__(self, message):
                self.message = message
                
            async def edit_message_text(self, *args, **kwargs):
                await self.message.reply_text(*args, **kwargs)
        
        mock_q = MockCallbackQuery(update.message)
        await self.paginate(mock_q, df, payload)
    
    def build_state_keyboard(self, states, page=0):
        """Build keyboard for state selection"""
        items_per_page = 10
        start_idx = page * items_per_page
        end_idx = start_idx + items_per_page
        page_states = states[start_idx:end_idx]
        
        keyboard = []
        for i in range(0, len(page_states), 2):
            row = []
            # First button
            state1 = page_states[i]
            # Simplified callback data: "state:{state_name}:{page}"
            callback_data1 = f"state:{state1}:{page}"
            row.append(InlineKeyboardButton(state1, callback_data=callback_data1))
            
            # Second button if exists
            if i + 1 < len(page_states):
                state2 = page_states[i + 1]
                callback_data2 = f"state:{state2}:{page}"
                row.append(InlineKeyboardButton(state2, callback_data=callback_data2))
            
            keyboard.append(row)
        
        # Navigation buttons
        nav_row = []
        if page > 0:
            nav_row.append(InlineKeyboardButton("◀️ Previous", callback_data=f"state_nav:{page - 1}"))
        if end_idx < len(states):
            nav_row.append(InlineKeyboardButton("Next ▶️", callback_data=f"state_nav:{page + 1}"))
        if nav_row:
            keyboard.append(nav_row)
        
        return InlineKeyboardMarkup(keyboard)
    
    def build_city_keyboard(self, cities, state, page=0):
        """Build keyboard for city selection"""
        items_per_page = 10
        start_idx = page * items_per_page
        end_idx = start_idx + items_per_page
        page_cities = cities[start_idx:end_idx]
        
        keyboard = []
        for i in range(0, len(page_cities), 2):
            row = []
            # First button
            city1 = page_cities[i]
            # Simplified callback data: "city:{state}:{city}:{page}"
            callback_data1 = f"city:{state}:{city1}:{page}"
            row.append(InlineKeyboardButton(city1, callback_data=callback_data1))
            
            # Second button if exists
            if i + 1 < len(page_cities):
                city2 = page_cities[i + 1]
                callback_data2 = f"city:{state}:{city2}:{page}"
                row.append(InlineKeyboardButton(city2, callback_data=callback_data2))
            
            keyboard.append(row)
        
        # Navigation buttons
        nav_row = []
        if page > 0:
            nav_row.append(InlineKeyboardButton("◀️ Previous", callback_data=f"city_nav:{state}:{page - 1}"))
        if end_idx < len(cities):
            nav_row.append(InlineKeyboardButton("Next ▶️", callback_data=f"city_nav:{state}:{page + 1}"))
        if nav_row:
            keyboard.append(nav_row)
        
        # Back button
        keyboard.append([InlineKeyboardButton("⬅️ Back to States", callback_data=f"back_to_states:{state}")])
        
        return InlineKeyboardMarkup(keyboard)
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        # Get user-specific keywords (try to get from API if logged in)
        keywords = "—"  # Default value
        # Check if user is logged in to get personalized keywords
        if "user_id" in context.user_data and "token" in context.user_data:
            user_id = context.user_data["user_id"]
            token = context.user_data["token"]
            
            try:
                keywords_list = self.get_user_specific_keywords(user_id, token)
                keywords = ", ".join(sorted(set(keywords_list))[:25]) if keywords_list else "—"
            except Exception as e:
                if str(e) == "TOKEN_EXPIRED":
                    # Clear credentials and ask user to login again
                    if "token" in context.user_data:
                        del context.user_data["token"]
                    if "user_id" in context.user_data:
                        del context.user_data["user_id"]
                    keywords = "—"  # Use default
                else:
                    keywords = "—"  # Use default
        else:
            # Not logged in, use default
            keywords = "—"  # Use default
        
        intro_text = (
            "🤖 *MSSPL GeM Intelligence Bot*\n\n"
            
            "📌 *Currently Tracking*\n"
            f"{keywords}\n\n"
            
            "🔍 *How to search*\n"
            "`/state up`\n"
            "`/state up kanpur camera boq 5cr`\n"
            "`/city lucknow camera 1cr to 3cr`\n"
            "`/keyword camera boq bidvalue`\n"
            "`/hot` - See trending bids\n\n"
            
            "📊 *You will get*\n"
            "• Relevant GeM bids only\n"
            "• Filtered by location, keyword & value\n"
            "• BOQ & RA details where available\n"
            "• Pagination for large results\n\n"
            
            "_Just type naturally. Bot understands._"
        )
        
        # Add login instruction if not logged in
        if "user_id" not in context.user_data or "token" not in context.user_data:
            intro_text += "\n\n🔒 *Login required for personalized results*\nUse: `login username:password`"
        
        # Create keyboard using the same structure as show_home method
        kb = [
            ["📍 State Wise Bids", "⭐ Top Score Bids"],
            ["⏳ Expiring in 3 Days", "📦 BOQ Based Bids"],
            ["🔥 Trending / Hot", "ℹ️ Help"]
        ]
        
        btn_map = {
            "📍 State Wise Bids": "state",
            "⭐ Top Score Bids": "top_score",
            "⏳ Expiring in 3 Days": "expiring",
            "📦 BOQ Based Bids": "boq",
            "🔥 Trending / Hot": "hot",
            "ℹ️ Help": "help"
        }

        keyboard = []
        for row in kb:
            keyboard_row = []
            for btn in row:
                if btn == "ℹ️ Help":
                    keyboard_row.append(InlineKeyboardButton(btn, callback_data="home_help"))
                else:
                    new_payload = {"t": btn_map[btn], "stack": ["home"]}
                    new_payload = self._with_auth(new_payload, context)
                    keyboard_row.append(InlineKeyboardButton(btn, callback_data=json.dumps(new_payload)))
            keyboard.append(keyboard_row)
            
        await update.message.reply_text(
            intro_text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
    
    # ======================= FORMAT =======================

    def format_bid(self, r):
        # Determine bid status
        status = r.get('bid_status', 'Unknown')
        ext_count = int(r.get('extension_count', 0) or 0)
            
        if status == "Extended" and ext_count >= 2:
            status_display = f"⚠️ Highly Extended ({ext_count})"
        elif status == "Extended" and ext_count > 0:
            status_display = f"🟡 Extended ({ext_count})"
        elif status == "Extended":
            status_display = "🟡 Extended"
        elif status == "New":
            status_display = "🟢 New"
        else:
            status_display = "🔴 Expired"  # Default to expired if not New or Extended
            
        return (
            f"1️⃣ {r.get('bid_no', 'N/A')}\n"
            f"{status_display}\n"
            f"🔑 Keyword: {r.get('keyword', 'N/A')}\n"
            f"💰 Bid Value: {self.format_currency(r.get('estimated_bid_value', 0))}\n"
            f"📦 Item: {r.get('item_category', 'N/A')}\n"
            f"🔢 Quantity: {r.get('total_quantity', 'N/A')}\n"
            f"📄 BOQ: {r.get('boq_title', 'N/A')}\n"
            f"🏢 Buyer: {r.get('organisation_name', 'N/A')}\n"
            f"📍 City: {r.get('consignee_city', 'N/A')}\n"
            f"⚡ RA: {r.get('bid_to_ra_enabled', 'N/A')} | "
            f"EMD: {self.format_currency(r.get('emd_amount', 0))}\n"
            f"📅 End Date: {r.get('end_date', 'N/A')}\n"
            f"🔗 {r.get('document_link', 'N/A')}"
        )



    async def handle_callback(self, update: Update, context):
        # Handle callback query
        q = update.callback_query
        await q.answer()

        d = q.data

        # If JSON payload, hydrate user_id from payload before checks
        if d.startswith("{"):
            try:
                parsed = json.loads(d)
                if "user_id" in parsed and "user_id" not in context.user_data:
                    context.user_data["user_id"] = parsed.get("user_id")
            except json.JSONDecodeError:
                pass

        user_id = context.user_data.get("user_id")
        token = context.user_data.get("token")
        
        # Handle simplified callback data formats
        if d.startswith("state:"):
            # Format: "state:{state_name}:{page}"
            parts = d.split(":")
            if len(parts) >= 2:
                if not user_id or not token:
                    await q.edit_message_text("🔒 Please login first\nUse:\nlogin username:password")
                    return
                state_name = parts[1]
                # Show state bids
                try:
                    df = self.get_bids_from_api(user_id, token)
                except Exception as e:
                    if str(e) == "TOKEN_EXPIRED":
                        # Clear credentials and ask user to login again
                        if "token" in context.user_data:
                            del context.user_data["token"]
                        if "user_id" in context.user_data:
                            del context.user_data["user_id"]
                        await q.edit_message_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                        return
                    else:
                        await q.edit_message_text("❌ Error fetching bids data.")
                        return
                        
                if df.empty:
                    await q.edit_message_text("❌ No bids data available.")
                    return
                    
                if "consignee_city" not in df.columns:
                    await q.edit_message_text("❌ Consignee City data not available.")
                    return
                    
                cities = self.state_city_map.get(state_name, [])
                df = df[df["consignee_city"].isin([c.upper() for c in cities])]
                df = df.sort_values("__end")
                
                if df.empty:
                    await q.edit_message_text("❌ No bids found in this state.")
                    return
                
                payload = {"t": "state", "s": state_name, "o": 0, "user_id": user_id}
                await self.paginate(q.message, df, payload)
                
        elif d.startswith("city:"):
            # Format: "city:{state}:{city}:{page}"
            parts = d.split(":")
            if len(parts) >= 3:
                if not user_id or not token:
                    await q.edit_message_text("🔒 Please login first\nUse:\nlogin username:password")
                    return
                state_name = parts[1]
                city_name = parts[2]
                # Show city bids
                try:
                    df = self.get_bids_from_api(user_id, token)
                except Exception as e:
                    if str(e) == "TOKEN_EXPIRED":
                        # Clear credentials and ask user to login again
                        if "token" in context.user_data:
                            del context.user_data["token"]
                        if "user_id" in context.user_data:
                            del context.user_data["user_id"]
                        await q.edit_message_text("🔒 Session expired. Please login again.\nUse:\nlogin username:password")
                        return
                    else:
                        await q.edit_message_text("❌ Error fetching bids data.")
                        return
                        
                if df.empty:
                    await q.edit_message_text("❌ No bids data available.")
                    return
                    
                if "consignee_city" not in df.columns:
                    await q.edit_message_text("❌ Consignee City data not available.")
                    return
                    
                df = df[df["consignee_city"].str.upper() == city_name.upper()]
                df = df.sort_values("__end")
                
                if df.empty:
                    await q.edit_message_text("❌ No bids found in this city.")
                    return
                
                payload = {"t": "city", "s": state_name, "c": city_name, "o": 0, "user_id": user_id}
                await self.paginate(q.message, df, payload)
                
        elif d.startswith("city_nav:"):
            # Format: "city_nav:{state}:{page}"
            parts = d.split(":")
            if len(parts) >= 3:
                state_name = parts[1]
                page = int(parts[2])
                cities = sorted(self.state_city_map.get(state_name, []))
                kb = self.build_city_keyboard(cities, state_name, page=page)
                await q.edit_message_text(
                    f"🏙 *Select City in {state_name}*",
                    parse_mode="Markdown",
                    reply_markup=kb
                )

        elif d.startswith("state_nav:"):
            # Format: "state_nav:{page}"
            page = int(d.split(":")[1])
            all_states = sorted(self.state_city_map.keys())
            kb = self.build_state_keyboard(all_states, page=page)
            await q.edit_message_text(
                "📍 *Select State*",
                parse_mode="Markdown",
                reply_markup=kb
            )
            
        elif d.startswith("back_to_states:"):
            # Format: "back_to_states:{state}"
            state_name = d.split(":")[1]
            all_states = sorted(self.state_city_map.keys())
            kb = self.build_state_keyboard(all_states, page=0)
            await q.edit_message_text(
                "📍 *Select State*",
                parse_mode="Markdown",
                reply_markup=kb
            )
            
        # Handle help system
        elif d == "home_help":
            await q.edit_message_text(
                HELP_TEXT,
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📘 Examples", callback_data="help_examples")],
                    [InlineKeyboardButton("⬅️ Back", callback_data="home")]
                ])
            )
        elif d == "help_examples":
            await q.edit_message_text(
                EXAMPLES_TEXT,
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("ℹ️ Help", callback_data="home_help")],
                    [InlineKeyboardButton("⬅️ Back", callback_data="home")]
                ])
            )
        elif d == "home":
            # Use the show_home method which is already implemented
            await self.show_home(q, context)
        
        # Handle back to main callback
        elif d == "back_to_main":
            # Return to the home screen
            await self.show_home(q, context)
        
        # Handle back to states callback
        elif d == "back_to_states":
            # Return to the state selection screen
            all_states = sorted(self.state_city_map.keys())
            kb = self.build_state_keyboard(all_states, page=0)
            await q.edit_message_text(
                "📍 *Select State*",
                parse_mode="Markdown",
                reply_markup=kb
            )
        
        # Handle JSON format (for backwards compatibility and other features)
        else:
            try:
                json_data = json.loads(d)
                # Route to appropriate handler
                await self.router(q, json_data, context)
            except json.JSONDecodeError:
                # Unknown callback data
                await q.edit_message_text("❌ Unknown command. Please try again.")
            except Exception as e:
                # Handle any other exceptions
                await q.edit_message_text("❌ An error occurred. Please try again.")


# ======================= MAIN =======================

def main():
    token = os.getenv("GEM_BOT_TOKEN")
    if not token:
        raise RuntimeError("GEM_BOT_TOKEN not loaded")

    bot = GemIntelligenceBot()
    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", bot.start))
    app.add_handler(CommandHandler("state", bot.handle_state_command))
    app.add_handler(CommandHandler("city", bot.handle_city_command))
    app.add_handler(CommandHandler("keyword", bot.handle_keyword_command))
    app.add_handler(CommandHandler("help", bot.handle_help_command))
    app.add_handler(CommandHandler("logout", bot.handle_logout))
    # Add command handler for hot/trending bids
    app.add_handler(CommandHandler("hot", bot.handle_hot_command))
    # Add the callback handler for all other callbacks first (to handle specific cases like state selection)
    app.add_handler(CallbackQueryHandler(bot.handle_callback))
    # Add the general pagination handler last
    app.add_handler(CallbackQueryHandler(bot.more))
    
    # Add message handler for login (non-command messages starting with "login")
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, bot.handle_login))

    print("🤖 MSSPL GeM Telegram Bot running...")

    async def runner():
        async with app:
            await app.start()
            await app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
            await asyncio.Event().wait()

    asyncio.run(runner())


if __name__ == "__main__":
    main()



