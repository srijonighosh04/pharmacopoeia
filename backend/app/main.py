import time
import structlog
import uuid
from typing import List, Dict, Any
from fastapi import FastAPI, Request, Response, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.logging import setup_logging
from app.core.database import get_db
from app.services.rxnav_client import normalize_drug_name, DrugNotFoundError

from app.models.models import Patient, Medication, InteractionFlag, Review, FlagType, DrugReference
from app.services.interaction_detectors.pairwise import check_pairwise_interactions
from app.services.interaction_detectors.burden import (
    get_reference_map, 
    calculate_anticholinergic_burden, 
    calculate_sedative_load, 
    detect_duplicate_therapy, 
    detect_clearance_clustering, 
    combine_and_score
)
from app.agents.review_agent import run_review_agent
from app.agents.review_chat import run_review_chat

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

@app.get("/api/reviews")
async def get_all_reviews(db: Session = Depends(get_db)):
    """
    Retrieves all past reviews across patients, including names, scores, and dates.
    """
    try:
        reviews = db.query(Review).order_by(Review.created_at.desc()).all()
        results = []
        for r in reviews:
            patient = db.query(Patient).filter(Patient.id == r.patient_id).first()
            results.append({
                "id": str(r.id),
                "patient_id": str(r.patient_id),
                "patient_name": patient.name if patient else "Unknown",
                "overall_risk_score": r.overall_risk_score,
                "created_at": r.created_at.isoformat()
            })
        return results
    except Exception as e:
        logger.error("Error fetching reviews list", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error fetching reviews")

@app.get("/api/patients")
async def get_patients(db: Session = Depends(get_db)):
    """
    Retrieves all patients with their details and latest review risk scores.
    """
    try:
        patients = db.query(Patient).all()
        results = []
        for p in patients:
            latest_review = db.query(Review).filter(Review.patient_id == p.id).order_by(Review.created_at.desc()).first()
            score = latest_review.overall_risk_score if latest_review else None
            results.append({
                "id": str(p.id),
                "name": p.name,
                "age": p.age,
                "sex": p.sex,
                "renal_function": p.renal_function.value,
                "hepatic_function": p.hepatic_function.value,
                "latest_score": score
            })
        return results
    except Exception as e:
        logger.error("Error fetching patients list", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error fetching patients")

@app.get("/api/patients/{patient_id}")
async def get_patient_details(patient_id: str, db: Session = Depends(get_db)):
    """
    Retrieves specific patient profile, medications, flags, and review history.
    """
    try:
        try:
            pat_uuid = uuid.UUID(patient_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid UUID format for patient ID")
            
        patient = db.query(Patient).filter(Patient.id == pat_uuid).first()
        if not patient:
            raise HTTPException(status_code=404, detail=f"Patient with ID {patient_id} not found")
            
        medications = db.query(Medication).filter(Medication.patient_id == pat_uuid).all()
        latest_review = db.query(Review).filter(Review.patient_id == pat_uuid).order_by(Review.created_at.desc()).first()
        flags = db.query(InteractionFlag).filter(InteractionFlag.patient_id == pat_uuid).all()
        
        flags_json = [
            {
                "id": str(f.id),
                "flag_type": f.flag_type.value,
                "severity": f.severity,
                "involved_medication_ids": f.involved_medication_ids,
                "description": f.description,
                "evidence": f.evidence
            }
            for f in flags
        ]
        
        return {
            "patient": {
                "id": str(patient.id),
                "name": patient.name,
                "age": patient.age,
                "sex": patient.sex,
                "renal_function": patient.renal_function.value,
                "hepatic_function": patient.hepatic_function.value
            },
            "medications": [
                {
                    "id": str(m.id),
                    "drug_name_raw": m.drug_name_raw,
                    "rxnorm_cui": m.rxnorm_cui,
                    "dose": m.dose,
                    "frequency": m.frequency,
                    "reference": {
                        "generic_name": ref.generic_name if ref else None,
                        "drug_class": ref.drug_class if ref else "Unknown",
                        "anticholinergic_score": ref.anticholinergic_score if ref else 0,
                        "is_sedative": ref.is_sedative if ref else False,
                        "is_renally_cleared": ref.is_renally_cleared if ref else False,
                        "is_hepatically_cleared": ref.is_hepatically_cleared if ref else False
                    } if (ref := db.query(DrugReference).filter(DrugReference.rxnorm_cui == m.rxnorm_cui).first()) else None
                } for m in medications
            ],
            "latest_review": {
                "id": str(latest_review.id),
                "overall_risk_score": latest_review.overall_risk_score,
                "report_json": latest_review.report_json,
                "created_at": latest_review.created_at.isoformat()
            } if latest_review else None,
            "active_flags": flags_json
        }
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error("Error fetching patient details", patient_id=patient_id, error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error fetching patient details")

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

@app.post("/api/patients/{patient_id}/review")
async def review_patient_medications(patient_id: str, db: Session = Depends(get_db)):
    """
    Runs both pairwise and cumulative burden interaction detectors for the patient,
    logs results to interaction_flags, calculates overall risk score, and saves the review.
    """
    try:
        try:
            pat_uuid = uuid.UUID(patient_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid UUID format for patient ID")
            
        patient = db.query(Patient).filter(Patient.id == pat_uuid).first()
        if not patient:
            raise HTTPException(status_code=404, detail=f"Patient with ID {patient_id} not found")
            
        # Get active medications
        medications = db.query(Medication).filter(Medication.patient_id == pat_uuid).all()
        if not medications:
            return {
                "patient_name": patient.name,
                "overall_risk_score": 0,
                "flags": [],
                "message": "Patient has no active medications to review."
            }

        # Clear existing flags for the patient to avoid duplication
        db.query(InteractionFlag).filter(InteractionFlag.patient_id == pat_uuid).delete()
        db.commit()

        # Run Phase 4: Pairwise Interaction Detection
        pairwise_flags = check_pairwise_interactions(medications, db=None)

        # Run Phase 5: Cumulative Burden Detection
        ref_map = get_reference_map(medications, db)
        
        burden_flags = []
        
        # 1. Anticholinergic
        ach_flag = calculate_anticholinergic_burden(medications, ref_map)
        if ach_flag:
            burden_flags.append(ach_flag)
            
        # 2. Sedative
        sed_flag = calculate_sedative_load(medications, patient, ref_map)
        if sed_flag:
            burden_flags.append(sed_flag)
            
        # 3. Duplication
        dup_flags = detect_duplicate_therapy(medications, ref_map)
        burden_flags.extend(dup_flags)
        
        # 4. Clearance Clustering
        clear_flags = detect_clearance_clustering(medications, patient, ref_map)
        burden_flags.extend(clear_flags)

        # Combine all flags
        all_flags = pairwise_flags + burden_flags

        # Save all flags to interaction_flags table
        for f in all_flags:
            evidence_dict = dict(f["evidence"]) if f.get("evidence") else {}
            if "mechanism_type" in f:
                evidence_dict["mechanism_type"] = f["mechanism_type"]
            flag_model = InteractionFlag(
                patient_id=pat_uuid,
                flag_type=FlagType(f["flag_type"]),
                severity=f["severity"],
                involved_medication_ids=f["involved_medication_ids"],
                description=f["description"],
                evidence=evidence_dict
            )
            db.add(flag_model)

        # Calculate overall score
        overall_score = combine_and_score(all_flags)

        # Save Review
        review = Review(
            patient_id=pat_uuid,
            overall_risk_score=overall_score,
            report_json={
                "patient": {
                    "id": str(patient.id),
                    "name": patient.name,
                    "age": patient.age,
                    "sex": patient.sex,
                    "renal_function": patient.renal_function.value,
                    "hepatic_function": patient.hepatic_function.value
                },
                "medications": [
                    {
                        "id": str(m.id),
                        "name": m.drug_name_raw,
                        "rxnorm_cui": m.rxnorm_cui
                    } for m in medications
                ],
                "flags": all_flags
            }
        )
        db.add(review)
        db.commit()

        return {
            "review_id": str(review.id),
            "patient_name": patient.name,
            "overall_risk_score": overall_score,
            "flags": all_flags
        }
        
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error("Error during patient review execution", patient_id=patient_id, error=str(e))
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")

@app.post("/api/patients/{patient_id}/generate-report")
async def generate_patient_pharmacist_report(patient_id: str, db: Session = Depends(get_db)):
    """
    Runs the clinical pharmacist agent to review patient medications and flags,
    generates a detailed structured pharmacist report, and saves it to reviews.report_json.
    """
    try:
        try:
            pat_uuid = uuid.UUID(patient_id)
          # Convert path string parameter to UUID
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid UUID format for patient ID")
            
          # Verify patient existence
        patient = db.query(Patient).filter(Patient.id == pat_uuid).first()
        if not patient:
            raise HTTPException(status_code=404, detail=f"Patient with ID {patient_id} not found")
            
        # Get the latest review record for this patient.
        # If none exists, run the review process first to calculate the flags and score!
        review = db.query(Review).filter(Review.patient_id == pat_uuid).order_by(Review.created_at.desc()).first()
        
        if not review:
            # Run review process dynamically if none exists
            logger.info("No prior review found for patient. Running review engine first.", patient_id=patient_id)
            await review_patient_medications(patient_id, db)
            # Re-fetch latest review
            review = db.query(Review).filter(Review.patient_id == pat_uuid).order_by(Review.created_at.desc()).first()
            
        if not review:
            raise HTTPException(status_code=500, detail="Failed to run prior review calculation for patient")

        # Run the agentic report generator
        agent_report = run_review_agent(pat_uuid, db)
        
        # Merge report into the review record under the "agentic_report" key
        report_json = dict(review.report_json) if review.report_json else {}
        report_json["agentic_report"] = agent_report
        review.report_json = report_json
        
        # Mark state modification so SQLAlchemy detects change in JSON
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(review, "report_json")
        
        db.commit()
        
        return agent_report
        
    except HTTPException as he:
        raise he
    except ValueError as ve:
        logger.warning("Value error during report generation", patient_id=patient_id, error=str(ve))
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error("Error during agentic report generation", patient_id=patient_id, error=str(e))
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    conversation_history: List[ChatMessage]

@app.post("/api/patients/{patient_id}/chat")
async def chat_with_pharmacist_agent(patient_id: str, payload: ChatRequest, db: Session = Depends(get_db)):
    """
    API endpoint for prescribers to have follow-up conversations with the clinical pharmacist chat agent.
    Appends chat history to the latest Review's report_json.
    """
    try:
        try:
            pat_uuid = uuid.UUID(patient_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid UUID format for patient ID")
            
        patient = db.query(Patient).filter(Patient.id == pat_uuid).first()
        if not patient:
            raise HTTPException(status_code=404, detail=f"Patient with ID {patient_id} not found")
            
        # Fetch the latest review
        review = db.query(Review).filter(Review.patient_id == pat_uuid).order_by(Review.created_at.desc()).first()
        if not review:
            # Run review dynamically first
            logger.info("No prior review found for patient. Running review engine first.", patient_id=patient_id)
            await review_patient_medications(patient_id, db)
            review = db.query(Review).filter(Review.patient_id == pat_uuid).order_by(Review.created_at.desc()).first()
            
        if not review:
            raise HTTPException(status_code=500, detail="Failed to run prior review calculation for patient")
            
        # Map conversation history list of Pydantic models to dicts
        history_list = [{"role": msg.role, "content": msg.content} for msg in payload.conversation_history]
        
        # Execute chat agent ReAct loop
        response_text = run_review_chat(pat_uuid, payload.message, history_list, db)
        
        # Persist chat history in review.report_json
        report_json = dict(review.report_json) if review.report_json else {}
        chat_history = report_json.get("chat_history", [])
        chat_history.append({"role": "user", "content": payload.message})
        chat_history.append({"role": "assistant", "content": response_text})
        report_json["chat_history"] = chat_history
        review.report_json = report_json
        
        # Mark state modification so SQLAlchemy detects change in JSON
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(review, "report_json")
        
        db.commit()
        
        return {"response": response_text}
        
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error("Error during agentic chat session", patient_id=patient_id, error=str(e))
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")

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
