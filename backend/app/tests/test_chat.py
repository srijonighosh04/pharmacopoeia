import unittest
from unittest.mock import patch, MagicMock
from types import SimpleNamespace
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.models import Patient, Medication, InteractionFlag, Review
from app.agents.review_chat import run_review_chat

class TestReviewChatAgent(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()
        
    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        
    def setUp(self):
        self.created_review_ids = []

    def tearDown(self):
        if self.created_review_ids:
            self.db.query(Review).filter(Review.id.in_(self.created_review_ids)).delete()
            self.db.commit()

    @patch("app.agents.review_chat.Anthropic")
    def test_chat_agent_loop_mocked(self, mock_anthropic_class):
        """
        Verify that the pharmacist chat agent handles follow-up dialogue, executes tools
        (like explain_burden_calculation), and returns the clinical text response.
        """
        mock_client = MagicMock()
        mock_anthropic_class.return_value = mock_client
        
        # Round 1: Claude asks for burden calculation details
        mock_block_1 = SimpleNamespace(type="tool_use", id="chat_call_1", name="explain_burden_calculation", input={})
        mock_resp_1 = SimpleNamespace(content=[mock_block_1])
        
        # Round 2: Claude provides the final answer text
        final_answer = "The sedative load is flagged because the patient is taking 4 separate CNS depressants concurrently, compounding fall risk."
        mock_block_2 = SimpleNamespace(type="text", text=final_answer)
        mock_resp_2 = SimpleNamespace(content=[mock_block_2])
        
        mock_client.messages.create.side_effect = [mock_resp_1, mock_resp_2]
        
        # Retrieve Patient 3 (Margaret K.)
        p3 = self.db.query(Patient).filter(Patient.name.like("%Margaret K.%")).first()
        self.assertIsNotNone(p3)
        
        # Execute chat agent
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test_api_key"}):
            reply = run_review_chat(
                patient_id=p3.id,
                message="Why is the sedative load flagged?",
                history=[],
                db=self.db
            )
            
            # Assertions
            self.assertEqual(reply, final_answer)
            self.assertEqual(mock_client.messages.create.call_count, 2)

if __name__ == "__main__":
    unittest.main()
