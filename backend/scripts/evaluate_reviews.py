import sys
import os

# Add backend root to sys.path so we can import app modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from dotenv import load_dotenv
load_dotenv()

import uuid
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.models import Patient, Medication, InteractionFlag, Review, FlagType, ImpairmentLevel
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

def evaluate_pipeline():
    """
    Runs the full clinical auditing pipeline (normalization -> interaction detection -> compounding score -> agent report)
    for all 4 seeded patient profiles to verify correctness and print summary logs.
    """
    print("\n" + "="*80)
    print("PHARMACOPOEIA CLINICAL AUDIT PIPELINE EVALUATION")
    print("="*80)

    db = SessionLocal()
    api_key = os.getenv("ANTHROPIC_API_KEY")
    live_agent_available = api_key and api_key != "your_anthropic_api_key_here"

    if not live_agent_available:
        print("[INFO] Live Anthropic Agent review generation will be skipped (API key placeholder active).")
    else:
        print("[INFO] Live Anthropic Agent review generation is active.")

    try:
        # Fetch patients
        patients = db.query(Patient).all()
        if not patients:
            print("[ERROR] No patients found in database. Run the database seed script first.")
            return

        for p in patients:
            name_clean = p.name.replace("Demo Patient — ", "")
            print(f"\nEvaluating Patient: {name_clean} (Age: {p.age}, Sex: {p.sex})")
            print("-" * 50)

            # Get medications
            meds = db.query(Medication).filter(Medication.patient_id == p.id).all()
            print(f"Medication Profile: {', '.join([m.drug_name_raw for m in meds])}")

            # Run Phase 4 Pairwise Interactions
            pairwise_flags = check_pairwise_interactions(meds, db=None)

            # Run Phase 5 Cumulative Burdens
            ref_map = get_reference_map(meds, db)
            burden_flags = []
            
            ach_flag = calculate_anticholinergic_burden(meds, ref_map)
            if ach_flag:
                burden_flags.append(ach_flag)
                
            sed_flag = calculate_sedative_load(meds, p, ref_map)
            if sed_flag:
                burden_flags.append(sed_flag)
                
            dup_flags = detect_duplicate_therapy(meds, ref_map)
            burden_flags.extend(dup_flags)
            
            clear_flags = detect_clearance_clustering(meds, p, ref_map)
            burden_flags.extend(clear_flags)

            all_flags = pairwise_flags + burden_flags
            overall_score = combine_and_score(all_flags)

            # Print audit result
            print(f"Overall Risk Score: {overall_score}/100")
            print(f"Total Flags Raised: {len(all_flags)}")
            for idx, flag in enumerate(all_flags, 1):
                involved = [m.drug_name_raw for m in meds if m.id in flag["involved_medication_ids"]]
                print(f"  [{idx}] Type: {flag['flag_type']} (Severity: {flag['severity']})")
                print(f"      Involved: {', '.join(involved)}")
                print(f"      Description: {flag['description']}")

            # Spot-check against Clinical Expectation
            print("Clinical Expectation Spot-Check:")
            if "Eleanor R." in name_clean:
                if overall_score == 0 and len(all_flags) == 0:
                    print("  [PASS] Low-risk baseline matches clinical profile (0 flags).")
                else:
                    print("  [FAIL] Eleanor R. expected 0 flags and score 0.")

            elif "Arthur P." in name_clean:
                has_pairwise = any(f["flag_type"] == "pairwise_interaction" for f in all_flags)
                if has_pairwise and overall_score >= 70:
                    print("  [PASS] Severe contraindicated Sildenafil + Isosorbide pairwise flag raised successfully.")
                else:
                    print("  [FAIL] Arthur P. expected severe pairwise interaction flag.")

            elif "Margaret K." in name_clean:
                has_ach = any(f["flag_type"] == "anticholinergic_burden" for f in all_flags)
                has_sed = any(f["flag_type"] == "sedative_load" for f in all_flags)
                has_clear = any(f["flag_type"] == "clearance_clustering" for f in all_flags)
                if has_ach and has_sed and has_clear and overall_score >= 90:
                    print("  [PASS] Cumulative anticholinergic load, sedative load, and clearance pathways clustered correctly.")
                else:
                    print(f"  [FAIL] Margaret K. expected cumulative burden flags. Raised: {len(all_flags)}")

            elif "Thomas M." in name_clean:
                has_dup = any(f["flag_type"] == "duplicate_therapy" for f in all_flags)
                if has_dup and overall_score >= 80:
                    print("  [PASS] Therapeutic duplication of ACE inhibitors (Lisinopril + Enalapril) flagged correctly.")
                else:
                    print("  [FAIL] Thomas M. expected therapeutic class duplication flag.")

            # Live Agent consultation trigger
            if live_agent_available:
                try:
                    print("Running Clinical Pharmacist Consultation Agent review...")
                    # Persist the review and flags first so tools can read them
                    db.query(InteractionFlag).filter(InteractionFlag.patient_id == p.id).delete()
                    db.commit()
                    
                    for f in all_flags:
                        flag_model = InteractionFlag(
                            patient_id=p.id,
                            flag_type=FlagType(f["flag_type"]),
                            severity=f["severity"],
                            involved_medication_ids=f["involved_medication_ids"],
                            description=f["description"],
                            evidence=f["evidence"]
                        )
                        db.add(flag_model)
                        
                    # Save review
                    review = Review(
                        patient_id=p.id,
                        overall_risk_score=overall_score,
                        report_json={"patient": {"id": str(p.id)}}
                    )
                    db.add(review)
                    db.commit()

                    report = run_review_agent(p.id, db)
                    print(f"  [SUCCESS] Consultation report generated (Confidence: {report['confidence_level']})")
                    print(f"  Summary: {report['executive_summary'][:150]}...")
                except Exception as ex:
                    print(f"  [WARNING] Live Agent review run failed: {ex}")

        print("\n" + "="*80)
        print("PHARMACOPOEIA CLINICAL AUDIT PIPELINE EVALUATION COMPLETE")
        print("="*80 + "\n")

    except Exception as e:
        print(f"[FATAL ERROR] Pipeline evaluation aborted: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    evaluate_pipeline()
