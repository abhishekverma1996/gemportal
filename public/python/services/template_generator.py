from pathlib import Path
from typing import Dict, Any, Optional, List
from io import BytesIO

from jinja2 import Environment, FileSystemLoader, select_autoescape, meta
from markupsafe import Markup, escape

from services.database import DB_MANAGER


TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
_WEASYPRINT_DLL_HANDLE = None


def _ensure_weasyprint_deps() -> None:
    """Best-effort DLL discovery for WeasyPrint on Windows without changing Python path."""
    global _WEASYPRINT_DLL_HANDLE
    try:
        import os
        import sys
        import ctypes
        if sys.platform != "win32":
            return
        dll_dir = os.environ.get("WEASYPRINT_DLL_DIR", r"C:\msys64\ucrt64\bin")
        if not os.path.isdir(dll_dir):
            return
        if _WEASYPRINT_DLL_HANDLE is None:
            _WEASYPRINT_DLL_HANDLE = os.add_dll_directory(dll_dir)
        os.environ["PATH"] = dll_dir + os.pathsep + os.environ.get("PATH", "")
        # Warm-load core libs to surface missing dependency errors early.
        core_libs = [
            "libintl-8.dll",
            "libiconv-2.dll",
            "libffi-8.dll",
            "libpcre2-8-0.dll",
            "libgobject-2.0-0.dll",
            "libglib-2.0-0.dll",
            "libharfbuzz-0.dll",
            "libfreetype-6.dll",
            "libfontconfig-1.dll",
            "libpng16-16.dll",
            "libjpeg-8.dll",
            "libpixman-1-0.dll",
            "libcairo-2.dll",
            "libpango-1.0-0.dll",
            "libpangocairo-1.0-0.dll",
            "libpangoft2-1.0-0.dll",
            "libgdk_pixbuf-2.0-0.dll",
        ]
        for lib in core_libs:
            lib_path = os.path.join(dll_dir, lib)
            if os.path.isfile(lib_path):
                ctypes.CDLL(lib_path)
    except Exception:
        # Best-effort only; import will fail with a clear error if deps are missing.
        return


def _nl2br(value: Optional[str]) -> Markup:
    if not value:
        return Markup("")
    return Markup("<br/>".join(escape(str(value)).splitlines()))


def _get_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    env.filters["nl2br"] = _nl2br
    return env


def list_templates() -> List[str]:
    if not TEMPLATES_DIR.exists():
        return []
    return sorted([p.name for p in TEMPLATES_DIR.glob("*.html")])


def get_tender_data(tender_id: int) -> Dict[str, Any]:
    bid = DB_MANAGER.get_bid_by_id(tender_id)
    if not bid:
        return {}
    return bid


def get_company_profile(user_id: int) -> Dict[str, Any]:
    return DB_MANAGER.get_company_profile(user_id) or {}


def build_context(
    *,
    tender_data: Dict[str, Any],
    company_profile: Dict[str, Any],
    manual_inputs: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    manual_inputs = manual_inputs or {}

    context = {
        "tender_id": tender_data.get("id") or tender_data.get("bid_id"),
        "tender_ref_no": tender_data.get("bid_no") or tender_data.get("tender_ref_no"),
        "work_name": tender_data.get("item_category")
        or tender_data.get("boq_title")
        or tender_data.get("work_name"),
        "organisation_name": tender_data.get("organisation_name"),
        "department_name": tender_data.get("department_name"),
        "ministry_state_name": tender_data.get("ministry_state_name"),
        "company_name": company_profile.get("company_name") or manual_inputs.get("company_name"),
        "company_address": company_profile.get("company_address") or manual_inputs.get("company_address"),
        "authorized_person": manual_inputs.get("authorized_person"),
        "designation": manual_inputs.get("designation") or manual_inputs.get("position"),
        "authority_name": manual_inputs.get("authority_name"),
        "authority_address": manual_inputs.get("authority_address"),
        "place": manual_inputs.get("place"),
        "date": manual_inputs.get("date"),
        "tender_date": manual_inputs.get("tender_date"),
        "local_content_percent": manual_inputs.get("local_content_percent"),
        "local_value_addition_location": manual_inputs.get("local_value_addition_location"),
        "logo": manual_inputs.get("logo"),
        "signature": manual_inputs.get("signature"),
    }

    # Allow manual inputs to override anything.
    context.update({k: v for k, v in manual_inputs.items() if v is not None})
    return context


def render_template(template_name: str, context: Dict[str, Any]) -> str:
    env = _get_env()
    template = env.get_template(template_name)
    return template.render(**context)


def get_missing_placeholders(template_name: str, context: Dict[str, Any]) -> List[str]:
    env = _get_env()
    source = env.loader.get_source(env, template_name)[0]
    parsed = env.parse(source)
    vars_needed = sorted(meta.find_undeclared_variables(parsed))

    missing = []
    for var in vars_needed:
        value = context.get(var)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(var)
    return missing


def generate_pdf_bytes(html: str) -> bytes:
    buffer = BytesIO()
    # Prefer Playwright (Chromium print-to-PDF) to avoid GTK/Pango/Cairo deps on Windows.
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.set_content(html, wait_until="networkidle")
            pdf_bytes = page.pdf(format="A4", print_background=True)
            browser.close()
        return pdf_bytes
    except Exception:
        # Fallback to WeasyPrint if Playwright is unavailable.
        _ensure_weasyprint_deps()
        from weasyprint import HTML
        HTML(string=html).write_pdf(target=buffer)
        buffer.seek(0)
        return buffer.read()


def generate_template_pdf(
    *,
    template_name: str,
    tender_data: Dict[str, Any],
    company_profile: Dict[str, Any],
    manual_inputs: Optional[Dict[str, Any]] = None,
) -> bytes:
    context = build_context(
        tender_data=tender_data,
        company_profile=company_profile,
        manual_inputs=manual_inputs,
    )
    html = render_template(template_name, context)
    return generate_pdf_bytes(html)
