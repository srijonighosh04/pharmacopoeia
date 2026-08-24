import json
import urllib.request
import urllib.parse
from typing import Any, Dict, List
from sqlalchemy.orm import Session
from app.models.models import DrugReference

class DrugNotFoundError(Exception):
    """Exception raised when a drug name cannot be resolved to any RxNorm concept."""
    pass

def query_rxnav(endpoint: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Helper function to send HTTP requests to the NIH RxNav API.
    Uses standard library urllib.request to be dependency-free.
    """
    url = f"https://rxnav.nlm.nih.gov/REST{endpoint}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    
    req = urllib.request.Request(
        url, 
        headers={
            "Accept": "application/json",
            "User-Agent": "PharmacopoeiaApp/1.0"
        }
    )
    
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as e:
        raise RuntimeError(f"RxNav API call failed: {e}")

def get_drug_class(rxnorm_cui: str) -> str:
    """
    Queries RxNav's related-class endpoint to resolve the drug's therapeutic class.
    Prioritizes ATC classifications, then EPC, then falls back to any available class.
    """
    try:
        data = query_rxnav("/rxclass/class/byRxcui.json", {"rxcui": rxnorm_cui})
        info_list = data.get("rxclassDrugInfoList", {}).get("rxclassDrugInfo", [])
        if not info_list:
            return "Unknown"
        
        # Look for ATC class
        for info in info_list:
            class_item = info.get("rxclassMinConceptItem", {})
            if class_item.get("classType") == "ATC":
                return class_item.get("className")
                
        # Look for EPC (Established Pharmacologic Class)
        for info in info_list:
            class_item = info.get("rxclassMinConceptItem", {})
            if class_item.get("classType") == "EPC":
                return class_item.get("className")
                
        # Fallback to any class name
        return info_list[0].get("rxclassMinConceptItem", {}).get("className", "Unknown")
    except Exception:
        return "Unknown"

def normalize_drug_name(raw_name: str, db: Session) -> Dict[str, Any]:
    """
    Resolves a raw drug name to its RxNorm CUI and generic name.
    1. Checks the local cache (drug_references table) first.
    2. Calls the NIH RxNav exact match API.
    3. Calls the NIH RxNav approximateTerm API if no exact match is found.
    4. Handles ambiguous matches and no-match exceptions.
    """
    cleaned_name = raw_name.strip()
    if not cleaned_name:
        raise DrugNotFoundError("Drug name cannot be empty")

    # Step 1: Check cache by generic_name
    cached = db.query(DrugReference).filter(DrugReference.generic_name.ilike(cleaned_name)).first()
    if cached:
        return {
            "status": "exact",
            "match": {
                "rxnorm_cui": cached.rxnorm_cui,
                "generic_name": cached.generic_name,
                "drug_class": cached.drug_class,
                "anticholinergic_score": cached.anticholinergic_score,
                "is_sedative": cached.is_sedative,
                "is_renally_cleared": cached.is_renally_cleared,
                "is_hepatically_cleared": cached.is_hepatically_cleared
            }
        }

    # Step 2: Query RxNav exact match
    try:
        exact_data = query_rxnav("/rxcui.json", {"name": cleaned_name})
        rxnorm_ids = exact_data.get("idGroup", {}).get("rxnormId", [])
    except Exception:
        rxnorm_ids = []

    # If we have exactly one exact match CUI
    if rxnorm_ids and len(rxnorm_ids) == 1:
        cui = rxnorm_ids[0]
        # Check cache by CUI
        cached_by_cui = db.query(DrugReference).filter(DrugReference.rxnorm_cui == cui).first()
        if cached_by_cui:
            return {
                "status": "exact",
                "match": {
                    "rxnorm_cui": cached_by_cui.rxnorm_cui,
                    "generic_name": cached_by_cui.generic_name,
                    "drug_class": cached_by_cui.drug_class,
                    "anticholinergic_score": cached_by_cui.anticholinergic_score,
                    "is_sedative": cached_by_cui.is_sedative,
                    "is_renally_cleared": cached_by_cui.is_renally_cleared,
                    "is_hepatically_cleared": cached_by_cui.is_hepatically_cleared
                }
            }
        
        # Query properties for canonical generic name
        prop_data = query_rxnav(f"/rxcui/{cui}/properties.json")
        generic_name = prop_data.get("properties", {}).get("name", cleaned_name)
        drug_class = get_drug_class(cui)
        
        # Save to cache
        new_ref = DrugReference(
            rxnorm_cui=cui,
            generic_name=generic_name,
            drug_class=drug_class,
            anticholinergic_score=0,
            is_sedative=False,
            is_renally_cleared=False,
            is_hepatically_cleared=False
        )
        db.add(new_ref)
        db.commit()
        db.refresh(new_ref)
        
        return {
            "status": "exact",
            "match": {
                "rxnorm_cui": new_ref.rxnorm_cui,
                "generic_name": new_ref.generic_name,
                "drug_class": new_ref.drug_class,
                "anticholinergic_score": 0,
                "is_sedative": False,
                "is_renally_cleared": False,
                "is_hepatically_cleared": False
            }
        }

    # Step 3: Query approximate terms for spelling/partial matches
    try:
        approx_data = query_rxnav("/approximateTerm.json", {"term": cleaned_name, "maxEntries": 5})
        candidates = approx_data.get("approximateGroup", {}).get("candidate", [])
    except Exception as e:
        raise DrugNotFoundError(f"Error querying spelling suggestions for: {cleaned_name}. Details: {e}")

    if not candidates:
        raise DrugNotFoundError(f"No match found for drug name: '{cleaned_name}'")

    # Step 4: Resolve properties of candidates
    unique_candidates = []
    seen_cuis = set()
    
    for cand in candidates:
        cui = cand.get("rxcui")
        if not cui or cui in seen_cuis:
            continue
        seen_cuis.add(cui)
        
        # Check cache
        cached_cand = db.query(DrugReference).filter(DrugReference.rxnorm_cui == cui).first()
        if cached_cand:
            unique_candidates.append({
                "rxnorm_cui": cached_cand.rxnorm_cui,
                "generic_name": cached_cand.generic_name,
                "drug_class": cached_cand.drug_class,
                "anticholinergic_score": cached_cand.anticholinergic_score,
                "is_sedative": cached_cand.is_sedative,
                "is_renally_cleared": cached_cand.is_renally_cleared,
                "is_hepatically_cleared": cached_cand.is_hepatically_cleared
            })
        else:
            try:
                prop_data = query_rxnav(f"/rxcui/{cui}/properties.json")
                name = prop_data.get("properties", {}).get("name")
                if name:
                    drug_class = get_drug_class(cui)
                    unique_candidates.append({
                        "rxnorm_cui": cui,
                        "generic_name": name,
                        "drug_class": drug_class,
                        "anticholinergic_score": 0,
                        "is_sedative": False,
                        "is_renally_cleared": False,
                        "is_hepatically_cleared": False
                    })
            except Exception:
                continue

    if not unique_candidates:
        raise DrugNotFoundError(f"No match found for drug name: '{cleaned_name}'")

    # If only 1 candidate remains after resolving, treat as exact
    if len(unique_candidates) == 1:
        match_info = unique_candidates[0]
        # Cache it
        cached_cand = db.query(DrugReference).filter(DrugReference.rxnorm_cui == match_info["rxnorm_cui"]).first()
        if not cached_cand:
            new_ref = DrugReference(
                rxnorm_cui=match_info["rxnorm_cui"],
                generic_name=match_info["generic_name"],
                drug_class=match_info["drug_class"],
                anticholinergic_score=0,
                is_sedative=False,
                is_renally_cleared=False,
                is_hepatically_cleared=False
            )
            db.add(new_ref)
            db.commit()
        return {
            "status": "exact",
            "match": match_info
        }

    return {
        "status": "ambiguous",
        "candidates": unique_candidates
    }
