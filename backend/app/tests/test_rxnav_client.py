import unittest
from unittest.mock import patch, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import SessionLocal, Base
from app.models.models import DrugReference
from app.services.rxnav_client import (
    normalize_drug_name,
    get_drug_class,
    DrugNotFoundError,
    query_rxnav
)

class TestRxNavClient(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        # We connect to our actual test/development database on port 5433
        cls.db = SessionLocal()
        
    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        
    def setUp(self):
        # We will track test CUIs to clean them up in tearDown
        self.test_cuis = ["TEST_CUI_123", "999999", "111111", "222222"]
        
    def tearDown(self):
        # Rollback any active transactions
        self.db.rollback()
        # Explicitly clean up our test concepts from the DB
        self.db.query(DrugReference).filter(DrugReference.rxnorm_cui.in_(self.test_cuis)).delete()
        self.db.commit()

    def test_normalize_from_cache(self):
        """
        Verify that normalize_drug_name retrieves from the local cache if present,
        without hitting the RxNav API.
        """
        # Seed cache
        cui = "TEST_CUI_123"
        cached_drug = DrugReference(
            rxnorm_cui=cui,
            generic_name="Cached Test Drug",
            drug_class="Test Class",
            anticholinergic_score=2,
            is_sedative=True,
            is_renally_cleared=False,
            is_hepatically_cleared=True
        )
        self.db.add(cached_drug)
        self.db.commit()

        # Patch query_rxnav to fail if called
        with patch("app.services.rxnav_client.query_rxnav") as mock_query:
            result = normalize_drug_name("Cached Test Drug", self.db)
            
            # Assert no API calls were made
            mock_query.assert_not_called()
            
            # Assert cache values returned correctly
            self.assertEqual(result["status"], "exact")
            self.assertEqual(result["match"]["rxnorm_cui"], cui)
            self.assertEqual(result["match"]["generic_name"], "Cached Test Drug")
            self.assertEqual(result["match"]["anticholinergic_score"], 2)
            self.assertTrue(result["match"]["is_sedative"])

    @patch("app.services.rxnav_client.query_rxnav")
    def test_normalize_exact_api_match(self, mock_query):
        """
        Verify that a single exact match from the RxNav API is successfully
        resolved, cached, and returned.
        """
        # Mock responses
        # 1. /rxcui.json response (single match)
        # 2. /properties.json response (concept details)
        # 3. /rxclass/class/byRxcui.json response (therapeutic class)
        def side_effect(endpoint, params=None):
            if endpoint == "/rxcui.json":
                return {"idGroup": {"rxnormId": ["999999"]}}
            elif endpoint == "/rxcui/999999/properties.json":
                return {"properties": {"rxcui": "999999", "name": "Api Resolved Generic"}}
            elif endpoint == "/rxclass/class/byRxcui.json":
                return {
                    "rxclassDrugInfoList": {
                        "rxclassDrugInfo": [
                            {
                                "rxclassMinConceptItem": {
                                    "className": "API Drug Class",
                                    "classType": "ATC"
                                }
                            }
                        ]
                    }
                }
            return {}

        mock_query.side_effect = side_effect

        # Call normalization
        result = normalize_drug_name("Api Brand Name", self.db)

        # Assert correct structure
        self.assertEqual(result["status"], "exact")
        self.assertEqual(result["match"]["rxnorm_cui"], "999999")
        self.assertEqual(result["match"]["generic_name"], "Api Resolved Generic")
        self.assertEqual(result["match"]["drug_class"], "API Drug Class")
        
        # Verify it was added to database cache
        db_drug = self.db.query(DrugReference).filter(DrugReference.rxnorm_cui == "999999").first()
        self.assertIsNotNone(db_drug)
        self.assertEqual(db_drug.generic_name, "Api Resolved Generic")

    @patch("app.services.rxnav_client.query_rxnav")
    def test_normalize_approximate_ambiguous(self, mock_query):
        """
        Verify that multiple candidates returned by the approximateTerm API
        result in an ambiguous status response.
        """
        def side_effect(endpoint, params=None):
            if endpoint == "/rxcui.json":
                return {"idGroup": {}}  # No exact match
            elif endpoint == "/approximateTerm.json":
                return {
                    "approximateGroup": {
                        "candidate": [
                            {"rxcui": "111111", "score": "80"},
                            {"rxcui": "222222", "score": "75"}
                        ]
                    }
                }
            elif endpoint == "/rxcui/111111/properties.json":
                return {"properties": {"name": "Candidate One"}}
            elif endpoint == "/rxcui/222222/properties.json":
                return {"properties": {"name": "Candidate Two"}}
            elif endpoint == "/rxclass/class/byRxcui.json":
                return {}
            return {}

        mock_query.side_effect = side_effect

        # Call normalization
        result = normalize_drug_name("Ambiguous Term", self.db)

        # Assert ambiguous status and multiple candidates
        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual(len(result["candidates"]), 2)
        self.assertEqual(result["candidates"][0]["rxnorm_cui"], "111111")
        self.assertEqual(result["candidates"][0]["generic_name"], "Candidate One")
        self.assertEqual(result["candidates"][1]["rxnorm_cui"], "222222")
        self.assertEqual(result["candidates"][1]["generic_name"], "Candidate Two")

    @patch("app.services.rxnav_client.query_rxnav")
    def test_normalize_no_match(self, mock_query):
        """
        Verify that when neither exact nor approximate match endpoints return results,
        a DrugNotFoundError is raised.
        """
        # Mock empty responses
        mock_query.return_value = {}

        with self.assertRaises(DrugNotFoundError):
            normalize_drug_name("Unknown Fake Medication", self.db)

if __name__ == "__main__":
    unittest.main()
