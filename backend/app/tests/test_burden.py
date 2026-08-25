import unittest
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.models import Patient, Medication, InteractionFlag, Review, FlagType
from app.services.interaction_detectors.burden import (
    get_reference_map,
    calculate_anticholinergic_burden,
    calculate_sedative_load,
    detect_duplicate_therapy,
    detect_clearance_clustering,
    combine_and_score
)

class TestBurdenDetectors(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()
        
    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        
    def setUp(self):
        # We will track created flag IDs and review IDs for cleanup
        self.created_flag_ids = []
        self.created_review_ids = []
        
    def tearDown(self):
        # Clean up any flags or reviews written during the tests
        if self.created_flag_ids:
            self.db.query(InteractionFlag).filter(InteractionFlag.id.in_(self.created_flag_ids)).delete()
        if self.created_review_ids:
            self.db.query(Review).filter(Review.id.in_(self.created_review_ids)).delete()
        self.db.commit()

    def test_patient_1_simple_burden(self):
        """
        Verify Patient 1 (Eleanor R. - Simple case) triggers no burden flags and low score.
        """
        p1 = self.db.query(Patient).filter(Patient.name.like("%Eleanor R.%")).first()
        self.assertIsNotNone(p1, "Patient Eleanor R. must exist in the database")
        
        ref_map = get_reference_map(p1.medications, self.db)
        
        ach_flag = calculate_anticholinergic_burden(p1.medications, ref_map)
        sed_flag = calculate_sedative_load(p1.medications, p1, ref_map)
        dup_flags = detect_duplicate_therapy(p1.medications, ref_map)
        clear_flags = detect_clearance_clustering(p1.medications, p1, ref_map)
        
        self.assertIsNone(ach_flag)
        self.assertIsNone(sed_flag)
        self.assertEqual(len(dup_flags), 0)
        self.assertEqual(len(clear_flags), 0)
        
        # Combined score check
        score = combine_and_score([])
        self.assertEqual(score, 0)

    def test_patient_3_complex_burden_and_scoring(self):
        """
        Verify Patient 3 (Margaret K. - Complex case) triggers anticholinergic burden,
        sedative load, and clearance clustering flags, and a high compounding risk score (>= 90).
        """
        p3 = self.db.query(Patient).filter(Patient.name.like("%Margaret K.%")).first()
        self.assertIsNotNone(p3, "Patient Margaret K. must exist in the database")
        
        ref_map = get_reference_map(p3.medications, self.db)
        
        # 1. Anticholinergic burden check (Amitriptyline: 3, Diphenhydramine: 3 -> Total: 6)
        ach_flag = calculate_anticholinergic_burden(p3.medications, ref_map)
        self.assertIsNotNone(ach_flag)
        self.assertEqual(ach_flag["flag_type"], "anticholinergic_burden")
        self.assertEqual(ach_flag["severity"], 95)  # score >= 5 -> severity 95
        any_ami = any("Amitriptyline" in d for d in ach_flag["involved_medications"])
        any_dph = any("Diphenhydramine" in d for d in ach_flag["involved_medications"])
        self.assertTrue(any_ami)
        self.assertTrue(any_dph)
        self.assertEqual(ach_flag["evidence"]["total_score"], 6)

        # 2. Sedative load check (Amitriptyline, Diphenhydramine, Lorazepam, Gabapentin -> Total: 4 CNS depressants)
        sed_flag = calculate_sedative_load(p3.medications, p3, ref_map)
        self.assertIsNotNone(sed_flag)
        self.assertEqual(sed_flag["flag_type"], "sedative_load")
        # Base: 85 (for 4+) + Age factor: 15 (age 82 >= 80) + Renal factor: 5 (mild impairment) -> 105, capped at 100
        self.assertEqual(sed_flag["severity"], 100)
        self.assertEqual(sed_flag["evidence"]["sedative_drugs_count"], 4)

        # 3. Clearance clustering check (Lorazepam, Gabapentin, Furosemide -> 3 renally cleared drugs in mild impairment)
        clear_flags = detect_clearance_clustering(p3.medications, p3, ref_map)
        self.assertEqual(len(clear_flags), 1)
        self.assertEqual(clear_flags[0]["flag_type"], "clearance_clustering")
        self.assertEqual(clear_flags[0]["severity"], 70)  # 3 drugs -> 70
        self.assertEqual(clear_flags[0]["evidence"]["impaired_organ"], "kidney")

        # 4. Duplicate therapy check (should be empty for Margaret K.)
        dup_flags = detect_duplicate_therapy(p3.medications, ref_map)
        self.assertEqual(len(dup_flags), 0)

        # 5. Combined risk scoring check (compounding logic: max_severity + sum(other_severities * 0.15))
        # max_severity = 100 (sedative_load)
        # other_severities = [95 (anticholinergic), 70 (clearance)]
        # compounding = 100 + (95 * 0.15) + (70 * 0.15) = 100 + 14.25 + 10.5 = 124.75 -> capped at 100
        all_flags = [ach_flag, sed_flag] + clear_flags
        score = combine_and_score(all_flags)
        self.assertEqual(score, 100)

    def test_duplicate_therapy_Thomas_M(self):
        """
        Verify Patient 4 (Thomas M. - Duplicate therapy edge case) triggers duplicate therapy flag.
        """
        p4 = self.db.query(Patient).filter(Patient.name.like("%Thomas M.%")).first()
        self.assertIsNotNone(p4)
        
        ref_map = get_reference_map(p4.medications, self.db)
        dup_flags = detect_duplicate_therapy(p4.medications, ref_map)
        
        self.assertEqual(len(dup_flags), 1)
        self.assertEqual(dup_flags[0]["flag_type"], "duplicate_therapy")
        self.assertEqual(dup_flags[0]["severity"], 90)
        self.assertEqual(dup_flags[0]["evidence"]["drug_class"], "ACE Inhibitor")

if __name__ == "__main__":
    unittest.main()
