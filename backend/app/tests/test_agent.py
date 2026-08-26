import unittest
from unittest.mock import patch, MagicMock
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.models import Patient, Medication, InteractionFlag, Review
from app.agents.review_agent import run_review_agent

class TestReviewAgent(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()
        
    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        
    def setUp(self):
        # We will track created review IDs for cleanup
        self.created_review_ids = []

    def tearDown(self):
        if self.created_review_ids:
            self.db.query(Review).filter(Review.id.in_(self.created_review_ids)).delete()
            self.db.commit()

    @patch("app.agents.review_agent.Anthropic")
    def test_react_agent_loop_mocked(self, mock_anthropic_class):
        """
        Verify that the agent ReAct loop handles tool calls (get_patient_context, get_drug_detail)
        and successfully parses and validates the final submit_pharmacist_report call.
        """
        from types import SimpleNamespace
        
        # Set up mock instances
        mock_client = MagicMock()
        mock_anthropic_class.return_value = mock_client
        
        # Set up mock messages returned in each round of creation
        # Round 1: Claude asks for patient context
        mock_block_1 = SimpleNamespace(type="tool_use", id="call_1", name="get_patient_context", input={})
        mock_resp_1 = SimpleNamespace(content=[mock_block_1])
        
        # Round 2: Claude asks for drug detail on Amitriptyline CUI (702)
        mock_block_2 = SimpleNamespace(type="tool_use", id="call_2", name="get_drug_detail", input={"rxnorm_cui": "702"})
        mock_resp_2 = SimpleNamespace(content=[mock_block_2])
        
        # Round 3: Claude submits the final pharmacist report
        report_data = {
            "executive_summary": "The patient exhibits significant additive CNS depressive risk and elevated anticholinergic burden.",
            "ranked_concerns": [
                {
                    "concern": "High Anticholinergic Cognitive Burden",
                    "explanation": "Concurrent use of Amitriptyline and Diphenhydramine produces an additive anticholinergic score of 6, increasing risk of falls and cognitive decline in this 82-year-old patient.",
                    "involved_drugs": ["Amitriptyline 25mg", "Diphenhydramine 25mg"],
                    "urgency": "high"
                },
                {
                    "concern": "Cumulative Sedative Load",
                    "explanation": "Concurrent use of 4 sedating agents is a major fall risk, compounded by mild renal impairment.",
                    "involved_drugs": ["Amitriptyline 25mg", "Diphenhydramine 25mg", "Lorazepam 0.5mg", "Gabapentin 300mg"],
                    "urgency": "high"
                }
            ],
            "cumulative_burden_summary": "This is a cumulative issue; no single drug is the sole culprit, rather it is the overall chemical load.",
            "recommended_actions": [
                "Discontinue Diphenhydramine and consider a non-anticholinergic alternative.",
                "Taper and re-evaluate the clinical need for Lorazepam."
            ],
            "confidence_level": "high"
        }
        mock_block_3 = SimpleNamespace(type="tool_use", id="call_3", name="submit_pharmacist_report", input=report_data)
        mock_resp_3 = SimpleNamespace(content=[mock_block_3])
        
        # Define side effects for Messages.create calls
        mock_client.messages.create.side_effect = [mock_resp_1, mock_resp_2, mock_resp_3]
        
        # Retrieve Patient 3 (Margaret K. - seeded complex polypharmacy case)
        p3 = self.db.query(Patient).filter(Patient.name.like("%Margaret K.%")).first()
        self.assertIsNotNone(p3, "Patient Margaret K. must be seeded in the database")
        
        # Execute the agent
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test_api_key"}):
            report = run_review_agent(p3.id, self.db)
            
            # Assertions on final report validation
            self.assertIsNotNone(report)
            self.assertEqual(report["confidence_level"], "high")
            self.assertEqual(len(report["ranked_concerns"]), 2)
            self.assertEqual(report["ranked_concerns"][0]["urgency"], "high")
            self.assertIn("Amitriptyline 25mg", report["ranked_concerns"][0]["involved_drugs"])
            
            # Verify client messages calls count
            self.assertEqual(mock_client.messages.create.call_count, 3)

if __name__ == "__main__":
    unittest.main()
