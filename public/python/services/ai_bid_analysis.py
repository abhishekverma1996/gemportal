"""
AI bid analysis helpers.
"""
import io
import json
import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import pdfplumber
import requests

try:
    from docx import Document  # type: ignore
except Exception:  # pragma: no cover
    Document = None


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MAX_SOURCE_CHARS = 12000
MAX_TOTAL_CHARS = 50000
MAX_PDF_PAGES = 40


def _extract_first_url(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    match = re.search(r"https?://[^\s]+", str(value), re.IGNORECASE)
    return match.group(0).rstrip(".,;") if match else None


def _split_semicolon_urls(value: Optional[str]) -> List[str]:
    if not value:
        return []
    parts = [p.strip() for p in str(value).split(";") if p.strip()]
    urls: List[str] = []
    for part in parts:
        if re.match(r"^https?://", part, re.IGNORECASE):
            urls.append(part)
    return urls


def collect_document_links(bid: Dict[str, Any]) -> List[Tuple[str, str]]:
    links: List[Tuple[str, str]] = []

    field_map = [
        ("Bid Document", bid.get("document_link")),
        ("Specification Document", bid.get("specification_document")),
        ("BOQ Detail Document", bid.get("boq_detail_document")),
    ]
    for label, raw in field_map:
        url = _extract_first_url(raw)
        if url:
            links.append((label, url))

    atc_url = _extract_first_url(bid.get("buyer_added_bid_specific_atc"))
    if atc_url:
        links.append(("Buyer Added Bid Specific ATC", atc_url))

    for idx, url in enumerate(_split_semicolon_urls(bid.get("additional_qualification_links")), start=1):
        links.append((f"Additional Qualification Doc {idx}", url))

    # De-dup by URL while preserving order.
    dedup: List[Tuple[str, str]] = []
    seen = set()
    for label, url in links:
        if url in seen:
            continue
        seen.add(url)
        dedup.append((label, url))
    return dedup


def _extract_pdf_text(content: bytes) -> str:
    parts: List[str] = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for idx, page in enumerate(pdf.pages):
            if idx >= MAX_PDF_PAGES:
                break
            txt = page.extract_text() or ""
            if txt.strip():
                parts.append(txt)
    return "\n".join(parts)


def _extract_docx_text(content: bytes) -> str:
    if Document is None:
        return ""
    doc = Document(io.BytesIO(content))
    return "\n".join([p.text for p in doc.paragraphs if p.text and p.text.strip()])


def _extract_csv_text(content: bytes) -> str:
    text = content.decode("utf-8", errors="ignore")
    return text[:MAX_SOURCE_CHARS]


def _extract_excel_text(content: bytes) -> str:
    with io.BytesIO(content) as bio:
        frames = pd.read_excel(bio, sheet_name=None)
    chunks: List[str] = []
    for name, frame in frames.items():
        chunks.append(f"[Sheet: {name}]")
        chunks.append(frame.fillna("").astype(str).head(200).to_csv(index=False))
    return "\n".join(chunks)


def _clean_extracted_text(text: str) -> str:
    if not text:
        return ""
    cleaned = str(text)
    # Remove common PDF glyph noise
    cleaned = re.sub(r"\(cid:\d+\)", " ", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.replace("\x00", " ")
    # Keep readable punctuation/line breaks, collapse excessive spaces
    cleaned = re.sub(r"[^\x09\x0A\x0D\x20-\x7E]+", " ", cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _extract_text_by_type(url: str, content: bytes, content_type: str) -> str:
    lower_url = url.lower()
    ct = (content_type or "").lower()

    if lower_url.endswith(".pdf") or "application/pdf" in ct:
        return _clean_extracted_text(_extract_pdf_text(content))
    if lower_url.endswith(".docx") or "wordprocessingml.document" in ct:
        return _clean_extracted_text(_extract_docx_text(content))
    if lower_url.endswith(".csv") or "text/csv" in ct:
        return _clean_extracted_text(_extract_csv_text(content))
    if lower_url.endswith(".xlsx") or "spreadsheetml.sheet" in ct:
        return _clean_extracted_text(_extract_excel_text(content))
    if lower_url.endswith(".xls") or "application/vnd.ms-excel" in ct:
        return _clean_extracted_text(_extract_excel_text(content))

    # Fallback text decode
    text = content.decode("utf-8", errors="ignore")
    text = re.sub(r"<[^>]+>", " ", text)
    return _clean_extracted_text(re.sub(r"\s+", " ", text).strip())


def build_document_payload(bid: Dict[str, Any], timeout: int = 45) -> Tuple[str, List[Dict[str, str]]]:
    links = collect_document_links(bid)
    if not links:
        return "", []

    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})

    chunks: List[str] = []
    sources: List[Dict[str, str]] = []
    total_chars = 0

    for label, url in links:
        try:
            response = session.get(url, timeout=timeout, allow_redirects=True)
            response.raise_for_status()
            extracted = _extract_text_by_type(url, response.content, response.headers.get("Content-Type", ""))
            extracted = (extracted or "").strip()
            if not extracted:
                continue
            trimmed = extracted[:MAX_SOURCE_CHARS]
            chunks.append(f"[SOURCE: {label}]\nURL: {url}\n{trimmed}")
            sources.append({"label": label, "url": url})
            total_chars += len(trimmed)
            if total_chars >= MAX_TOTAL_CHARS:
                break
        except Exception:
            # Ignore individual document failures and continue.
            continue

    return "\n\n".join(chunks)[:MAX_TOTAL_CHARS], sources


def _clean_json_block(text: str) -> str:
    candidate = text.strip()
    if candidate.startswith("```json") and candidate.endswith("```"):
        candidate = candidate[7:-3].strip()
    elif candidate.startswith("```") and candidate.endswith("```"):
        candidate = candidate[3:-3].strip()
    return candidate


def _as_bullets(value: Any, fallback: str = "") -> List[str]:
    if isinstance(value, list):
        out = [str(v).strip() for v in value if str(v).strip()]
        return out if out else [fallback]
    if isinstance(value, str) and value.strip():
        lines = [ln.strip("- ").strip() for ln in value.splitlines() if ln.strip()]
        return lines if lines else [value.strip()]
    return [fallback] if fallback else []


def _extract_required_docs_from_bid(bid: Dict[str, Any]) -> List[str]:
    raw = str(bid.get("documents_required") or "").strip()
    if not raw or raw.upper() == "N/A":
        return []
    parts = [p.strip() for p in re.split(r",|;|\n", raw) if p.strip()]
    # Remove noisy duplicate tokens while preserving order.
    seen = set()
    out: List[str] = []
    for part in parts:
        key = part.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(part)
    return out[:12]


def _inject_document_requirements(
    payload: Dict[str, Any],
    bid_required_docs: List[str],
    sources: List[Dict[str, str]],
) -> Dict[str, Any]:
    updated = dict(payload or {})
    key_req = _as_bullets(updated.get("key_requirements"))
    eligibility = _as_bullets(updated.get("eligibility"))

    if bid_required_docs:
        key_req.append("Mandatory documents (from bid): " + "; ".join(bid_required_docs))

    # Mention available attached qualification docs.
    additional_labels = [s.get("label", "") for s in sources if "Additional Qualification Doc" in str(s.get("label", ""))]
    if additional_labels:
        key_req.append("Attached supporting documents available: " + ", ".join(additional_labels))

    updated["key_requirements"] = key_req
    updated["eligibility"] = eligibility
    return updated


def _render_template(payload: Dict[str, Any], document_text: str) -> str:
    summary = _as_bullets(payload.get("summary"))
    key_requirements = _as_bullets(payload.get("key_requirements"))
    eligibility = _as_bullets(payload.get("eligibility"))
    financial = _as_bullets(payload.get("financial"))
    dates = _as_bullets(payload.get("important_dates"))
    risks = _as_bullets(payload.get("risks"))
    hidden_points = _as_bullets(payload.get("hidden_rejection_points"))
    location_deps = _as_bullets(payload.get("location_dependencies"))
    operational = _as_bullets(payload.get("mandatory_operational_requirements"))
    critical = _as_bullets(payload.get("critical_clauses"))
    decision = str(payload.get("final_decision") or "Skip with reason not clearly available.")
    doc_section = str(payload.get("document") or document_text[:2000] or "No extractable text.")
    doc_section = _clean_extracted_text(doc_section)[:3000]

    return (
        "SUMMARY:\n" + "\n".join([f"- {x}" for x in summary]) + "\n\n"
        "KEY REQUIREMENTS:\n" + "\n".join([f"- {x}" for x in key_requirements]) + "\n\n"
        "ELIGIBILITY:\n" + "\n".join([f"- {x}" for x in eligibility]) + "\n\n"
        "FINANCIAL:\n" + "\n".join([f"- {x}" for x in financial]) + "\n\n"
        "IMPORTANT DATES:\n" + "\n".join([f"- {x}" for x in dates]) + "\n\n"
        "RISKS:\n" + "\n".join([f"- {x}" for x in risks]) + "\n\n"
        "HIDDEN REJECTION POINTS:\n" + "\n".join([f"- {x}" for x in hidden_points]) + "\n\n"
        "LOCATION DEPENDENCIES:\n" + "\n".join([f"- {x}" for x in location_deps]) + "\n\n"
        "MANDATORY OPERATIONAL REQUIREMENTS:\n" + "\n".join([f"- {x}" for x in operational]) + "\n\n"
        "CRITICAL CLAUSES:\n" + "\n".join([f"- {x}" for x in critical]) + "\n\n"
        "FINAL DECISION:\n"
        f"({decision})\n\n"
        "DOCUMENT:\n"
        f"{doc_section}"
    )


def generate_ai_analysis(
    document_text: str,
    api_key: str,
    model: str = "openai/gpt-4o-mini",
    timeout: int = 90,
) -> str:
    if not document_text.strip():
        raise ValueError("No readable document text could be extracted for AI analysis.")

    prompt = (
        "You are an expert Indian Government Tender Auditor and Bid Risk Analyst.\n\n"

        "Analyze ALL attached tender documents including:\n"
        "- ATC\n"
        "- BOQ\n"
        "- Specification documents\n"
        "- Qualification documents\n"
        "- Additional linked PDFs\n\n"

        "Your job is NOT only to summarize.\n"
        "Your primary job is to detect:\n\n"

        "- Hidden rejection clauses\n"
        "- Technical disqualification risks\n"
        "- Location/office requirements\n"
        "- OEM authorization dependencies\n"
        "- Mandatory certificates/documents\n"
        "- Turnover traps\n"
        "- Experience traps\n"
        "- Local support office requirements\n"
        "- Inspection/testing requirements\n"
        "- Blacklisting/NDA clauses\n"
        "- Operational capability requirements\n"
        "- Conditions that may reject bidder even after eligibility pass\n\n"

        "IMPORTANT:\n"
        "- Even if a clause is written indirectly or inside ATC/supporting docs, highlight it.\n"
        "- Do not only summarize positive eligibility.\n"
        "- Also identify clauses that can practically disqualify the bidder.\n\n"

        "Return STRICT JSON only.\n\n"

        "{\n"
        '  "summary": ["..."],\n'
        '  "key_requirements": ["..."],\n'
        '  "eligibility": ["..."],\n'
        '  "financial": ["..."],\n'
        '  "important_dates": ["..."],\n'
        '  "risks": ["..."],\n'
        '  "hidden_rejection_points": ["..."],\n'
        '  "location_dependencies": ["..."],\n'
        '  "mandatory_operational_requirements": ["..."],\n'
        '  "critical_clauses": ["..."],\n'
        '  "final_decision": "Apply / Skip with reason",\n'
        '  "document": "short cleaned source excerpt"\n'
        "}\n"
    )

    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "You extract structured tender insights. Always output strict JSON only."
            },
            {"role": "user", "content": f"{prompt}\n\nDOCUMENT:\n{document_text}"},
        ],
        "temperature": 0.0,
        "max_tokens": 1800,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    response = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    text = data.get("choices", [{}])[0].get("message", {}).get("content", "") or ""
    cleaned = _clean_json_block(text)
    try:
        parsed = json.loads(cleaned)
    except Exception as e:
        raise ValueError(f"AI returned invalid structured JSON output: {e}") from e

    required_keys = {
        "summary",
        "key_requirements",
        "eligibility",
        "financial",
        "important_dates",
        "risks",
        "hidden_rejection_points",
        "location_dependencies",
        "mandatory_operational_requirements",
        "critical_clauses",
        "final_decision",
        "document",
    }
    missing = [k for k in required_keys if k not in parsed]
    if missing:
        raise ValueError(f"AI JSON missing required keys: {', '.join(missing)}")

    return _render_template(parsed, document_text)


def analyze_bid_documents(
    bid: Dict[str, Any],
    api_key: str,
    model: str = "openai/gpt-4o-mini",
) -> Dict[str, Any]:
    document_text, sources = build_document_payload(bid)
    bid_required_docs = _extract_required_docs_from_bid(bid)

    # Add deterministic context for the model so document checklist is more accurate.
    extra_context = ""
    if bid_required_docs:
        extra_context = "\n\n[BID_REQUIRED_DOCUMENTS]\n- " + "\n- ".join(bid_required_docs)
    analysis = generate_ai_analysis(document_text + extra_context, api_key=api_key, model=model)

    # Post-process to ensure required docs are reflected in final output sections.
    try:
        # Recreate structured payload from rendered output is not reliable; keep simple append.
        if bid_required_docs and "Mandatory documents (from bid):" not in analysis:
            analysis = analysis.replace(
                "KEY REQUIREMENTS:\n",
                "KEY REQUIREMENTS:\n- Mandatory documents (from bid): " + "; ".join(bid_required_docs) + "\n",
                1,
            )
    except Exception:
        pass
    return {
        "analysis": analysis,
        "sources": sources,
        "source_count": len(sources),
        "document_chars": len(document_text),
        "model": model,
    }
