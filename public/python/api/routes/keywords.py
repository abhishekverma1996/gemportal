"""
Keywords routes for GeM Insights API
"""
from fastapi import APIRouter, HTTPException, Request, File, UploadFile, Header
from typing import List, Optional
import os
import json
import requests
import tempfile
import pdfplumber
from services.database import DB_CONNECTOR
from .auth import validate_token

# Define the blocklist for GeM-inappropriate keywords
GEM_BLOCKLIST = {
    "ltd", "limited", "private", "pvt",
    "company", "companies", "organisation", "organization",
    "office", "offices",
    "employee", "employees", "workforce", "staff",
    "system", "systems", "solution", "solutions",
    "service", "services",
    "technology", "technologies",
    "multifacet", "asset",
    "advertisement", "software", "softwares",
    "dashboard", "iit", "kanpur", "incubated", "platform", "management"
}

def _resolve_user_id(token: Optional[str], authorization: Optional[str] = None) -> Optional[int]:
    """Resolve user_id from explicit token or Authorization header."""
    auth_token = token or authorization
    if not auth_token:
        return None
    return validate_token(auth_token)

router = APIRouter()

@router.get("/keywords/list")
def get_keywords_list(request: Request):
    """Get list of keywords from database - requires authentication"""
    # Extract token from Authorization header manually
    auth_header = request.headers.get("authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.strip()
    
    try:
        # Extract user_id from token
        user_id = _resolve_user_id(token)
        
        # Require valid authentication - no fallback allowed
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required. Please login first.")
        
        keywords = get_all_keywords_from_database(user_id)
        return {"keywords": list(keywords)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def get_all_keywords_from_database(user_id: int):
    """Get all keywords for a user from database"""
    # Only get user-specific keywords, not global keywords
    queries_and_params = [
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
    
    return all_keywords

@router.post("/keywords/save")
def save_keywords(request: dict, token: str = Header(None), Authorization: str = Header(None)):
    """Save selected keywords to database for authenticated user"""
    try:
        keywords_to_save = request.get("keywords", [])
        if not keywords_to_save:
            raise HTTPException(status_code=400, detail="No keywords provided")
        
        # Extract user_id from authentication token
        user_id = _resolve_user_id(token, Authorization)
        
        if not user_id:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        # Save keywords to database for the authenticated user
        save_keywords_to_database(keywords_to_save, user_id)
        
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

def save_keywords_to_database(keywords_list: List[str], user_id: int):
    """Save keywords to database for a user"""
    if not keywords_list:
        return
    
    try:
        # First, ensure all keywords exist in global_keywords table
        for keyword in keywords_list:
            keyword = keyword.strip().lower()
            if not keyword:
                continue
            
            # Check if keyword already exists
            check_query = "SELECT id FROM global_keywords WHERE keyword_text = ?"
            existing = DB_CONNECTOR.execute_query(check_query, (keyword,))
            
            if not existing:
                # Insert new keyword
                insert_query = "INSERT INTO global_keywords (keyword_text) VALUES (?)"
                DB_CONNECTOR.execute_non_query(insert_query, (keyword,))
        
        # Now link keywords to user
        for keyword in keywords_list:
            keyword = keyword.strip().lower()
            if not keyword:
                continue
            
            # Get keyword_id
            get_id_query = "SELECT id FROM global_keywords WHERE keyword_text = ?"
            result = DB_CONNECTOR.execute_query(get_id_query, (keyword,))
            
            if result:
                keyword_id = result[0]["id"]
                
                # Check if user-keyword relationship already exists
                check_user_query = "SELECT id FROM user_keywords WHERE user_id = ? AND keyword_id = ?"
                existing_user_keyword = DB_CONNECTOR.execute_query(check_user_query, (user_id, keyword_id))
                
                if not existing_user_keyword:
                    # Insert user-keyword relationship
                    insert_user_query = "INSERT INTO user_keywords (user_id, keyword_id) VALUES (?, ?)"
                    DB_CONNECTOR.execute_non_query(insert_user_query, (user_id, keyword_id))
                    
    except Exception as e:
        print(f"Error saving keywords to database: {e}")
        raise e

@router.delete("/keywords/{keyword_id}")
def delete_keyword(keyword_id: int, token: Optional[str] = Header(None), Authorization: str = Header(None)):
    """Delete a keyword for authenticated user"""
    user_id = _resolve_user_id(token, Authorization)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        # Remove only user-keyword mapping, do not delete global keyword.
        deleted = DB_CONNECTOR.execute_non_query(
            "DELETE FROM user_keywords WHERE user_id = ? AND keyword_id = ?",
            (user_id, keyword_id),
        )

        if deleted == 0:
            raise HTTPException(status_code=404, detail="Keyword mapping not found for user")

        return {"message": "Keyword removed successfully", "deleted_count": deleted}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting keyword: {str(e)}")

def extract_gem_keywords_with_ai(user_input: str):
    """Extract GeM-safe keywords using OpenRouter + Mistral"""
    
    # Get API key from environment
    api_key = os.getenv('OPENROUTER_API_KEY')
    if not api_key or api_key == 'your_openrouter_api_key_here':
        raise HTTPException(status_code=500, detail="OpenRouter API key not configured")
    
    # System prompt for category matching
    system_prompt = """You are a GeM Procurement Intent Analyzer.

TASK:
Analyze the provided content and identify TANGIBLE PRODUCTS, EQUIPMENT, DEVICES, MACHINERY, HARDWARE, VEHICLES, TOOLS, or PROCURABLE SERVICE CATEGORIES that can be listed as standalone bid items on Government e-Marketplace (GeM).

FILTERING RULES:
- INCLUDE: Physical products, equipment, hardware, machinery, vehicles, tools, instruments, devices
- INCLUDE: Clearly definable service categories (e.g., cleaning, maintenance, security)
- EXCLUDE: Abstract nouns (words ending in -tion, -ment, -ness, -ity, -ship, -ing as noun)
- EXCLUDE: Software features, modules, internal components, documentation
- EXCLUDE: Management terms, schemes, portals, repositories, reports
- EXCLUDE: Company names, locations, departments, institutions
- EXCLUDE: Generic terms like system, solution, platform, module, file, mapping, scheme, pension, grievance
- EXCLUDE: Process words, administrative terms, conceptual ideas

REQUIREMENTS:
- Output only tangible, procurable items that have commercial value
- Words must represent actual products/services that can be bid on GeM
- Focus on PROCUREMENT INTENT, not linguistic noun extraction
- Industry-agnostic: applicable to any sector (IT, Manufacturing, Services, etc.)

OUTPUT FORMAT:
- Plain single English nouns only
- Lowercase
- No underscores, hyphens, or prefixes
- Maximum 10 relevant keywords

JSON ONLY:
{
  "possible_categories": ["laptop", "printer", "rfid", "cctv", "scanner"]
}"""
    
    # Prepare the request payload
    payload = {
        "model": "mistralai/mistral-small-3.1-24b-instruct",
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
        
        # Clean the AI response - remove markdown code blocks if present
        cleaned_response = ai_response.strip()
        if cleaned_response.startswith("```json") and cleaned_response.endswith("```"):
            # Remove the markdown code block wrapper
            cleaned_response = cleaned_response[7:-3].strip()
        elif cleaned_response.startswith("```") and cleaned_response.endswith("```"):
            # Remove generic code block wrapper
            cleaned_response = cleaned_response[3:-3].strip()
        
        # Parse JSON response
        parsed_response = json.loads(cleaned_response)
        
        possible_categories = parsed_response.get('possible_categories', [])
        ignored = []  # Initialize ignored list
        
        # Enhanced validation and clean categories with stronger procurement-focused filtering
        clean_keywords = []
        
        # Define abstract noun endings to filter out
        abstract_endings = ('tion', 'ment', 'ness', 'ity', 'ship', 'ing', 'ance', 'ence', 'logy', 'graphy', 'sion', 'hood', 'ism', 'ist', 'er', 'or')
        
        # Define additional non-procurement terms to reject
        non_procurement_terms = {
            'module', 'repository', 'report', 'mapping', 'scheme', 'pension', 'grievance',
            'portal', 'dashboard', 'system', 'solution', 'platform', 'file', 'database',
            'software', 'application', 'website', 'portal', 'admin', 'management',
            'process', 'workflow', 'policy', 'procedure', 'framework', 'template',
            'standard', 'protocol', 'guideline', 'regulation', 'compliance',
            'analysis', 'analytics', 'statistics', 'reporting', 'monitoring',
            'evaluation', 'assessment', 'survey', 'feedback', 'review',
            'development', 'integration', 'migration', 'upgrade', 'enhancement',
            'customization', 'consultation', 'training', 'education', 'learning',
            'research', 'study', 'documentation', 'manual', 'guide', 'handbook'
        }
        
        for cat in possible_categories:
            cat_clean = cat.strip().lower()
            
            # Basic validation checks
            basic_valid = (
                cat_clean
                and ' ' not in cat_clean
                and len(cat_clean) >= 3
                and cat_clean not in GEM_BLOCKLIST
                and cat_clean not in non_procurement_terms
            )
            
            # Check for abstract noun endings
            is_abstract = any(cat_clean.endswith(ending) for ending in abstract_endings)
            
            if basic_valid and not is_abstract:
                clean_keywords.append(cat_clean)
                # Limit to maximum 10 keywords
                if len(clean_keywords) >= 10:
                    break
            else:
                ignored.append(cat)
        
        return {
            "keywords": clean_keywords,
            "ignored": ignored
        }
            
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")

@router.post("/keyword-extract")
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

@router.post("/keyword-extract-file")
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
