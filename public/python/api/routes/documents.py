"""
Document proxy endpoint for handling GeM document access
"""
from fastapi import APIRouter, HTTPException, Query, Path
from fastapi.responses import StreamingResponse
import httpx
from urllib.parse import unquote

router = APIRouter()

# We'll create clients dynamically to handle different headers per request
# Global client is no longer needed

async def _proxy_document_impl(
    url: str = Query(..., description="URL of the document to proxy"),
    token: str = Query(None, description="Authentication token for GeM access"),
    filename: str = Query(None, description="Preferred filename for browser/pdf viewer")
):
    """
    Proxy document requests to bypass CORS restrictions
    
    This endpoint:
    - Fetches documents from mkp.gem.gov.in
    - Streams the response to the frontend
    - Removes Content-Disposition headers that force downloads
    - Sets appropriate CORS headers
    - Preserves original Content-Type
    """
    
    # Validate URL domain - allow GeM document domains
    if (
        "mkp.gem.gov.in" not in url
        and "bidplus.gem.gov.in" not in url
        and "fulfilment.gem.gov.in" not in url
    ):
        raise HTTPException(
            status_code=400, 
            detail="Only GeM document domains are allowed for proxying"
        )
    
    try:
        # GeM static document links behave like browser downloads. Do not forward
        # the app token as a Bearer token to GeM; values like "7" can make GeM
        # reject otherwise public upload_nas files.
        request_headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;q=0.9,"
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,"
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document,"
                "application/pdf,*/*;q=0.8"
            ),
            "Referer": "https://bidplus.gem.gov.in/",
        }
        
        # Create a temporary client for this request with the headers
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0), follow_redirects=True) as temp_client:
            # Fetch the document
            response = await temp_client.get(url, headers=request_headers)
        response.raise_for_status()
        
        # Prepare headers for proxy response
        proxy_headers = {}
        
        # Preserve Content-Type
        if 'content-type' in response.headers:
            proxy_headers['content-type'] = response.headers['content-type']
        
        # Set inline Content-Disposition with original filename so browser viewer
        # shows meaningful name instead of generic proxy path.
        if filename:
            safe_name = unquote(filename).replace('"', '')
            proxy_headers['content-disposition'] = f'inline; filename="{safe_name}"; filename*=UTF-8\'\'{filename}'
        else:
            proxy_headers['content-disposition'] = 'inline'
        
        # Add CORS headers
        proxy_headers['access-control-allow-origin'] = '*'
        proxy_headers['access-control-allow-methods'] = 'GET, OPTIONS'
        proxy_headers['access-control-allow-headers'] = '*'
        
        # Stream the response
        return StreamingResponse(
            response.iter_bytes(),
            status_code=response.status_code,
            headers=proxy_headers,
            media_type=response.headers.get('content-type', 'application/octet-stream')
        )
        
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=408, 
            detail="Request timeout while fetching document"
        )
    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"Failed to fetch document: {e.response.status_code}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@router.get("/proxy-document")
async def proxy_document(
    url: str = Query(..., description="URL of the document to proxy"),
    token: str = Query(None, description="Authentication token for GeM access"),
    filename: str = Query(None, description="Preferred filename for browser/pdf viewer")
):
    return await _proxy_document_impl(url=url, token=token, filename=filename)

@router.get("/proxy-document/{filename}")
async def proxy_document_with_name(
    filename: str = Path(..., description="Display filename"),
    url: str = Query(..., description="URL of the document to proxy"),
    token: str = Query(None, description="Authentication token for GeM access")
):
    return await _proxy_document_impl(url=url, token=token, filename=filename)

@router.options("/proxy-document")
async def proxy_document_options():
    """Handle CORS preflight requests"""
    return {
        "access-control-allow-origin": "*",
        "access-control-allow-methods": "GET, OPTIONS",
        "access-control-allow-headers": "*"
    }
