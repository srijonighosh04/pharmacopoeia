import itertools
from typing import Any, Dict, List
from sqlalchemy.orm import Session
from app.models.models import Medication, InteractionFlag, FlagType

# Curated lookup database for pairwise drug-drug interactions.
# Keys are sorted tuples of RxNorm CUIs (string formats) to ensure order-independent lookups.
# All details are written in professional clinical language.
CURATED_INTERACTIONS: Dict[tuple, Dict[str, Any]] = {
    # 1. Sildenafil & Isosorbide Mononitrate (Contraindicated, Major)
    ("1305445", "136411"): {
        "severity": 95,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Sildenafil (PDE5 inhibitor) and Isosorbide Mononitrate (nitrate vasodilator) increases the risk of severe, life-threatening hypotension via synergistic nitric oxide-mediated vasodilation; monitor blood pressure and ensure co-administration is avoided.",
        "source": "FDA Prescribing Information - Contraindications"
    },
    # 2. Lisinopril & Spironolactone (Moderate/Major Hyperkalemia)
    ("29046", "9997"): {
        "severity": 70,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Lisinopril (ACE inhibitor) and Spironolactone (potassium-sparing aldosterone antagonist) increases the risk of severe hyperkalemia via additive potassium-sparing effects in the distal renal tubules; monitor serum potassium levels and renal function closely.",
        "source": "FDA Drug Interaction Guidelines"
    },
    # 3. Lisinopril & Enalapril (Therapeutic Duplication, Major)
    ("3827", "29046"): {
        "severity": 90,
        "mechanism_type": "pharmacodynamic",
        "description": "Therapeutic duplication of ACE inhibitors (Lisinopril and Enalapril) increases the risk of acute kidney injury, severe hyperkalemia, and profound hypotension without offering additional clinical therapeutic benefits.",
        "source": "ACC/AHA Hypertension Treatment Guidelines"
    },
    # 4. Benzodiazepines & Opioids (Major CNS Depression)
    # Lorazepam & Tramadol
    ("6470", "10689"): {
        "severity": 95,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Lorazepam (benzodiazepine) and Tramadol (opioid analgesic) increases the risk of profound sedation, respiratory depression, coma, and death via additive central nervous system depressant effects.",
        "source": "FDA Boxed Warning - Benzodiazepine & Opioid Co-prescribing"
    },
    # Lorazepam & Oxycodone
    ("6470", "7806"): {
        "severity": 95,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Lorazepam (benzodiazepine) and Oxycodone (opioid analgesic) increases the risk of profound sedation, respiratory depression, coma, and death via additive central nervous system depressant effects.",
        "source": "FDA Boxed Warning - Benzodiazepine & Opioid Co-prescribing"
    },
    # Alprazolam & Tramadol
    ("596", "10689"): {
        "severity": 95,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Alprazolam (benzodiazepine) and Tramadol (opioid analgesic) increases the risk of profound sedation, respiratory depression, coma, and death via additive central nervous system depressant effects.",
        "source": "FDA Boxed Warning - Benzodiazepine & Opioid Co-prescribing"
    },
    # Alprazolam & Oxycodone
    ("596", "7806"): {
        "severity": 95,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Alprazolam (benzodiazepine) and Oxycodone (opioid analgesic) increases the risk of profound sedation, respiratory depression, coma, and death via additive central nervous system depressant effects.",
        "source": "FDA Boxed Warning - Benzodiazepine & Opioid Co-prescribing"
    },
    # Diazepam & Tramadol
    ("3322", "10689"): {
        "severity": 95,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Diazepam (benzodiazepine) and Tramadol (opioid analgesic) increases the risk of profound sedation, respiratory depression, coma, and death via additive central nervous system depressant effects.",
        "source": "FDA Boxed Warning - Benzodiazepine & Opioid Co-prescribing"
    },
    # Diazepam & Oxycodone
    ("3322", "7806"): {
        "severity": 95,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Diazepam (benzodiazepine) and Oxycodone (opioid analgesic) increases the risk of profound sedation, respiratory depression, coma, and death via additive central nervous system depressant effects.",
        "source": "FDA Boxed Warning - Benzodiazepine & Opioid Co-prescribing"
    },
    # 5. Warfarin & NSAIDs (Major Bleeding)
    ("5640", "11289"): {
        "severity": 85,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Warfarin (vitamin K antagonist) and Ibuprofen (NSAID) significantly increases the risk of severe gastrointestinal bleeding and systemic hemorrhage due to additive antiplatelet effects combined with NSAID-induced gastric mucosal irritation.",
        "source": "CHEST Antithrombotic Guidelines"
    },
    # 6. Simvastatin & Amlodipine (Moderate Myopathy Risk)
    ("17767", "36567"): {
        "severity": 55,
        "mechanism_type": "pharmacokinetic",
        "description": "Concurrent use of Simvastatin and Amlodipine increases Simvastatin systemic exposure and elevates the risk of myopathy and rhabdomyolysis via CYP3A4 pathway competition; limit Simvastatin dose to a maximum of 20mg daily.",
        "source": "FDA Simvastatin Safety Communication"
    },
    # 7. Metformin & Furosemide (Minor Excretion Interaction)
    ("4603", "6809"): {
        "severity": 30,
        "mechanism_type": "pharmacokinetic",
        "description": "Concurrent use of Metformin and Furosemide may increase metformin blood concentration and elevate risk of lactic acidosis through renal tubular excretion pathway competition; monitor blood glucose levels and renal clearance parameters.",
        "source": "FDA Prescribing Information"
    },
    # 8. Metoprolol & Clonidine (Moderate Rebound Hypertension & Bradycardia)
    ("2599", "6918"): {
        "severity": 60,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Metoprolol and Clonidine increases the risk of additive bradycardia and AV block. If Clonidine is discontinued abruptly during concurrent therapy, there is an increased risk of severe, life-threatening rebound hypertension due to unopposed alpha-adrenergic stimulation; beta-blockers should be tapered off first.",
        "source": "FDA Drug Interaction Guidelines"
    },
    # 9. Digoxin & Furosemide (Moderate Arrhythmia Risk)
    ("3407", "4603"): {
        "severity": 65,
        "mechanism_type": "pharmacodynamic",
        "description": "Furosemide-induced hypokalemia and hypomagnesemia sensitize the myocardium to Digoxin, significantly increasing the risk of digoxin toxicity, cardiac arrhythmias, and heart block. Monitor serum electrolytes and digoxin levels.",
        "source": "FDA Prescribing Information"
    },
    # 10. TCAs & Antihistamines (Moderate Anticholinergic Toxicity)
    ("702", "3498"): {
        "severity": 65,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Amitriptyline (tricyclic antidepressant) and Diphenhydramine (first-generation antihistamine) increases the risk of cumulative anticholinergic toxicity, manifesting as severe dry mouth, blurred vision, urinary retention, constipation, cognitive impairment, or delirium. Avoid combination, especially in elderly.",
        "source": "AGS Beers Criteria"
    },
    # 11. TCAs & Urinary Antispasmodics
    ("702", "7804"): {
        "severity": 65,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Amitriptyline (tricyclic antidepressant) and Oxybutynin (urinary antispasmodic) increases the risk of cumulative anticholinergic toxicity (cognitive impairment, urinary retention, dry mouth, constipation, delirium). Avoid concurrent use in geriatric populations.",
        "source": "AGS Beers Criteria"
    },
    # 12. Antihistamines & Urinary Antispasmodics
    ("3498", "7804"): {
        "severity": 65,
        "mechanism_type": "pharmacodynamic",
        "description": "Concurrent use of Diphenhydramine (first-generation antihistamine) and Oxybutynin (urinary antispasmodic) increases the risk of additive anticholinergic side effects (delirium, blurred vision, dry mouth, urinary retention). Avoid combination in geriatrics.",
        "source": "AGS Beers Criteria"
    },
    # 13. Donepezil & Anticholinergics (Antagonism)
    # Donepezil & Amitriptyline
    ("702", "135447"): {
        "severity": 75,
        "mechanism_type": "pharmacodynamic",
        "description": "Pharmacodynamic antagonism occurs when Donepezil (cholinesterase inhibitor) is co-administered with anticholinergic drugs (Amitriptyline). Anticholinergics diminish the therapeutic efficacy of Donepezil in cognitive impairment, and Donepezil can worsen anticholinergic side effects.",
        "source": "Clinical Pharmacology & Geriatric Prescribing Consensus Guidelines"
    },
    # Donepezil & Diphenhydramine
    ("3498", "135447"): {
        "severity": 75,
        "mechanism_type": "pharmacodynamic",
        "description": "Pharmacodynamic antagonism occurs when Donepezil (cholinesterase inhibitor) is co-administered with anticholinergic drugs (Diphenhydramine). Anticholinergics diminish the therapeutic efficacy of Donepezil in cognitive impairment, and Donepezil can worsen anticholinergic side effects.",
        "source": "Clinical Pharmacology & Geriatric Prescribing Consensus Guidelines"
    },
    # Donepezil & Oxybutynin
    ("7804", "135447"): {
        "severity": 75,
        "mechanism_type": "pharmacodynamic",
        "description": "Pharmacodynamic antagonism occurs when Donepezil (cholinesterase inhibitor) is co-administered with anticholinergic drugs (Oxybutynin). Anticholinergics diminish the therapeutic efficacy of Donepezil in cognitive impairment, and Donepezil can worsen anticholinergic side effects.",
        "source": "Clinical Pharmacology & Geriatric Prescribing Consensus Guidelines"
    }
}

def check_pairwise_interactions(medications: List[Medication], db: Session = None) -> List[Dict[str, Any]]:
    """
    Checks all unique pairs from a patient's medication list for clinically significant
    interactions against our curated clinical rules engine.
    
    If db is provided, saves these flags directly to the interaction_flags database table.
    """
    flags = []
    
    # Generate all unique pairs of medications
    for med1, med2 in itertools.combinations(medications, 2):
        cui1 = med1.rxnorm_cui
        cui2 = med2.rxnorm_cui
        
        if not cui1 or not cui2:
            continue
            
        # Standardize order for lookup
        key = tuple(sorted([cui1, cui2]))
        
        if key in CURATED_INTERACTIONS:
            rule = CURATED_INTERACTIONS[key]
            
            # Format flag details
            flag_info = {
                "flag_type": "pairwise_interaction",
                "involved_medication_ids": [str(med1.id), str(med2.id)],
                "involved_medications": [med1.drug_name_raw, med2.drug_name_raw],
                "severity": rule["severity"],
                "mechanism_type": rule["mechanism_type"],
                "description": rule["description"],
                "evidence": {"source": rule["source"]}
            }
            flags.append(flag_info)
            
            # If db is provided, persist it in the database
            if db:
                flag_model = InteractionFlag(
                    patient_id=med1.patient_id,  # Shared patient
                    flag_type=FlagType.pairwise_interaction,
                    severity=rule["severity"],
                    involved_medication_ids=[str(med1.id), str(med2.id)],
                    description=rule["description"],
                    evidence={"source": rule["source"]}
                )
                db.add(flag_model)
                
    if db and flags:
        db.commit()
        
    return flags
