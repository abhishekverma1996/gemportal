from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from typing import Optional

from api.routes.auth import validate_token
from services.database import DB_MANAGER

router = APIRouter()


class CompanyProfileRequest(BaseModel):
    company_name: Optional[str] = None
    company_address: Optional[str] = None
    company_profile_title: Optional[str] = None
    gst_no: Optional[str] = None
    pan_no: Optional[str] = None
    udyam_no: Optional[str] = None
    phone_no: Optional[str] = None
    email_id: Optional[str] = None
    minimum_local_content: Optional[str] = None
    local_value_addition_location: Optional[str] = None
    signatory_name: Optional[str] = None
    authorized_person: Optional[str] = None
    designation: Optional[str] = None
    position_power_of_attorney: Optional[str] = None
    logo_url: Optional[str] = None
    signature_url: Optional[str] = None
    min_avg_annual_turnover_3y: Optional[float] = None
    oem_avg_turnover_3y: Optional[float] = None
    years_of_experience: Optional[int] = None
    is_government_seller: Optional[bool] = None


@router.get("/company-profile")
def get_company_profile(Authorization: str = Header(None)):
    user_id = validate_token(Authorization)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    profile = DB_MANAGER.get_company_profile(user_id) or {}
    return {"success": True, "data": profile}


@router.post("/company-profile")
def save_company_profile(request: CompanyProfileRequest, Authorization: str = Header(None)):
    user_id = validate_token(Authorization)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    ok = DB_MANAGER.upsert_company_profile(user_id, request.dict())
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to save company profile")
    return {"success": True, "message": "Company profile saved"}
