"""
FastAPI application initialization and configuration
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Initialize FastAPI app
app = FastAPI(
    title="GeM Insights API",
    description="API for GeM bid analysis and insights",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Import and include all routes
try:
    from api.routes import auth, bids, scan, keywords, contracts, documents, favorites, company_profile
    app.include_router(auth.router, prefix="/api", tags=["Authentication"])
    app.include_router(bids.router, prefix="/api", tags=["Bids"])
    app.include_router(scan.router, prefix="/api", tags=["Scan"])
    app.include_router(keywords.router, prefix="/api", tags=["Keywords"])
    app.include_router(contracts.router, prefix="/api", tags=["Contracts"])
    app.include_router(documents.router, prefix="/api", tags=["Documents"])
    app.include_router(favorites.router, prefix="/api", tags=["Favorites"])
    app.include_router(company_profile.router, prefix="/api", tags=["CompanyProfile"])
except ImportError as e:
    print(f"Route import error: {e}")
    try:
        app.include_router(auth.router, prefix="/api", tags=["Authentication"])
    except NameError:
        print("Warning: auth router not available")
    try:
        app.include_router(bids.router, prefix="/api", tags=["Bids"])
    except NameError:
        print("Warning: bids router not available")
    try:
        app.include_router(scan.router, prefix="/api", tags=["Scan"])
    except NameError:
        print("Warning: scan router not available")
    try:
        app.include_router(keywords.router, prefix="/api", tags=["Keywords"])
    except NameError:
        print("Warning: keywords router not available")
    try:
        app.include_router(contracts.router, prefix="/api", tags=["Contracts"])
    except NameError:
        print("Warning: contracts router not available")
    try:
        app.include_router(favorites.router, prefix="/api", tags=["Favorites"])
    except NameError:
        print("Warning: favorites router not available")
    try:
        app.include_router(company_profile.router, prefix="/api", tags=["CompanyProfile"])
    except NameError:
        print("Warning: company_profile router not available")

# Templates route is optional; keep it isolated so other routes still load.
try:
    from api.routes import templates
    app.include_router(templates.router, prefix="/api", tags=["Templates"])
except ImportError as e:
    print(f"Templates route import error: {e}")
except Exception as e:
    print(f"Templates route error: {e}")

# Health check endpoint
@app.get("/health")
async def health_check():
    return {"status": "healthy"}
