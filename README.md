# Pharmacopoeia

An agentic decision-support application designed to analyze a patient's full medication profile for drug-drug interactions and cumulative polypharmacy burdens.

Unlike standard clinical checkers that evaluate medications only in isolated pairs, **Pharmacopoeia** analyzes the entire list holistically against patient-specific clearance pathways and clinical risk factors.

---

## 1. Project Overview & The Core Thesis

### The Polypharmacy Problem
Standard clinical drug checkers (e.g., standard pharmacy software or simple consumer checkers) isolate pairwise drug-drug interactions. They check if *Drug A* interacts with *Drug B*. While critical, this methodology has a massive blind spot: it completely misses **cumulative polypharmacy burdens**.

A patient taking 9 medications might have zero single flagged pairwise interactions, yet suffer from severe cognitive impairment, fall risks, or drug toxicity due to:
* **Cumulative Anticholinergic Load**: Summing multiple mild anticholinergic agents.
* **CNS Sedative Overload**: Combining multiple minor sedatives, compounding somnolence and ataxia.
* **Organ Clearance Pathway Saturation**: Multiple renally or hepatically cleared medications competing for excretion in a patient with compromised organ function.
* **Therapeutic Class Duplication**: Receiving multiple drugs from the same pharmacological class, increasing side-effect risks without providing additional therapeutic benefit.

### The Thesis
**Cumulative polypharmacy risk across a complete medication list is often more clinically significant than any single flagged pair.** Most basic checkers miss this because they lack the ability to reason across the whole list and the patient's individual clinical metadata (age, renal function, etc.). Pharmacopoeia solves this by combining deterministic clinical engines with a reasoning agent layer to reconcile patient medication profiles.

---

## 2. System Architecture

```mermaid
graph TD
    A[Prescriber Browser / Client] -->|1. Request Audit / Chat| B[FastAPI Backend Gateway]
    B -->|2. Query Cache / Fetch| C[PostgreSQL Database]
    B -->|3. Resolve & Standardize Names| D[NIH RxNav API Client]
    
    subgraph Clinical Detection Engines
        E[Pairwise Detector]
        F[Anticholinergic Burden Calculator]
        G[Sedative Load Detector]
        H[Clearance Clustering Analyzer]
        I[Therapeutic Duplication Checker]
    end
    
    B -->|4. Pipe Medications| Clinical Detection Engines
    Clinical Detection Engines -->|5. Aggregate Flags & Scores| J[Compounding Risk Scorer]
    J -->|6. Save Flags & Scores| C
    
    subgraph Agent Layer
        K[Anthropic Claude ReAct Agent]
        L[Clinical Consultation Chat Layer]
    end
    
    B -->|7. Invoke Review Agent| K
    K -->|8. Fetch Patient Data & Flags| C
    K -->|9. Clinical Reasoning / Tool Use| K
    K -->|10. Generate Reconciliation Report| C
    B -->|11. Return Report & Live Chat Q&A| A
```

---

## 3. Detection Methodology

Pharmacopoeia utilizes two layers of detection engines:

### A. Pairwise Interaction Checking
* **Methodology**: Evaluates every unique pair of medications on the patient's list.
* **Implementation**: Queries NIH RxNav APIs for documented interactions. For robustness, if the NIH API is unavailable, the engine falls back to a curated local database of highly significant, clinically documented interactions (e.g., Sildenafil + Nitrates).

### B. Cumulative Burden Checks (The Core Differentiator)
1. **Anticholinergic Cognitive Burden (ACB)**:
   - Sums the anticholinergic index scores (0–3) of all drugs on the patient's list.
   - Flagged when the total score crosses clinically meaningful thresholds (Score $\ge$ 3).
   - *Core insight*: A patient taking three level-1 drugs has the same cognitive impairment and fall risk as a patient taking a single level-3 drug, but standard checkers flag only the latter.
2. **CNS Sedative Load**:
   - Tallies all active central nervous system depressants (e.g., benzodiazepines, muscle relaxants, gabapentinoids, sedating antihistamines).
   - If the count is high ($\ge$ 3) or if the patient is elderly ($\ge$ 65) with mild/moderate renal impairment, a critical warning is raised.
3. **Organ Clearance Pathway Saturation**:
   - Analyzes competing clearance pathways. If a patient with compromised renal function (mild/moderate impairment) is taking multiple renally-cleared drugs (e.g., Metformin, Furosemide, Gabapentin), it warns of potential drug accumulation.
4. **Therapeutic Duplication**:
   - Identifies drugs from the same therapeutic class (e.g., two ACE Inhibitors like Lisinopril and Enalapril) prescribed concurrently, flagging unnecessary risk.

---

## 4. Agentic Consultation Layer

Instead of using static templates that merge risk flags into raw text, Pharmacopoeia uses an **agentic clinical pharmacist agent** built with the Anthropic API (Claude):

### Why an Agent?
* **Holistic Clinical Reasoning**: An agent can reason like a human clinical pharmacist. It doesn't just list the flags; it reconciles them in context. It notices that "the sedative load flag alone is moderate, but combined with this patient's mild renal impairment and age, the practical fall risk is significant."
* **Dynamic Q&A**: Prescribers can consult the agent in real time about alternative medications, pathway competition, or the impact of removing a specific drug.

### Explicit Section Separation
The agent is designed to explicitly distinguish **"single clear interaction"** findings from **"cumulative burden"** findings in its report. This is crucial because they require different clinical responses:
1. **Single interactions** usually require swapping or discontinuing one drug immediately.
2. **Cumulative burdens** require gradual titration, general fall precautions, or cognitive assessments.

---

## 5. Design Rationale: The Apothecary Ledger

The interface uses a custom **warm, clinical ledger / apothecary-ledger** aesthetic. 
* **Design Rationale**: The design is inspired by historical medical ledgers and pharmacopeias, conveying precision, history, and deliberate clinical care. 
* **Palette**: 
  - Background: Parchment (`#EDE6D6`) — soft, low-contrast, paper-like.
  - Text: Charcoal Ink (`#201D1A`) — high-readability text mimicking written ink.
  - Highlights: Amber (`#A8672B`) and Dark Amber (`#8F4F15`) — for warnings, links, and selected states.
  - Alerts: Signal Red (`#B23A2E`) — for high-urgency contraindications.
  - Accents: Sage Green (`#6E7B58`) — for low-risk indicators.
* **Typography**: Fraunces (serif for display headers), Source Serif 4 (serif for clinical logs), and IBM Plex Mono (monospace for drug codes, active compounds, and scores).

---

## 6. Technical Stack

| Component | Technology | Description |
| :--- | :--- | :--- |
| **Backend Core** | FastAPI (Python) | High-performance API framework |
| **Database** | PostgreSQL | Relational database mapping patients, medications, and reviews |
| **ORM** | SQLAlchemy | Python SQL Toolkit and Object Relational Mapper |
| **Agent LLM** | Anthropic Claude Sonnet | Advanced reasoning clinical agent |
| **Frontend Core** | Next.js (TypeScript) | React Framework with App Router |
| **Styling** | Vanilla CSS / Tailwind | Apothecary design tokens |
| **Visual Graphics** | SVG / React Hooks | Interactive interaction reaction diagram |

---

## 7. Setup & Run Instructions

### Prerequisites
* Python 3.10+
* Node.js 18+
* PostgreSQL (Running locally on port `5433` or mapped via Docker)

### 1. Database Initialization
Run the local Postgres stub container (configured in docker-compose):
```bash
docker compose up -d
```

### 2. Backend Setup
Navigate to `/backend`:
```bash
cd backend
python -m venv venv
# Windows:
.\venv\Scripts\Activate.ps1
# Mac/Linux:
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Set database URL to: postgresql://postgres:password@localhost:5433/pharmacopoeia
# Fill in ANTHROPIC_API_KEY

# Apply database migrations
alembic upgrade head

# Seed reference data and 4 demo patients
python scripts/seed_drug_reference.py
python app/scripts/seed.py

# Start backend server
uvicorn app.main:app --port 8000
```
Health endpoint is active at `http://localhost:8000/api/patients`.

### 3. Frontend Setup
Navigate to `/frontend`:
```bash
cd frontend
npm install
cp .env.example .env.local
# Set NEXT_PUBLIC_API_URL=http://localhost:8000

npm run dev
```
Open `http://localhost:3000` to access the clinical registry dashboard.

---

## 8. Interface Screenshots

* **[Placeholder: Registry Homepage](file:///c:/Users/SRIJONI%20GHOSH/OneDrive/Documents/Coding/pharmacopoeia/Screenshots/landing_page.png)**
* **[Placeholder: Patient Review & Reaction Diagram](file:///c:/Users/SRIJONI%20GHOSH/OneDrive/Documents/Coding/pharmacopoeia/Screenshots/patient_review_page.png)**
* **[Placeholder: Interaction Line Selection Monograph](file:///c:/Users/SRIJONI%20GHOSH/OneDrive/Documents/Coding/pharmacopoeia/Screenshots/line_clicked_view.png)**
* **[Placeholder: Active Prescriber Consultation Q&A](file:///c:/Users/SRIJONI%20GHOSH/OneDrive/Documents/Coding/pharmacopoeia/Screenshots/node_clicked_view.png)**
