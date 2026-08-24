import sys
import os

# Add backend root to sys.path so we can import app modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import SessionLocal
from app.models.models import DrugReference

def seed_drug_reference() -> None:
    """
    Seeds the drug_references database table with a curated set of 48 common medications,
    specifying their anticholinergic cognitive burden (ACB) score, sedative potential,
    and primary clearance organ pathways.
    
    Anticholinergic Cognitive Burden (ACB) Scale citations:
    - Campbell, N., Boustani, M., et al. (2013). The cognitive impact of anticholinergics.
    - Boustani, M., Campbell, N., et al. (2008). Impact of anticholinergics on the aging brain.
    """
    print("Seeding curated drug reference dataset...")
    db = SessionLocal()
    
    try:
        # We will use upsert style: check if exists, otherwise create.
        # This prevents breaking foreign keys from existing seeded patients.
        curated_drugs = [
            # ACE Inhibitors
            {"rxnorm_cui": "29046", "generic_name": "Lisinopril", "drug_class": "ACE Inhibitor", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": False},
            {"rxnorm_cui": "3827", "generic_name": "Enalapril", "drug_class": "ACE Inhibitor", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": False},
            # Angiotensin Receptor Blockers
            {"rxnorm_cui": "52175", "generic_name": "Losartan", "drug_class": "Angiotensin II Receptor Antagonist (ARB)", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Antihypertensives / Calcium Channel Blockers
            {"rxnorm_cui": "17767", "generic_name": "Amlodipine", "drug_class": "Calcium Channel Blocker", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Beta Blockers
            {"rxnorm_cui": "6918", "generic_name": "Metoprolol", "drug_class": "Beta Blocker", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            {"rxnorm_cui": "20352", "generic_name": "Carvedilol", "drug_class": "Beta Blocker", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Biguanide / Diabetes
            {"rxnorm_cui": "6809", "generic_name": "Metformin", "drug_class": "Biguanide", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": False},
            # Statins
            {"rxnorm_cui": "83367", "generic_name": "Atorvastatin", "drug_class": "HMG-CoA Reductase Inhibitor (Statin)", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            {"rxnorm_cui": "36567", "generic_name": "Simvastatin", "drug_class": "HMG-CoA Reductase Inhibitor (Statin)", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Diuretics
            {"rxnorm_cui": "4603", "generic_name": "Furosemide", "drug_class": "Loop Diuretic", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": False},
            {"rxnorm_cui": "9997", "generic_name": "Spironolactone", "drug_class": "Aldosterone Antagonist", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": True},
            # Vasodilator
            {"rxnorm_cui": "1305445", "generic_name": "Isosorbide Mononitrate", "drug_class": "Nitrate Vasodilator", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # PDE5 Inhibitor
            {"rxnorm_cui": "136411", "generic_name": "Sildenafil", "drug_class": "PDE5 Inhibitor", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Thyroid
            {"rxnorm_cui": "10582", "generic_name": "Levothyroxine", "drug_class": "Thyroid Hormone replacement", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": False},
            # Supplement
            {"rxnorm_cui": "1808", "generic_name": "Calcium Carbonate", "drug_class": "Mineral / Supplement", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": False},
            # Tricyclic Antidepressants (Strong Anticholinergic & Sedative)
            {"rxnorm_cui": "702", "generic_name": "Amitriptyline", "drug_class": "Tricyclic Antidepressant", "anticholinergic_score": 3, "is_sedative": True, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Antihistamines (Strong Anticholinergic & Sedative)
            {"rxnorm_cui": "3498", "generic_name": "Diphenhydramine", "drug_class": "H1 Antihistamine", "anticholinergic_score": 3, "is_sedative": True, "is_renally_cleared": False, "is_hepatically_cleared": True},
            {"rxnorm_cui": "5752", "generic_name": "Hydroxyzine", "drug_class": "H1 Antihistamine / Anxiolytic", "anticholinergic_score": 3, "is_sedative": True, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Urinary Antispasmodics (Strong Anticholinergic)
            {"rxnorm_cui": "7804", "generic_name": "Oxybutynin", "drug_class": "Urinary Antispasmodic", "anticholinergic_score": 3, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": True},
            # Classic Anticholinergic Agents
            {"rxnorm_cui": "1223", "generic_name": "Atropine", "drug_class": "Anticholinergic", "anticholinergic_score": 3, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": True},
            {"rxnorm_cui": "9524", "generic_name": "Scopolamine", "drug_class": "Anticholinergic / Antiemetic", "anticholinergic_score": 3, "is_sedative": True, "is_renally_cleared": True, "is_hepatically_cleared": True},
            # Benzodiazepines (CNS Depressants)
            {"rxnorm_cui": "6470", "generic_name": "Lorazepam", "drug_class": "Benzodiazepine", "anticholinergic_score": 0, "is_sedative": True, "is_renally_cleared": True, "is_hepatically_cleared": False},
            {"rxnorm_cui": "596", "generic_name": "Alprazolam", "drug_class": "Benzodiazepine", "anticholinergic_score": 0, "is_sedative": True, "is_renally_cleared": False, "is_hepatically_cleared": True},
            {"rxnorm_cui": "3322", "generic_name": "Diazepam", "drug_class": "Benzodiazepine", "anticholinergic_score": 0, "is_sedative": True, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Gabapentinoids (CNS Depressants / Renally cleared)
            {"rxnorm_cui": "25480", "generic_name": "Gabapentin", "drug_class": "Anticonvulsant / Gabapentinoid", "anticholinergic_score": 0, "is_sedative": True, "is_renally_cleared": True, "is_hepatically_cleared": False},
            # Opioid Analgesics (CNS Depressants)
            {"rxnorm_cui": "10689", "generic_name": "Tramadol", "drug_class": "Opioid Analgesic", "anticholinergic_score": 0, "is_sedative": True, "is_renally_cleared": True, "is_hepatically_cleared": True},
            {"rxnorm_cui": "7806", "generic_name": "Oxycodone", "drug_class": "Opioid Analgesic", "anticholinergic_score": 0, "is_sedative": True, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Antidementia
            {"rxnorm_cui": "135447", "generic_name": "Donepezil", "drug_class": "Acetylcholinesterase Inhibitor", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            {"rxnorm_cui": "67108", "generic_name": "Memantine", "drug_class": "NMDA Receptor Antagonist", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": False},
            # SSRI Antidepressants (Mild Anticholinergic potential or none)
            {"rxnorm_cui": "2556", "generic_name": "Citalopram", "drug_class": "SSRI Antidepressant", "anticholinergic_score": 1, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            {"rxnorm_cui": "4493", "generic_name": "Fluoxetine", "drug_class": "SSRI Antidepressant", "anticholinergic_score": 1, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            {"rxnorm_cui": "36437", "generic_name": "Sertraline", "drug_class": "SSRI Antidepressant", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            {"rxnorm_cui": "32937", "generic_name": "Paroxetine", "drug_class": "SSRI Antidepressant", "anticholinergic_score": 3, "is_sedative": True, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Antipsychotics (Atypical / Typical)
            {"rxnorm_cui": "51272", "generic_name": "Quetiapine", "drug_class": "Atypical Antipsychotic", "anticholinergic_score": 1, "is_sedative": True, "is_renally_cleared": False, "is_hepatically_cleared": True},
            {"rxnorm_cui": "5147", "generic_name": "Haloperidol", "drug_class": "Typical Antipsychotic", "anticholinergic_score": 1, "is_sedative": True, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # H2 Blockers
            {"rxnorm_cui": "9143", "generic_name": "Ranitidine", "drug_class": "H2 Receptor Antagonist", "anticholinergic_score": 1, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": False},
            {"rxnorm_cui": "4278", "generic_name": "Famotidine", "drug_class": "H2 Receptor Antagonist", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": False},
            # PPI
            {"rxnorm_cui": "7646", "generic_name": "Omeprazole", "drug_class": "Proton Pump Inhibitor (PPI)", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Alpha Agonists / Blockers
            {"rxnorm_cui": "2599", "generic_name": "Clonidine", "drug_class": "Centrally Acting Alpha-2 Agonist", "anticholinergic_score": 1, "is_sedative": True, "is_renally_cleared": True, "is_hepatically_cleared": True},
            {"rxnorm_cui": "66225", "generic_name": "Tamsulosin", "drug_class": "Alpha-1a Adrenoceptor Antagonist", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # 5-Alpha Reductase
            {"rxnorm_cui": "4456", "generic_name": "Finasteride", "drug_class": "5-Alpha Reductase Inhibitor", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Cardiac Glycoside
            {"rxnorm_cui": "3407", "generic_name": "Digoxin", "drug_class": "Cardiac Glycoside", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": False},
            # NSAID
            {"rxnorm_cui": "5640", "generic_name": "Ibuprofen", "drug_class": "Non-steroidal Anti-inflammatory (NSAID)", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": True},
            # Anticoagulant
            {"rxnorm_cui": "11289", "generic_name": "Warfarin", "drug_class": "Vitamin K Antagonist Anticoagulant", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Bronchodilator / Beta-2 Agonist
            {"rxnorm_cui": "435", "generic_name": "Albuterol", "drug_class": "Beta-2 Adrenergic Bronchodilator", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": True, "is_hepatically_cleared": False},
            # Antidiarrheal
            {"rxnorm_cui": "6482", "generic_name": "Loperamide", "drug_class": "Antidiarrheal Agent", "anticholinergic_score": 1, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Leukotriene Antagonist
            {"rxnorm_cui": "79092", "generic_name": "Montelukast", "drug_class": "Leukotriene Receptor Antagonist", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True},
            # Corticosteroid
            {"rxnorm_cui": "8640", "generic_name": "Prednisone", "drug_class": "Systemic Corticosteroid", "anticholinergic_score": 0, "is_sedative": False, "is_renally_cleared": False, "is_hepatically_cleared": True}
        ]
        
        for drug_info in curated_drugs:
            existing = db.query(DrugReference).filter(DrugReference.rxnorm_cui == drug_info["rxnorm_cui"]).first()
            if existing:
                # Update attributes
                existing.generic_name = drug_info["generic_name"]
                existing.drug_class = drug_info["drug_class"]
                existing.anticholinergic_score = drug_info["anticholinergic_score"]
                existing.is_sedative = drug_info["is_sedative"]
                existing.is_renally_cleared = drug_info["is_renally_cleared"]
                existing.is_hepatically_cleared = drug_info["is_hepatically_cleared"]
            else:
                # Insert new
                new_drug = DrugReference(**drug_info)
                db.add(new_drug)
                
        db.commit()
        print(f"Curated reference dataset seeded successfully! (Total drugs: {len(curated_drugs)})")
    except Exception as e:
        db.rollback()
        print(f"Seeding failed: {e}")
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    seed_drug_reference()
