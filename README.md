# NyayaSaathi — Karnataka Legal Assistance, Case Intelligence & Land Verification Platform

NyayaSaathi is a responsive, full-stack legal-technology web application tailored for **Karnataka, India**, supporting **English, Kannada (ಕನ್ನಡ), and Hindi (हिन्दी)**.

> **Core Transparency Principle:** NyayaSaathi provides structured legal information, document intelligence, and due-diligence organization. It never labels a property "100% safe", never declares guilt or predicts sentences, never fakes bar-verification of advocates, and never simulates official government APIs as live integrations.

---

## Quick Start (Local Development)

### Prerequisites
- Python 3.11+ (tested on 3.14.5)
- Node.js 18+ (tested on 24.16.0)

### 1. Start the FastAPI Backend (`http://localhost:8000`)
```powershell
cd d:\pro1\backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- Interactive OpenAPI docs: `http://localhost:8000/docs`
- Local SQLite database (`nyayasaathi.db`) and seed data initialize automatically on startup.
- Production PostgreSQL + PostGIS DDL is included at [docs/database_schema.sql](docs/database_schema.sql).

### 2. Start the React + Vite Frontend (`http://localhost:5173`)
```powershell
cd d:\pro1\frontend
npm install
npm run dev
```

---

## Seeded Demo Accounts (Password: `DemoUser@2026`)

| Role | Email | Access Scope |
|---|---|---|
| Land Buyer | `buyer@nyayasaathi.demo` | Includes `[DEMO] GDA Layout Plot #42` with overlapping-sale risk demonstration |
| Citizen / General User | `citizen@nyayasaathi.demo` | Personal workspace (denied Govt Compliance & Admin) |
| Land Seller | `seller@nyayasaathi.demo` | Kannada-preferred seller workspace |
| Student | `student@nyayasaathi.demo` | Private trauma-informed student portal |
| Registered Advocate (Demo) | `advocate@nyayasaathi.demo` | Sees only consented/shared files |
| Legal Researcher | `researcher@nyayasaathi.demo` | Legal KB update access |
| Govt Legal Cell Officer | `govt@nyayasaathi.demo` | Restricted Government Compliance (upload & legally verify orders) |
| Govt Dept Officer | `dept@nyayasaathi.demo` | Restricted Government Compliance (log compliance evidence) |
| Platform Admin | `admin@nyayasaathi.demo` | Admin, Audit Logs, Roles, Legal KB |
| System Auditor | `auditor@nyayasaathi.demo` | Read-only Audit Logs & Govt Compliance |

---

## Documentation Index
- [System Architecture & API Plan](docs/ARCHITECTURE.md)
- [PostgreSQL + PostGIS Production Schema](docs/database_schema.sql)
- [API Integration Guide](docs/API_INTEGRATION_GUIDE.md)
- [Security, Privacy & Compliance](docs/SECURITY_AND_PRIVACY.md)
- [Testing Matrix & Integration Roadmap](docs/TESTING_AND_ROADMAP.md)
- [Environment Configuration Template](.env.example)
