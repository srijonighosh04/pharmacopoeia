# Pharmacopoeia

An agentic tool that reviews a patient's full medication list for drug interactions and cumulative polypharmacy risk.

## Project Structure

```
/backend   - Python FastAPI application
/frontend  - Next.js (App Router) + TypeScript + Tailwind CSS application
/shared    - Shared type definitions
```

## Prerequisites

- Python 3.10+
- Node.js 18+ (npm)
- Docker (optional, for Postgres database stub)

## Getting Started

### 1. Database Setup (Optional)
Run the local Postgres instance:
```bash
docker compose up -d
```

### 2. Backend Setup
Navigate to `/backend`:
```bash
cd backend
python -m venv venv
# On Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# On Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```
The backend API health check will be live at `http://localhost:8000/health`.

### 3. Frontend Setup
Navigate to `/frontend`:
```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```
The Next.js landing page will be live at `http://localhost:3000`.
