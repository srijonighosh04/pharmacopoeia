import time
import structlog
from fastapi import FastAPI, Request, Response, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.logging import setup_logging
from app.core.database import get_db
from app.services.rxnav_client import normalize_drug_name, DrugNotFoundError

# Initialize structured logging
setup_logging()
logger = structlog.get_logger(__name__)

app = FastAPI(
    title="Pharmacopoeia Backend",
    description="Python FastAPI backend for medication review and polypharmacy analysis",
    version="0.1.0"
)

# Enable CORS for frontend interactions
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust as needed for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """
    Middleware to log details about incoming HTTP requests and their processing time.
    """
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        method=request.method,
        path=request.url.path,
        ip=request.client.host if request.client else None,
    )
    
    start_time = time.perf_counter()
    logger.info("Request received")
    
    try:
        response: Response = await call_next(request)
        duration = time.perf_counter() - start_time
        logger.info(
            "Request completed",
            status_code=response.status_code,
            duration_ms=round(duration * 1000, 2),
        )
        return response
    except Exception as exc:
        duration = time.perf_counter() - start_time
        logger.error(
            "Request failed",
            error=str(exc),
            duration_ms=round(duration * 1000, 2),
        )
        raise exc

class NormalizeRequest(BaseModel):
    raw_name: str

@app.post("/api/medications/normalize")
async def normalize_medication(payload: NormalizeRequest, db: Session = Depends(get_db)):
    """
    Endpoint to resolve a raw medication name to its RxNorm details.
    Uses local cache first, then queries the NIH RxNav API.
    """
    try:
        result = normalize_drug_name(payload.raw_name, db)
        return result
    except DrugNotFoundError as e:
        logger.warning("Drug normalization failed", raw_name=payload.raw_name, reason=str(e))
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Internal error during drug normalization", raw_name=payload.raw_name, error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error during drug normalization")

@app.get("/health")
async def health_check():
    """
    Basic health check endpoint.
    """
    logger.info("Health check endpoint hit")
    return {"status": "ok"}

@app.on_event("startup")
async def startup_event():
    logger.info("Application starting up")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Application shutting down")
