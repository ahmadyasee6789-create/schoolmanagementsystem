# School Management System

A full-stack School Management System project with **backend** (FastAPI) and **frontend** (Next.js).  
This system allows managing students, classrooms, sessions, enrollments, and more.

## Local demo screenshots

The landing page screenshot slots use synthetic demo content only. To create a
local demo tenant, first start a disposable PostgreSQL container and apply the
current schema from `backend`:

```powershell
docker run --rm -d --name schoolix-demo-db -e POSTGRES_USER=schoolix -e POSTGRES_PASSWORD=schoolix -e POSTGRES_DB=schoolix_demo_local -p 55432:5432 postgres:16
cd backend
$env:DATABASE_URL = "postgresql+psycopg2://schoolix:schoolix@127.0.0.1:55432/schoolix_demo_local"
$env:ALLOW_DEMO_SEED = "1"
docker exec schoolix-demo-db pg_isready -U schoolix
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe scripts\seed_demo_school.py
```

For local screenshot capture, sign in as `demo-owner@example.com` with
`SchoolixDemoOnly2026!`. These credentials are only for this throwaway demo DB.

Stop and remove the disposable database container afterward with
`docker stop schoolix-demo-db`. The seed refuses to run unless
`ALLOW_DEMO_SEED=1` and the database URL points to a loopback PostgreSQL or
SQLite file whose name includes `demo` or `test`. Do not set the URL to a hosted
or production database. The script does not create schemas or run migrations.

Capture these pages from the seeded school: dashboard, student profile, fee
collection, attendance, exams/report cards, and a narrow mobile dashboard. Use
about 1440 pixels wide for desktop screenshots (phone proportions for mobile),
export as WebP under 200 KB each, and put the files in
`sms-frontend/public/landing/` with these names:
`dashboard.webp`, `student-profile.webp`, `fee-collection.webp`,
`attendance.webp`, `exams-report-cards.webp`, and `mobile-dashboard.webp`.
Only capture the local demo tenant; do not include real student details or
photos. Screenshot files are intentionally not included in this repository.

---

## 📁 Project Structure
├── backend/ # FastAPI backend
│ ├── app/ # Source code
│ ├── venv/ # Python virtual environment
│ └── requirements.txt
├── sms-frontend/ # Next.js frontend
│ ├── app/ # Next.js app folder
│ ├── public/ # Static assets
│ ├── package.json
│ └── .gitignore
└── README.md

---

## ⚙️ Tech Stack

- **Backend:** FastAPI, SQLAlchemy, PostgreSQL 
- **Frontend:** Next.js, React, Material ui
- **Authentication & Authorization:** JWT tokens, role-based access
- **Other Tools:** Git, GitHub, VS Code

---

## 🚀 Getting Started

### 1. Backend Setup

```bash
# Navigate to backend
cd backend

# Create virtual environment (if not already)
python -m venv venv
source venv/Scripts/activate  # Windows
# OR
source venv/bin/activate      # Mac/Linux

# Install dependencies
pip install -r requirements.txt

# Run the server
uvicorn app.main:app --reload
# Navigate to frontend
cd sms-frontend

# Install dependencies
npm install

# Run development server
npm run dev
