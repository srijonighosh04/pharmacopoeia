import os
import json
import structlog
from typing import List, Dict, Any
from pydantic import BaseModel
from anthropic import Anthropic
from sqlalchemy.orm import Session
from app.models.models import Patient, Medication, InteractionFlag, DrugReference

logger = structlog.get_logger(__name__)

class RankedConcern(BaseModel):
    concern: str
    explanation: str
    involved_drugs: List[str]
    urgency: str  # enum constraint: "high", "medium", "low"

class PharmacistReport(BaseModel):
    executive_summary: str
    ranked_concerns: List[RankedConcern]
    cumulative_burden_summary: str
    recommended_actions: List[str]
    confidence_level: str  # enum constraint: "high", "medium", "low"

def run_review_agent(patient_id: str, db: Session) -> Dict[str, Any]:
    """
    Executes the clinical pharmacist assistant ReAct agent using Anthropic's Claude 3.5 Sonnet.
    Takes a patient's medication list, active interaction flags, and renal/hepatic parameters
    and compiles a structured, Pydantic-validated medication reconciliation report.
    """
    logger.info("Executing pharmacist agent review", patient_id=patient_id)
    
    # 1. Fetch patient and active medications/flags context from the database
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise ValueError(f"Patient with ID {patient_id} not found")
        
    medications = db.query(Medication).filter(Medication.patient_id == patient_id).all()
    flags = db.query(InteractionFlag).filter(InteractionFlag.patient_id == patient_id).all()
    
    meds_list = [
        {
            "id": str(m.id),
            "drug_name_raw": m.drug_name_raw,
            "rxnorm_cui": m.rxnorm_cui
        }
        for m in medications
    ]
    flags_list = [
        {
            "flag_type": f.flag_type.value,
            "severity": f.severity,
            "involved_medication_ids": f.involved_medication_ids,
            "description": f.description,
            "evidence": f.evidence
        }
        for f in flags
    ]
    
    patient_context_data = {
        "patient": {
            "name": patient.name,
            "age": patient.age,
            "sex": patient.sex,
            "renal_function": patient.renal_function.value,
            "hepatic_function": patient.hepatic_function.value
        },
        "medications": meds_list,
        "active_flags": flags_list
    }
    
    patient_context_str = json.dumps(patient_context_data, indent=2)

    # 2. Define database query tools for the ReAct loop
    def tool_get_patient_context() -> str:
        logger.info("Agent tool executed: get_patient_context")
        return patient_context_str
        
    def tool_get_drug_detail(rxnorm_cui: str) -> str:
        logger.info("Agent tool executed: get_drug_detail", rxnorm_cui=rxnorm_cui)
        ref = db.query(DrugReference).filter(DrugReference.rxnorm_cui == rxnorm_cui).first()
        if not ref:
            return f"No reference information found for drug with RxCUI: {rxnorm_cui}"
        return json.dumps({
            "rxnorm_cui": ref.rxnorm_cui,
            "generic_name": ref.generic_name,
            "drug_class": ref.drug_class,
            "anticholinergic_score": ref.anticholinergic_score,
            "is_sedative": ref.is_sedative,
            "is_renally_cleared": ref.is_renally_cleared,
            "is_hepatically_cleared": ref.is_hepatically_cleared
        }, indent=2)

    # 3. Setup Anthropic API client
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        logger.error("ANTHROPIC_API_KEY env variable is missing")
        raise ValueError("ANTHROPIC_API_KEY is not configured in the environment variables.")
        
    client = Anthropic(api_key=api_key)
    
    system_prompt = (
        "You are an expert clinical pharmacist assistant producing a structured medication reconciliation report "
        "for a prescriber. Your role is strictly decision support; you must provide evidence-based, "
        "precise, and appropriately cautious evaluations, never diagnosing or directing changes without "
        "prescriber judgment.\n\n"
        "Instructions:\n"
        "1. Step by step, review all interaction flags (pairwise interactions AND cumulative burden scores together).\n"
        "2. Identify combined hazards (e.g. sedative load + renal clearance clustering + age/renal impairment).\n"
        "3. Explicitly distinguish single clear drug-drug interactions from cumulative burden findings in your narrative, "
        "explaining that cumulative burden represents a holistic list-wide load rather than a single medication problem.\n"
        "4. Rank concerns in order of real-world clinical significance (most critical first), explaining the rationale.\n"
        "5. Recommend concrete, actionable next steps for the prescriber.\n\n"
        "Use the tools provided to query patient context and drug detail. "
        "When your analysis is complete, submit your report using the `submit_pharmacist_report` tool."
    )
    
    messages = [
        {
            "role": "user",
            "content": (
                "Please review the medication profile for this patient. "
                "Call the `get_patient_context` tool to retrieve their details and flags. "
                "Analyze them, query drug details if needed, and submit your report."
            )
        }
    ]
    
    tools = [
        {
            "name": "get_patient_context",
            "description": "Retrieve full patient clinical profile (age, sex, renal/hepatic function levels, active medications list, and interaction flags).",
            "input_schema": {
                "type": "object",
                "properties": {}
            }
        },
        {
            "name": "get_drug_detail",
            "description": "Query detailed information about a specific drug CUI (anticholinergic score, sedative flag, clearance pathways, class) from the clinical database.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "rxnorm_cui": {
                        "type": "string",
                        "description": "The RxNorm Concept Unique Identifier (CUI) for the drug."
                    }
                },
                "required": ["rxnorm_cui"]
            }
        },
        {
            "name": "submit_pharmacist_report",
            "description": "Submit the final structured clinical pharmacist reconciliation report.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "executive_summary": {
                        "type": "string",
                        "description": "Narrative clinical summary focusing on the overall patient profile, combined risks, and decision support framing."
                    },
                    "ranked_concerns": {
                        "type": "array",
                        "description": "A ranked list of concerns, ordered by real-world clinical significance first.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "concern": {
                                    "type": "string",
                                    "description": "Title of the clinical concern (e.g. Additive CNS Sedative Load)."
                                },
                                "explanation": {
                                    "type": "string",
                                    "description": "Detailed clinical explanation of why this is a concern, citing patient parameters, severity, and mechanism."
                                },
                                "involved_drugs": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "description": "List of drugs contributing to this concern."
                                },
                                "urgency": {
                                    "type": "string",
                                    "enum": ["high", "medium", "low"],
                                    "description": "Urgency rating for addressing this concern."
                                }
                            },
                            "required": ["concern", "explanation", "involved_drugs", "urgency"]
                        }
                    },
                    "cumulative_burden_summary": {
                        "type": "string",
                        "description": "A specific summary focusing on cumulative burden aspects (anticholinergic burden, clearance competition, sedative loads) explaining that no single drug is the sole cause."
                    },
                    "recommended_actions": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Actionable, concrete recommendations for the prescriber (e.g. assess renal clearance, taper dosage)."
                    },
                    "confidence_level": {
                        "type": "string",
                        "enum": ["high", "medium", "low"],
                        "description": "Confidence level in the assessment."
                    }
                },
                "required": [
                    "executive_summary",
                    "ranked_concerns",
                    "cumulative_burden_summary",
                    "recommended_actions",
                    "confidence_level"
                ]
            }
        }
    ]
    
    final_report = None
    
    # 4. Execute the ReAct loop
    for round_idx in range(8):
        logger.info("Agent loop iteration", iteration=round_idx)
        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=4000,
            system=system_prompt,
            messages=messages,
            tools=tools
        )
        
        # Parse assistant blocks
        assistant_content = []
        tool_calls = []
        
        for block in response.content:
            if block.type == "text":
                assistant_content.append({"type": "text", "text": block.text})
            elif block.type == "tool_use":
                tool_calls.append(block)
                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input
                })
                
        # Append assistant message to list
        messages.append({"role": "assistant", "content": assistant_content})
        
        if not tool_calls:
            logger.info("Agent finished thinking without calling tools")
            break
            
        report_submitted = False
        
        for tc in tool_calls:
            if tc.name == "get_patient_context":
                res = tool_get_patient_context()
                messages.append({
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tc.id,
                            "content": res
                        }
                    ]
                })
            elif tc.name == "get_drug_detail":
                cui = tc.input.get("rxnorm_cui")
                res = tool_get_drug_detail(cui)
                messages.append({
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tc.id,
                            "content": res
                        }
                    ]
                })
            elif tc.name == "submit_pharmacist_report":
                logger.info("Agent submitted the reconciliation report")
                final_report = tc.input
                report_submitted = True
                messages.append({
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tc.id,
                            "content": "Report successfully submitted."
                        }
                    ]
                })
                
        if report_submitted:
            break
            
    if not final_report:
        logger.error("Agent run completed but no report was submitted")
        raise ValueError("Agent failed to submit the final structured pharmacist report.")
        
    # 5. Validate the structured report against Pydantic schema to ensure consistency
    validated_report = PharmacistReport(**final_report)
    return validated_report.model_dump()
