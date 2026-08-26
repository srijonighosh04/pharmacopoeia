import sys
import os

# Add backend root to sys.path so we can import app modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from dotenv import load_dotenv
load_dotenv()

from app.core.database import SessionLocal
from app.models.models import Patient
from app.agents.review_chat import run_review_chat

def run_manual_chat_test():
    """
    Sanity-checks the clinical chat grounding by simulating a dialogue
    with the pharmacist chat agent for Patient 3 (Margaret K.).
    """
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key or api_key == "your_anthropic_api_key_here":
        print("\n" + "="*80)
        print("[WARNING] ANTHROPIC_API_KEY is currently set to a placeholder.")
        print("Please replace it in your backend/.env file with a valid Anthropic key to run live agent tests.")
        print("="*80 + "\n")
        return

    print("\nStarting clinical pharmacist chat grounding sanity-check...")
    db = SessionLocal()
    
    try:
        # Resolve Patient 3 (Margaret K. - Complex Polypharmacy Case)
        patient = db.query(Patient).filter(Patient.name.like("%Margaret K.%")).first()
        if not patient:
            print("[ERROR] Patient Margaret K. is not seeded in the database.")
            return
            
        patient_id = str(patient.id)
        print(f"Patient Resolved: {patient.name} (UUID: {patient_id})")
        print("-" * 50)
        
        # We will hold the client-side conversation history list
        history = []
        
        # Test Case 1: Explain cumulative sedative load rationale
        q1 = "Why is the sedative load flagged if no single interaction was found?"
        print(f"\n[Prescriber]: {q1}")
        print("Thinking...")
        reply1 = run_review_chat(patient_id, q1, history, db)
        print(f"[Pharmacist Assistant]: {reply1}")
        history.append({"role": "user", "content": q1})
        history.append({"role": "assistant", "content": reply1})
        print("-" * 50)
        
        # Test Case 2: Simulate medication deletion
        q2 = "What would happen if we removed Amitriptyline 25mg from this list?"
        print(f"\n[Prescriber]: {q2}")
        print("Thinking...")
        reply2 = run_review_chat(patient_id, q2, history, db)
        print(f"[Pharmacist Assistant]: {reply2}")
        history.append({"role": "user", "content": q2})
        history.append({"role": "assistant", "content": reply2})
        print("-" * 50)
        
        # Test Case 3: Ranked concern prioritization
        q3 = "Which concern should the prescriber address first?"
        print(f"\n[Prescriber]: {q3}")
        print("Thinking...")
        reply3 = run_review_chat(patient_id, q3, history, db)
        print(f"[Pharmacist Assistant]: {reply3}")
        history.append({"role": "user", "content": q3})
        history.append({"role": "assistant", "content": reply3})
        print("-" * 50)
        
        print("\nClinical pharmacist chat grounding sanity-check complete!")
        
    except Exception as e:
        print(f"[ERROR] Chat agent execution failed: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    run_manual_chat_test()
