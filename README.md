# PLAYORA — Esports Scrims Platform

A full-stack starter for a multi-game scrims platform supporting BGMI, Free Fire, Valorant and Call of Duty Mobile.

## Stack
- Frontend: React + Vite
- Backend: Python FastAPI
- Database: PostgreSQL + SQLAlchemy
- Frontend hosting: Vercel
- Backend hosting: Render

## Project structure
```text
PLAYORA/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── data/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
└── backend/
    ├── app/
    │   ├── routers/
    │   ├── database.py
    │   ├── main.py
    │   ├── models.py
    │   └── schemas.py
    ├── requirements.txt
    └── .env.example
```

## Run locally

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env
# Edit DATABASE_URL in .env for your PostgreSQL database.
uvicorn app.main:app --reload
```
API docs: http://127.0.0.1:8000/docs

### 2. Frontend
In another terminal:
```bash
cd frontend
npm install
npm run dev
```
Open the local URL printed by Vite (normally http://localhost:5173).

The homepage currently uses sample scrim data so the visual experience can be built before connecting live API data. The backend includes a health endpoint and initial scrim-list endpoint.

## Deployment outline

### PostgreSQL
Create a PostgreSQL database (Render PostgreSQL or another managed PostgreSQL provider). Keep its connection string private.

### Render — backend
- Create a new **Web Service** from the repository.
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Add environment variables:
  - `DATABASE_URL`: PostgreSQL connection string
  - `FRONTEND_ORIGIN`: deployed Vercel URL
- After deployment, test `/health` and `/docs`.

### Vercel — frontend
- Import the repository into Vercel.
- Root directory: `frontend`
- Build command: `npm run build`
- Output directory: `dist`
- Add `VITE_API_URL` with the deployed Render backend URL, including `https://`.
- Redeploy after setting environment variables.

## Product requirements locked in
- Games: BGMI, Free Fire, Valorant, Call of Duty Mobile
- Roles: Player, Team, Organizer, Admin
- Scrims: Free and paid
- Design: original PLAYORA identity inspired by the reference platform, not a pixel-for-pixel copy.

## Build sequence
1. Foundation and responsive homepage (included).
2. Authentication and role-based access.
3. Teams, rosters and player profiles.
4. Organizer scrim creation and slot registration.
5. Paid entry checkout, payment verification and refunds.
6. Match rooms, results, leaderboards and admin moderation.
7. Deployment, security review and testing.

**Important:** Paid registrations should not be enabled for real users until payment-provider integration, webhook verification, refund rules, organizer verification and applicable legal/compliance requirements are implemented.
