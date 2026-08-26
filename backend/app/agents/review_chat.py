import os
import json
import structlog
from typing import List, Dict, Any
from anthropic import Anthropic
from sqlalchemy.orm import Session
from app.models.models import Patient, Medication, InteractionFlag, Review, DrugReference

logger = structlog.get_logger(__name__)

def run_review_chat(
    patient_id: str, 
    message: str, 
    history: List[Dict[str, str]], 
    db: Session
) -> str:
    """
    Runs a follow-up conversation session with the clinical pharmacist chat agent.
    Grounds all answers strictly in the patient's context (medications, flags, report).
    Supports tools for retrieving drug details, flag details, and explaining burden calculation logic.
    """
    logger.info("Executing pharmacist chat session", patient_id=patient_id, user_message=message)
    
    # 1. Fetch patient details, medications, flags, and latest review from database
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise ValueError(f"Patient with ID {patient_id} not found")
        
    medications = db.query(Medication).filter(Medication.patient_id == patient_id).all()
    flags = db.query(InteractionFlag).filter(InteractionFlag.patient_id == patient_id).all()
    review = db.query(Review).filter(Review.patient_id == patient_id).order_by(Review.created_at.desc()).first()
    
    meds_list = [
        {"id": str(m.id), "drug_name_raw": m.drug_name_raw, "rxnorm_cui": m.rxnorm_cui}
        for m in medications
    ]
    flags_list = [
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
    
    latest_pharmacist_report = {}
    if review and review.report_json and "agentic_report" in review.report_json:
        latest_pharmacist_report = review.report_json["agentic_report"]
        
    patient_context_data = {
        "patient": {
            "name": patient.name,
            "age": patient.age,
            "sex": patient.sex,
            "renal_function": patient.renal_function.value,
            "hepatic_function": patient.hepatic_function.value
        },
        "medications": meds_list,
        "active_flags": flags_list,
        "latest_pharmacist_report": latest_pharmacist_report
    }
    patient_context_str = json.dumps(patient_context_data, indent=2)

    # 2. Tool implementations
    def tool_get_drug_detail(rxnorm_cui: str) -> str:
        logger.info("Chat tool executed: get_drug_detail", rxnorm_cui=rxnorm_cui)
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

    def tool_get_flag_detail(flag_id: str) -> str:
        logger.info("Chat tool executed: get_flag_detail", flag_id=flag_id)
        flag = db.query(InteractionFlag).filter(InteractionFlag.id == flag_id).first()
        if not flag:
            return f"No flag details found for ID: {flag_id}"
        return json.dumps({
            "id": str(flag.id),
            "flag_type": flag.flag_type.value,
            "severity": flag.severity,
            "involved_medication_ids": flag.involved_medication_ids,
            "description": flag.description,
            "evidence": flag.evidence
        }, indent=2)

    def tool_explain_burden_calculation() -> str:
        logger.info("Chat tool executed: explain_burden_calculation")
        explanation = (
            "Clinical Burden Scoring System Logic:\n\n"
            "1. Anticholinergic Burden:\n"
            "   - Sums the Anticholinergic Cognitive Burden (ACB) scores across all drugs in the profile.\n"
            "   - Threshold: A score of 3+ represents a high burden associated with cognitive impairment and falls (Campbell 2013).\n"
            "   - Severity Mapping: Score=3 maps to 70, Score=4 maps to 85, Score>=5 maps to 95.\n\n"
            "2. Sedative Load:\n"
            "   - Counts medications flagged as CNS depressants (is_sedative=True).\n"
            "   - Threshold: Flagged if 2+ sedating agents are present concurrently.\n"
            "   - Modifier Logic: Base severity (50 for 2, 70 for 3, 85 for 4+) is added to modifiers for geriatric age "
            "     (+10 for age >= 65, +15 for age >= 80) and renal impairment level (+5 for mild, +10 for moderate, +15 for severe), "
            "     representing compounding pharmacokinetic/pharmacodynamic risk. Capped at 100.\n\n"
            "3. Clearance Clustering:\n"
            "   - Checks if a patient has organ function impairment (renal/hepatic) and takes 2+ medications cleared by that impaired pathway.\n"
            "   - Severity: 50 for 2 drugs, 70 for 3, 85 for 4+ competing for clearance.\n\n"
            "4. Duplicate Therapy:\n"
            "   - Triggers when 2+ drugs belong to the same therapeutic drug class (severity: 90).\n\n"
            "5. Overall Risk Scoring (Compounding Model):\n"
            "   - Instead of under-weighting cumulative burdens, we use the compounding formula:\n"
            "     `Overall Score = max(flag_severities) + sum(other_flag_severities * 0.15)` capped at 100.\n"
            "   - This ensures multiple moderate cumulative burden flags correctly compound into a high overall risk rating."
        )
        return explanation

    # 3. Setup Anthropic API client
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY is not configured in the environment variables.")
        
    client = Anthropic(api_key=api_key)
    
    system_prompt = (
        "You are an expert clinical pharmacist assistant holding a follow-up conversation session with a prescriber.\n\n"
        "Grounding Rules:\n"
        "1. You must ground every answer strictly in the patient's data provided in the context.\n"
        "2. If asked about a drug that is NOT in the patient's medication list, you must clearly state "
        "that it is not present in their list and refuse to speculate on its interactions or clinical relevance.\n"
        "3. Avoid giving general medical advice disconnected from this specific review session.\n"
        "4. Your framing should remain expert decision support, precision-oriented, and appropriately cautious.\n\n"
        "Patient Context Data:\n"
        f"{patient_context_str}\n\n"
        "Use the tools provided to query specific drug details, flag details, or explain the burden score formula. "
        "Respond directly in natural conversational prose once you have gathered necessary details."
    )
    
    # 4. Map and validate conversation history
    api_messages = []
    for item in history:
        role = item.get("role")
        content = item.get("content")
        # Ensure role is mapped correctly for Anthropic
        if role in ["user", "assistant"] and content:
            api_messages.append({"role": role, "content": content})
            
    # Append the new user message
    api_messages.append({"role": "user", "content": message})
    
    tools = [
        {
            "name": "get_drug_detail",
            "description": "Query detailed clinical information about a specific drug CUI from the database.",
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
            "name": "get_flag_detail",
            "description": "Query detailed JSON fields of a specific interaction flag from the database using its UUID.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "flag_id": {
                        "type": "string",
                        "description": "The UUID string of the interaction flag."
                    }
                },
                "required": ["flag_id"]
            }
        },
        {
            "name": "explain_burden_calculation",
            "description": "Retrieve detailed documentation on the clinical formulas, modifiers, and weightings used for polypharmacy burden calculations.",
            "input_schema": {
                "type": "object",
                "properties": {}
            }
        }
    ]
    
    # 5. Agent reasoning loop
    final_response_text = ""
    
    for round_idx in range(6):
        logger.info("Chat agent reasoning loop iteration", iteration=round_idx)
        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=2000,
            system=system_prompt,
            messages=api_messages,
            tools=tools
        )
        
        assistant_content = []
        tool_calls = []
        
        for block in response.content:
            if block.type == "text":
                assistant_content.append({"type": "text", "text": block.text})
                final_response_text = block.text
            elif block.type == "tool_use":
                tool_calls.append(block)
                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input
                })
                
        api_messages.append({"role": "assistant", "content": assistant_content})
        
        if not tool_calls:
            # Reached a final text response, break
            break
            
        # Resolve tool calls and pass results back to Claude
        for tc in tool_calls:
            if tc.name == "get_drug_detail":
                cui = tc.input.get("rxnorm_cui")
                res = tool_get_drug_detail(cui)
                api_messages.append({
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tc.id,
                            "content": res
                        }
                    ]
                })
            elif tc.name == "get_flag_detail":
                fid = tc.input.get("flag_id")
                res = tool_get_flag_detail(fid)
                api_messages.append({
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tc.id,
                            "content": res
                        }
                    ]
                })
            elif tc.name == "explain_burden_calculation":
                res = tool_explain_burden_calculation()
                api_messages.append({
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tc.id,
                            "content": res
                        }
                    ]
                })
                
    return final_response_text
