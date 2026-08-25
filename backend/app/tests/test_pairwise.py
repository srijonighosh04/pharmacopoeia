import unittest
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.models import Patient, Medication, InteractionFlag, FlagType
from app.services.interaction_detectors.pairwise import check_pairwise_interactions

class TestPairwiseDetector(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()
        
    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        
    def setUp(self):
        # We will track created flag IDs for cleanup
        self.created_flag_ids = []
        
    def tearDown(self):
        # Clean up any flags created during the tests
        if self.created_flag_ids:
            self.db.query(InteractionFlag).filter(InteractionFlag.id.in_(self.created_flag_ids)).delete()
            self.db.commit()

    def test_patient_1_simple_case_no_interactions(self):
        """
        Verify that Patient 1 (Eleanor R. - Simple case) has 0 pairwise interactions.
        """
        # Retrieve Patient 1
        p1 = self.db.query(Patient).filter(Patient.name.like("%Eleanor R.%")).first()
        self.assertIsNotNone(p1, "Patient 1 (Eleanor R.) should be seeded in the database")
        
        # Run detection (no db session passed, logic test only)
        flags = check_pairwise_interactions(p1.medications)
        self.assertEqual(len(flags), 0, "Eleanor R. should have 0 pairwise interaction flags")

    def test_patient_2_moderate_case_has_interaction(self):
        """
        Verify that Patient 2 (Arthur P. - Moderate case) produces exactly the 
        expected Sildenafil + Isosorbide Mononitrate interaction flag.
        """
        # Retrieve Patient 2
        p2 = self.db.query(Patient).filter(Patient.name.like("%Arthur P.%")).first()
        self.assertIsNotNone(p2, "Patient 2 (Arthur P.) should be seeded in the database")
        
        # Run detection
        flags = check_pairwise_interactions(p2.medications)
        self.assertEqual(len(flags), 1, "Arthur P. should produce exactly 1 pairwise interaction flag")
        
        flag = flags[0]
        self.assertEqual(flag["flag_type"], "pairwise_interaction")
        self.assertEqual(flag["severity"], 95)
        self.assertEqual(flag["mechanism_type"], "pharmacodynamic")
        self.assertIn("Sildenafil", flag["description"])
        self.assertIn("Isosorbide Mononitrate", flag["description"])
        self.assertEqual(flag["evidence"]["source"], "FDA Prescribing Information - Contraindications")

    def test_pairwise_database_persistence(self):
        """
        Verify that passing the db session successfully saves the flagged
        interactions to the database.
        """
        # Retrieve Patient 2
        p2 = self.db.query(Patient).filter(Patient.name.like("%Arthur P.%")).first()
        self.assertIsNotNone(p2)
        
        # Collect existing flag IDs before running detection
        initial_flags = self.db.query(InteractionFlag).filter(
            InteractionFlag.patient_id == p2.id,
            InteractionFlag.flag_type == FlagType.pairwise_interaction
        ).all()
        initial_ids = {f.id for f in initial_flags}
        
        # Run detection with db session to persist
        flags = check_pairwise_interactions(p2.medications, self.db)
        self.assertEqual(len(flags), 1)
        
        # Collect flag IDs after running detection
        current_flags = self.db.query(InteractionFlag).filter(
            InteractionFlag.patient_id == p2.id,
            InteractionFlag.flag_type == FlagType.pairwise_interaction
        ).all()
        
        # Identify the newly created flag and add its ID to self.created_flag_ids for cleanup
        for f in current_flags:
            if f.id not in initial_ids:
                self.created_flag_ids.append(f.id)
                
        # Verify exactly one new flag was persisted
        self.assertEqual(len(current_flags) - len(initial_flags), 1)

if __name__ == "__main__":
    unittest.main()
