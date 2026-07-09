"""
Authentication routes for GeM Insights API
"""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from typing import Optional
import hashlib
import secrets
from datetime import datetime

from services.database import DB_MANAGER, DB_CONNECTOR

router = APIRouter()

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
    try:
        if token:
            # Handle both raw token and Bearer format
            if token.startswith("Bearer "):
                token = token[7:]  # Remove "Bearer " prefix
            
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
        
        # If token is not a digit or is None, return None instead of defaulting to demo user
        # This forces the frontend to send a proper token
        return None
    except Exception as e:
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
        
        user_id = DB_CONNECTOR.execute_scalar(
            "SELECT ISNULL(MAX(UserID), 0) + 1 FROM users"
        )
        
        DB_CONNECTOR.execute_non_query(insert_query, (
            username, email, password_hash, salt, 
            username.split()[0] if username else "", 
            username.split()[-1] if ' ' in username else "",
        ))
        
        return user_id
    except Exception as e:
        print(f"Error creating user: {e}")
        return None

def authenticate_user(username: str, password: str) -> Optional[int]:
    """Authenticate user and return user_id if valid"""
    try:
        query = "SELECT UserID, PasswordHash, Salt FROM users WHERE Username = ? AND IsActive = 1"
        result = DB_CONNECTOR.execute_query(query, (username,))
        
        if result and len(result) > 0:
            user_data = result[0]
            if verify_password(password, user_data['PasswordHash'], user_data['Salt']):
                return user_data['UserID']
        
        return None
    except Exception as e:
        print(f"Error authenticating user: {e}")
        return None

# ================= AUTH ENDPOINTS =================

@router.post("/signup", response_model=AuthResponse)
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

@router.post("/signin", response_model=AuthResponse)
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

@router.get("/profile")
async def get_profile(Authorization: str = Header(None)):
    """Get user profile"""
    # Extract token from Authorization header (could be "Bearer {token}" format)
    token = Authorization
    user_id = validate_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    try:
        query = "SELECT Username, Email, FirstName, LastName, CreatedDate, IsOEM, IsAuthorizedReseller, IsTrader, IsServiceProvider FROM users WHERE UserID = ?"
        result = DB_CONNECTOR.execute_query(query, (user_id,))
        
        if result:
            user_data = result[0]
            return {
                "success": True,
                "user": {
                    "id": user_id,
                    "username": user_data["Username"],
                    "email": user_data["Email"],
                    "firstName": user_data["FirstName"],
                    "lastName": user_data["LastName"],
                    "createdDate": user_data["CreatedDate"],
                    "isOEM": bool(user_data["IsOEM"]) if user_data["IsOEM"] is not None else False,
                    "isAuthorizedReseller": bool(user_data["IsAuthorizedReseller"]) if user_data["IsAuthorizedReseller"] is not None else False,
                    "isTrader": bool(user_data["IsTrader"]) if user_data["IsTrader"] is not None else False,
                    "isServiceProvider": bool(user_data["IsServiceProvider"]) if user_data["IsServiceProvider"] is not None else False
                }
            }
        else:
            raise HTTPException(status_code=404, detail="User not found")
            
    except Exception as e:
        print(f"Profile fetch error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post("/profile")
async def update_profile(request: dict, Authorization: str = Header(None)):
    """Update user profile"""
    # Extract token from Authorization header (could be "Bearer {token}" format)
    token = Authorization
    user_id = validate_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    try:
        # Update user profile in database
        conn = DB_MANAGER.get_connection()
        cursor = conn.cursor()
        
        update_fields = []
        update_values = []
        
        # Handle profile fields
        if "firstName" in request:
            update_fields.append("FirstName = ?")
            update_values.append(request["firstName"])
        if "lastName" in request:
            update_fields.append("LastName = ?")
            update_values.append(request["lastName"])
        if "email" in request:
            update_fields.append("Email = ?")
            update_values.append(request["email"])
        if "isOEM" in request:
            update_fields.append("IsOEM = ?")
            update_values.append(1 if request["isOEM"] else 0)
        if "isAuthorizedReseller" in request:
            update_fields.append("IsAuthorizedReseller = ?")
            update_values.append(1 if request["isAuthorizedReseller"] else 0)
        if "isTrader" in request:
            update_fields.append("IsTrader = ?")
            update_values.append(1 if request["isTrader"] else 0)
        if "isServiceProvider" in request:
            update_fields.append("IsServiceProvider = ?")
            update_values.append(1 if request["isServiceProvider"] else 0)
        
        if update_fields:
            update_query = f"UPDATE users SET {', '.join(update_fields)} WHERE UserID = ?"
            update_values.append(user_id)
            cursor.execute(update_query, tuple(update_values))
            conn.commit()
        
        cursor.close()
        conn.close()
        
        return {"success": True, "message": "Profile updated successfully"}
        
    except Exception as e:
        print(f"Profile update error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
