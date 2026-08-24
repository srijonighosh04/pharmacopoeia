import sys
import os
import uuid
from datetime import datetime

# Add project root to sys.path so we can import app modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from app.core.database import SessionLocal, engine
from app.models.models import Patient, Medication, DrugReference, InteractionFlag, Review, ImpairmentLevel, FlagType

def seed_db() -> None:
    print("Seeding database...")
    db = SessionLocal()
    
    try:
        # 1. Clear existing data in reverse order of foreign keys
        print("Clearing existing data...")
        db.query(Review).delete()
        db.query(InteractionFlag).delete()
        db.query(Medication).delete()
        db.query(Patient).delete()
        db.query(DrugReference).delete()
        db.commit()

        # 2. Curate Reference Drugs
        print("Seeding drug references...")
        drugs = [
            # ACE Inhibitors
            DrugReference(
                rxnorm_cui="29046", 
                generic_name="Lisinopril", 
                drug_class="ACE Inhibitor", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=True, 
                is_hepatically_cleared=False
            ),
            # Duplicate ACE Inhibitor
            DrugReference(
                rxnorm_cui="3827", 
                generic_name="Enalapril", 
                drug_class="ACE Inhibitor", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=True, 
                is_hepatically_cleared=False
            ),
            # Biguanides
            DrugReference(
                rxnorm_cui="6809", 
                generic_name="Metformin", 
                drug_class="Biguanide", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=True, 
                is_hepatically_cleared=False
            ),
            # Statins
            DrugReference(
                rxnorm_cui="83367", 
                generic_name="Atorvastatin", 
                drug_class="HMG-CoA Reductase Inhibitor (Statin)", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=False, 
                is_hepatically_cleared=True
            ),
            # Calcium Channel Blockers
            DrugReference(
                rxnorm_cui="17767", 
                generic_name="Amlodipine", 
                drug_class="Calcium Channel Blocker", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=False, 
                is_hepatically_cleared=True
            ),
            # PDE5 Inhibitor
            DrugReference(
                rxnorm_cui="136411", 
                generic_name="Sildenafil", 
                drug_class="Phosphodiesterase Type 5 (PDE5) Inhibitor", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=False, 
                is_hepatically_cleared=True
            ),
            # Nitrate Vasodilator
            DrugReference(
                rxnorm_cui="1305445", 
                generic_name="Isosorbide Mononitrate", 
                drug_class="Nitrate Vasodilator", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=False, 
                is_hepatically_cleared=True
            ),
            # Tricyclic Antidepressant (Strong anticholinergic and sedative)
            DrugReference(
                rxnorm_cui="702", 
                generic_name="Amitriptyline", 
                drug_class="Tricyclic Antidepressant", 
                anticholinergic_score=3, 
                is_sedative=True, 
                is_renally_cleared=False, 
                is_hepatically_cleared=True
            ),
            # First-generation Antihistamine (Strong anticholinergic and sedative)
            DrugReference(
                rxnorm_cui="3498", 
                generic_name="Diphenhydramine", 
                drug_class="H1 Antihistamine", 
                anticholinergic_score=3, 
                is_sedative=True, 
                is_renally_cleared=False, 
                is_hepatically_cleared=True
            ),
            # Benzodiazepine (Sedative)
            DrugReference(
                rxnorm_cui="6470", 
                generic_name="Lorazepam", 
                drug_class="Benzodiazepine", 
                anticholinergic_score=0, 
                is_sedative=True, 
                is_renally_cleared=True, 
                is_hepatically_cleared=False
            ),
            # Gabapentinoids (Sedative)
            DrugReference(
                rxnorm_cui="25480", 
                generic_name="Gabapentin", 
                drug_class="Anticonvulsant / Gabapentinoid", 
                anticholinergic_score=0, 
                is_sedative=True, 
                is_renally_cleared=True, 
                is_hepatically_cleared=False
            ),
            # Loop Diuretic
            DrugReference(
                rxnorm_cui="4603", 
                generic_name="Furosemide", 
                drug_class="Loop Diuretic", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=True, 
                is_hepatically_cleared=False
            ),
            # Proton Pump Inhibitor
            DrugReference(
                rxnorm_cui="7646", 
                generic_name="Omeprazole", 
                drug_class="Proton Pump Inhibitor", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=False, 
                is_hepatically_cleared=True
            ),
            # Beta Blocker
            DrugReference(
                rxnorm_cui="6918", 
                generic_name="Metoprolol", 
                drug_class="Beta Blocker", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=False, 
                is_hepatically_cleared=True
            ),
            # Thyroid Hormone
            DrugReference(
                rxnorm_cui="10582", 
                generic_name="Levothyroxine", 
                drug_class="Thyroid Hormone replacement", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=False, 
                is_hepatically_cleared=False
            ),
            # Calcium Supplement
            DrugReference(
                rxnorm_cui="1808", 
                generic_name="Calcium Carbonate", 
                drug_class="Mineral / Calcium Supplement", 
                anticholinergic_score=0, 
                is_sedative=False, 
                is_renally_cleared=False, 
                is_hepatically_cleared=False
            )
        ]
        db.add_all(drugs)
        db.commit()

        # 3. Create Case 1: Simple Case (Eleanor R.)
        print("Seeding Case 1: Simple case...")
        p1 = Patient(
            name="Demo Patient — Eleanor R.",
            age=62,
            sex="Female",
            renal_function=ImpairmentLevel.normal,
            hepatic_function=ImpairmentLevel.normal
        )
        db.add(p1)
        db.flush()  # Populates p1.id

        m1_1 = Medication(patient_id=p1.id, drug_name_raw="Metformin 500mg", rxnorm_cui="6809", dose="500mg", frequency="Twice daily")
        m1_2 = Medication(patient_id=p1.id, drug_name_raw="Atorvastatin 20mg", rxnorm_cui="83367", dose="20mg", frequency="Once daily at night")
        db.add_all([m1_1, m1_2])
        db.flush()

        # Simple review
        rev1 = Review(patient_id=p1.id, overall_risk_score=10, report_json={
            "summary": "Low risk medication list.",
            "anticholinergic_load": 0,
            "sedative_load": 0,
            "flagged_issues": 0
        })
        db.add(rev1)

        # 4. Create Case 2: Moderate Case (Arthur P.)
        print("Seeding Case 2: Moderate case...")
        p2 = Patient(
            name="Demo Patient — Arthur P.",
            age=68,
            sex="Male",
            renal_function=ImpairmentLevel.normal,
            hepatic_function=ImpairmentLevel.normal
        )
        db.add(p2)
        db.flush()

        m2_1 = Medication(patient_id=p2.id, drug_name_raw="Sildenafil 50mg", rxnorm_cui="136411", dose="50mg", frequency="As needed before intercourse")
        m2_2 = Medication(patient_id=p2.id, drug_name_raw="Isosorbide Mononitrate 30mg", rxnorm_cui="1305445", dose="30mg", frequency="Once daily in morning")
        m2_3 = Medication(patient_id=p2.id, drug_name_raw="Amlodipine 5mg", rxnorm_cui="17767", dose="5mg", frequency="Once daily")
        m2_4 = Medication(patient_id=p2.id, drug_name_raw="Lisinopril 10mg", rxnorm_cui="29046", dose="10mg", frequency="Once daily")
        db.add_all([m2_1, m2_2, m2_3, m2_4])
        db.flush()

        # Single clear pairwise interaction
        flag2 = InteractionFlag(
            patient_id=p2.id,
            flag_type=FlagType.pairwise_interaction,
            severity=95,
            involved_medication_ids=[str(m2_1.id), str(m2_2.id)],
            description="Co-administration of PDE5 inhibitors (Sildenafil) and nitrates (Isosorbide Mononitrate) can cause severe, life-threatening hypotension.",
            evidence={"interaction_severity": "Contraindicated", "mechanism": "Synergistic nitric oxide-mediated vasodilation"}
        )
        db.add(flag2)

        rev2 = Review(patient_id=p2.id, overall_risk_score=75, report_json={
            "summary": "Severe contraindicated interaction identified.",
            "flagged_issues": 1
        })
        db.add(rev2)

        # 5. Create Case 3: Complex Polypharmacy Case (Margaret K.)
        print("Seeding Case 3: Complex polypharmacy case...")
        p3 = Patient(
            name="Demo Patient — Margaret K.",
            age=82,
            sex="Female",
            renal_function=ImpairmentLevel.mild_impairment,
            hepatic_function=ImpairmentLevel.normal
        )
        db.add(p3)
        db.flush()

        m3_1 = Medication(patient_id=p3.id, drug_name_raw="Amitriptyline 25mg", rxnorm_cui="702", dose="25mg", frequency="Once daily at bedtime")
        m3_2 = Medication(patient_id=p3.id, drug_name_raw="Diphenhydramine 25mg", rxnorm_cui="3498", dose="25mg", frequency="Once daily as needed for sleep")
        m3_3 = Medication(patient_id=p3.id, drug_name_raw="Lorazepam 0.5mg", rxnorm_cui="6470", dose="0.5mg", frequency="Twice daily as needed for anxiety")
        m3_4 = Medication(patient_id=p3.id, drug_name_raw="Gabapentin 300mg", rxnorm_cui="25480", dose="300mg", frequency="Three times daily")
        m3_5 = Medication(patient_id=p3.id, drug_name_raw="Furosemide 40mg", rxnorm_cui="4603", dose="40mg", frequency="Once daily in morning")
        m3_6 = Medication(patient_id=p3.id, drug_name_raw="Omeprazole 20mg", rxnorm_cui="7646", dose="20mg", frequency="Once daily")
        m3_7 = Medication(patient_id=p3.id, drug_name_raw="Metoprolol 50mg", rxnorm_cui="6918", dose="50mg", frequency="Once daily")
        m3_8 = Medication(patient_id=p3.id, drug_name_raw="Levothyroxine 75mcg", rxnorm_cui="10582", dose="75mcg", frequency="Once daily")
        m3_9 = Medication(patient_id=p3.id, drug_name_raw="Calcium Carbonate 500mg", rxnorm_cui="1808", dose="500mg", frequency="Once daily")
        db.add_all([m3_1, m3_2, m3_3, m3_4, m3_5, m3_6, m3_7, m3_8, m3_9])
        db.flush()

        # Cumulative flags showing whole-list reasoning
        flag3_1 = InteractionFlag(
            patient_id=p3.id,
            flag_type=FlagType.anticholinergic_burden,
            severity=85,
            involved_medication_ids=[str(m3_1.id), str(m3_2.id)],
            description="High cumulative anticholinergic burden (Score: 6) in an elderly patient. Can lead to cognitive decline, dry mouth, urinary retention, and increased fall risk.",
            evidence={"anticholinergic_score": 6, "threshold": 3, " Beers_criteria": True}
        )
        flag3_2 = InteractionFlag(
            patient_id=p3.id,
            flag_type=FlagType.sedative_load,
            severity=80,
            involved_medication_ids=[str(m3_1.id), str(m3_2.id), str(m3_3.id), str(m3_4.id)],
            description="High cumulative sedative load. Concurrent use of multiple central nervous system depressants significantly increases the risk of falls, fractures, and severe somnolence in elderly individuals.",
            evidence={"sedative_drugs_count": 4}
        )
        flag3_3 = InteractionFlag(
            patient_id=p3.id,
            flag_type=FlagType.clearance_clustering,
            severity=50,
            involved_medication_ids=[str(m3_3.id), str(m3_4.id), str(m3_5.id)],
            description="Multiple renally-cleared medications in a patient with mild renal impairment. Risk of drug accumulation and toxicity; renal function should be closely monitored.",
            evidence={"renal_function": "mild_impairment"}
        )
        db.add_all([flag3_1, flag3_2, flag3_3])

        rev3 = Review(patient_id=p3.id, overall_risk_score=90, report_json={
            "summary": "Severe polypharmacy risk. High cumulative sedative and anticholinergic load. Fall precautions recommended.",
            "flagged_issues": 3
        })
        db.add(rev3)

        # 6. Create Case 4: Duplicate Therapy Edge Case (Thomas M.)
        print("Seeding Case 4: Duplicate therapy edge case...")
        p4 = Patient(
            name="Demo Patient — Thomas M.",
            age=70,
            sex="Male",
            renal_function=ImpairmentLevel.normal,
            hepatic_function=ImpairmentLevel.normal
        )
        db.add(p4)
        db.flush()

        m4_1 = Medication(patient_id=p4.id, drug_name_raw="Lisinopril 20mg", rxnorm_cui="29046", dose="20mg", frequency="Once daily")
        m4_2 = Medication(patient_id=p4.id, drug_name_raw="Enalapril 10mg", rxnorm_cui="3827", dose="10mg", frequency="Once daily")
        m4_3 = Medication(patient_id=p4.id, drug_name_raw="Atorvastatin 40mg", rxnorm_cui="83367", dose="40mg", frequency="Once daily")
        db.add_all([m4_1, m4_2, m4_3])
        db.flush()

        # Duplicate Therapy Flag
        flag4 = InteractionFlag(
            patient_id=p4.id,
            flag_type=FlagType.duplicate_therapy,
            severity=90,
            involved_medication_ids=[str(m4_1.id), str(m4_2.id)],
            description="Therapeutic duplication: Patient is taking two ACE Inhibitors (Lisinopril and Enalapril) concurrently. This increases the risk of severe hyperkalemia, hypotension, and renal impairment without therapeutic benefit.",
            evidence={"drug_class": "ACE Inhibitor"}
        )
        db.add(flag4)

        rev4 = Review(patient_id=p4.id, overall_risk_score=80, report_json={
            "summary": "Duplicate therapy flagged. Discontinuing one of the ACE inhibitors is recommended.",
            "flagged_issues": 1
        })
        db.add(rev4)

        db.commit()
        print("Database seeded successfully with reference drugs and 4 patient cases!")

    except Exception as e:
        db.rollback()
        print(f"Error during seeding: {e}")
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    seed_db()
