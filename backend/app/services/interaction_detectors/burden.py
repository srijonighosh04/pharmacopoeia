from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from app.models.models import Medication, Patient, DrugReference, InteractionFlag, FlagType, ImpairmentLevel

def get_reference_map(medications: List[Medication], db: Session) -> Dict[str, DrugReference]:
    """
    Helper function to load drug reference details for all CUIs in the medication list.
    """
    cuis = [m.rxnorm_cui for m in medications if m.rxnorm_cui]
    if not cuis:
        return {}
    refs = db.query(DrugReference).filter(DrugReference.rxnorm_cui.in_(cuis)).all()
    return {ref.rxnorm_cui: ref for ref in refs}

def calculate_anticholinergic_burden(
    medications: List[Medication], 
    ref_map: Dict[str, DrugReference]
) -> Optional[Dict[str, Any]]:
    """
    Sums the anticholinergic_score across all medications and flags if it crosses
    the clinical threshold of 3+ (Boustani/Campbell ACB scale).
    """
    total_score = 0
    contributing_drugs = []
    involved_ids = []
    
    for med in medications:
        ref = ref_map.get(med.rxnorm_cui)
        if ref and ref.anticholinergic_score > 0:
            total_score += ref.anticholinergic_score
            contributing_drugs.append({
                "generic_name": ref.generic_name,
                "drug_name_raw": med.drug_name_raw,
                "score": ref.anticholinergic_score
            })
            involved_ids.append(str(med.id))
            
    if total_score >= 3:
        # Scale severity based on score: 3 -> 70, 4 -> 85, >=5 -> 95
        if total_score == 3:
            severity = 70
        elif total_score == 4:
            severity = 85
        else:
            severity = 95
            
        return {
            "flag_type": "anticholinergic_burden",
            "severity": severity,
            "involved_medication_ids": involved_ids,
            "involved_medications": [d["drug_name_raw"] for d in contributing_drugs],
            "description": f"High cumulative anticholinergic burden (Total Score: {total_score}) detected. "
                           f"This additive exposure significantly increases the risk of cognitive decline, "
                           f"confusion, dry mouth, urinary retention, constipation, blurred vision, and falls in elderly individuals. "
                           f"Note: No single medication may be the sole cause; the risk arises from the collective, cumulative effect "
                           f"of multiple anticholinergic agents.",
            "evidence": {
                "total_score": total_score,
                "threshold": 3,
                "contributing_drugs": contributing_drugs
            }
        }
    return None

def calculate_sedative_load(
    medications: List[Medication], 
    patient: Patient,
    ref_map: Dict[str, DrugReference]
) -> Optional[Dict[str, Any]]:
    """
    Checks for concurrent central nervous system depressants (is_sedative).
    Flags if 2+ are present, scaling severity by patient age and renal function.
    """
    sedative_drugs = []
    involved_ids = []
    
    for med in medications:
        ref = ref_map.get(med.rxnorm_cui)
        if ref and ref.is_sedative:
            sedative_drugs.append({
                "generic_name": ref.generic_name,
                "drug_name_raw": med.drug_name_raw
            })
            involved_ids.append(str(med.id))
            
    count = len(sedative_drugs)
    if count >= 2:
        # Base severity: 50 for 2, 70 for 3, 85 for 4+
        if count == 2:
            severity = 50
        elif count == 3:
            severity = 70
        else:
            severity = 85
            
        # Age modifier: +10 if age >= 65, +15 if age >= 80
        if patient.age >= 80:
            severity += 15
        elif patient.age >= 65:
            severity += 10
            
        # Renal modifier: +5 for mild, +10 for moderate, +15 for severe
        if patient.renal_function == ImpairmentLevel.severe_impairment:
            severity += 15
        elif patient.renal_function == ImpairmentLevel.moderate_impairment:
            severity += 10
        elif patient.renal_function == ImpairmentLevel.mild_impairment:
            severity += 5
            
        severity = min(100, severity)
        
        return {
            "flag_type": "sedative_load",
            "severity": severity,
            "involved_medication_ids": involved_ids,
            "involved_medications": [d["drug_name_raw"] for d in sedative_drugs],
            "description": f"Significant cumulative sedative load detected (active CNS depressants: {count}). "
                           f"Additive central nervous system depressant effects significantly increase the risk of somnolence, "
                           f"cognitive impairment, ataxia, gait instability, falls, and fractures in geriatrics. "
                           f"This hazard is compounded by patient risk factors (Age: {patient.age}, "
                           f"Renal Function: {patient.renal_function.value}). Note: No single drug is the sole cause; "
                           f"risk is cumulative across all sedatives.",
            "evidence": {
                "sedative_drugs_count": count,
                "patient_age": patient.age,
                "renal_function": patient.renal_function.value,
                "sedative_drugs": sedative_drugs
            }
        }
    return None

def detect_duplicate_therapy(
    medications: List[Medication], 
    ref_map: Dict[str, DrugReference]
) -> List[Dict[str, Any]]:
    """
    Identifies duplicate therapeutic classes. Flags when 2+ medications share the same class.
    """
    class_groups: Dict[str, List[Medication]] = {}
    
    for med in medications:
        ref = ref_map.get(med.rxnorm_cui)
        if ref and ref.drug_class and ref.drug_class.lower() not in ["unknown", "none", ""]:
            class_groups.setdefault(ref.drug_class, []).append(med)
            
    flags = []
    for drug_class, meds in class_groups.items():
        if len(meds) >= 2:
            involved_ids = [str(m.id) for m in meds]
            involved_names = [m.drug_name_raw for m in meds]
            
            flags.append({
                "flag_type": "duplicate_therapy",
                "severity": 90,
                "involved_medication_ids": involved_ids,
                "involved_medications": involved_names,
                "description": f"Therapeutic duplication detected: multiple concurrent medications from the class "
                               f"'{drug_class}' (drugs: {', '.join(involved_names)}). This increases the risk of "
                               f"class-specific toxicities and adverse drug reactions without providing additive therapeutic "
                               f"benefits. Clinical review is required to verify if this duplication is intentional.",
                "evidence": {
                    "drug_class": drug_class,
                    "duplicate_medications": [{"id": str(m.id), "name": m.drug_name_raw} for m in meds]
                }
            })
    return flags

def detect_clearance_clustering(
    medications: List[Medication], 
    patient: Patient,
    ref_map: Dict[str, DrugReference]
) -> List[Dict[str, Any]]:
    """
    Identifies clearance pathway conflicts. If the patient has renal or hepatic impairment,
    flags when 2+ medications compete for that same impaired organ system.
    """
    flags = []
    
    # 1. Renal clearance clustering
    if patient.renal_function != ImpairmentLevel.normal:
        renal_meds = []
        involved_ids = []
        for med in medications:
            ref = ref_map.get(med.rxnorm_cui)
            if ref and ref.is_renally_cleared:
                renal_meds.append(med.drug_name_raw)
                involved_ids.append(str(med.id))
                
        count = len(renal_meds)
        if count >= 2:
            # Severity: 50 for 2, 70 for 3, 85 for 4+
            severity = 50 if count == 2 else 70 if count == 3 else 85
            flags.append({
                "flag_type": "clearance_clustering",
                "severity": severity,
                "involved_medication_ids": involved_ids,
                "involved_medications": renal_meds,
                "description": f"Renal clearance clustering detected: {count} medications compete for a reduced renal "
                               f"clearance pathway in a patient with {patient.renal_function.value}. Compounding clearance "
                               f"demands increase the risk of drug accumulation, prolonged drug half-lives, and systemic toxicity. "
                               f"Renal function and dosages should be monitored closely.",
                "evidence": {
                    "impaired_organ": "kidney",
                    "renal_function": patient.renal_function.value,
                    "competing_drugs": renal_meds
                }
            })
            
    # 2. Hepatic clearance clustering
    if patient.hepatic_function != ImpairmentLevel.normal:
        hepatic_meds = []
        involved_ids = []
        for med in medications:
            ref = ref_map.get(med.rxnorm_cui)
            if ref and ref.is_hepatically_cleared:
                hepatic_meds.append(med.drug_name_raw)
                involved_ids.append(str(med.id))
                
        count = len(hepatic_meds)
        if count >= 2:
            severity = 50 if count == 2 else 70 if count == 3 else 85
            flags.append({
                "flag_type": "clearance_clustering",
                "severity": severity,
                "involved_medication_ids": involved_ids,
                "involved_medications": hepatic_meds,
                "description": f"Hepatic clearance clustering detected: {count} medications compete for a reduced hepatic "
                               f"clearance pathway in a patient with {patient.hepatic_function.value}. Reduced metabolic capacity "
                               f"combined with competitive CYP450 enzyme utilization increases the risk of drug accumulation and "
                               f"adverse toxicities.",
                "evidence": {
                    "impaired_organ": "liver",
                    "hepatic_function": patient.hepatic_function.value,
                    "competing_drugs": hepatic_meds
                }
            })
            
    return flags

def combine_and_score(all_flags: List[Dict[str, Any]]) -> int:
    """
    Risk scoring algorithm producing a single overall risk score (0-100) per patient.
    
    Weighting Logic (Compounding Risk model):
    - Takes the maximum severity among all flags as the baseline score.
    - Adds 15% of the severity value for each additional flag.
    - This model ensures that multiple moderate risk factors (e.g. cumulative burden flags)
      correctly compound into a major overall risk rating, representing the synergistic risk 
      of polypharmacy rather than just reporting the single highest flag.
    - Final score is capped at 100.
    """
    if not all_flags:
        return 0
        
    severities = [f["severity"] for f in all_flags]
    max_severity = max(severities)
    
    # Sum up 15% of all other severities
    other_severities = list(severities)
    other_severities.remove(max_severity)
    
    compounding_bonus = sum(sev * 0.15 for sev in other_severities)
    overall_score = min(100, round(max_severity + compounding_bonus))
    return overall_score
