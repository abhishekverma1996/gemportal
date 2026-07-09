from fastapi import APIRouter, HTTPException, Header
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
from io import BytesIO
import zipfile

from api.routes.auth import validate_token
from services.template_generator import (
    list_templates,
    get_tender_data,
    get_company_profile,
    build_context,
    get_missing_placeholders,
    generate_template_pdf,
)

router = APIRouter()


class GenerateTemplateRequest(BaseModel):
    tender_id: Optional[int] = None
    template_name: str
    logo: Optional[str] = None
    signature: Optional[str] = None
    date: Optional[str] = None
    position: Optional[str] = None
    manual_inputs: Optional[Dict[str, Any]] = None


class GenerateAllTemplatesRequest(BaseModel):
    tender_id: Optional[int] = None
    logo: Optional[str] = None
    signature: Optional[str] = None
    date: Optional[str] = None
    position: Optional[str] = None
    manual_inputs: Optional[Dict[str, Any]] = None


def _merge_manual_inputs(request_body: Dict[str, Any]) -> Dict[str, Any]:
    manual = dict(request_body.get("manual_inputs") or {})
    for key in ["logo", "signature", "date", "position"]:
        if request_body.get(key) is not None:
            manual[key if key != "position" else "designation"] = request_body.get(key)
    return manual


@router.get("/template-form/{tender_id}")
def get_template_form(tender_id: int, Authorization: str = Header(None)):
    token = Authorization
    user_id = validate_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    tender_data = get_tender_data(tender_id)
    company_profile = get_company_profile(user_id)

    return {
        "success": True,
        "templates": list_templates(),
        "tender": tender_data,
        "company_profile": company_profile,
    }


@router.get("/templates")
def list_all_templates(Authorization: str = Header(None)):
    user_id = validate_token(Authorization)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    return {"success": True, "templates": list_templates()}


@router.post("/generate-template")
def generate_template(request: GenerateTemplateRequest, Authorization: str = Header(None)):
    token = Authorization
    user_id = validate_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    tender_data = get_tender_data(request.tender_id) if request.tender_id else {}
    company_profile = get_company_profile(user_id)
    if request.tender_id and not tender_data:
        raise HTTPException(status_code=404, detail="Tender not found")

    manual_inputs = _merge_manual_inputs(request.dict())
    template_name = request.template_name
    if not template_name.endswith(".html"):
        template_name = f"{template_name}.html"

    context = build_context(
        tender_data=tender_data,
        company_profile=company_profile,
        manual_inputs=manual_inputs,
    )
    missing = get_missing_placeholders(template_name, context)
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Missing required placeholders: {', '.join(missing)}",
        )

    try:
        pdf_bytes = generate_template_pdf(
            template_name=template_name,
            tender_data=tender_data,
            company_profile=company_profile,
            manual_inputs=manual_inputs,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Template generation failed: {exc}") from exc

    filename = template_name.replace(".html", ".pdf")
    return StreamingResponse(
        BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.post("/generate-all-templates")
def generate_all_templates(request: GenerateAllTemplatesRequest, Authorization: str = Header(None)):
    token = Authorization
    user_id = validate_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    tender_data = get_tender_data(request.tender_id) if request.tender_id else {}
    company_profile = get_company_profile(user_id)
    if request.tender_id and not tender_data:
        raise HTTPException(status_code=404, detail="Tender not found")

    manual_inputs = _merge_manual_inputs(request.dict())
    templates = list_templates()
    if not templates:
        raise HTTPException(status_code=404, detail="No templates available")

    # Validate placeholders across all templates.
    context = build_context(
        tender_data=tender_data,
        company_profile=company_profile,
        manual_inputs=manual_inputs,
    )
    missing_by_template = {}
    for template_name in templates:
        missing = get_missing_placeholders(template_name, context)
        if missing:
            missing_by_template[template_name] = missing

    if missing_by_template:
        missing_lines = []
        for tname, fields in missing_by_template.items():
            missing_lines.append(f"{tname}: {', '.join(fields)}")
        raise HTTPException(
            status_code=400,
            detail="Missing required placeholders. " + " | ".join(missing_lines),
        )

    zip_buffer = BytesIO()
    try:
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for template_name in templates:
                pdf_bytes = generate_template_pdf(
                    template_name=template_name,
                    tender_data=tender_data,
                    company_profile=company_profile,
                    manual_inputs=manual_inputs,
                )
                pdf_name = template_name.replace(".html", ".pdf")
                zf.writestr(pdf_name, pdf_bytes)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Template generation failed: {exc}") from exc

    zip_buffer.seek(0)
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=all_templates.zip"},
    )
