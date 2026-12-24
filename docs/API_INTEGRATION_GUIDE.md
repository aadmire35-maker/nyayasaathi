# NyayaSaathi — Official Integration & API Guide

## REST API Base URL
- Local dev: `http://localhost:8000/api/v1`
- Interactive Swagger UI: `http://localhost:8000/docs`
- Authentication: `Authorization: Bearer <jwt_token>` (issued by `/api/v1/auth/login` or `/api/v1/auth/register`).

## External Source Integration Policy
Every external source uses a transparent adapter registered in `backend/app/services/legal_kb_seed.py` (`INTEGRATION_SOURCES`).

| Source | Status in Local Build | Official URL | Integration Requirements for Live Mode |
|---|---|---|---|
| **Bhoomi (RTC / Mutation)** | `guided_manual_upload` | https://landrecords.karnataka.gov.in/ | Karnataka Revenue Dept. API MoU & whitelisted keys |
| **Dishaank / KSRSAC** | `guided_manual_upload` | https://ksrsac.karnataka.gov.in/ | Authorized WMS/WFS cadastral parcel feed |
| **Kaveri 2.0 (EC / Deeds)** | `guided_manual_upload` | https://kaveri.karnataka.gov.in/ | Stamps & Registration Dept. API authorization |
| **Mojini / SSLR** | `guided_manual_upload` | https://rdservices.karnataka.gov.in/ | SSLR authorized API / signed survey records |
| **GDA (Kalaburagi)** | `unauthorized_pending` | https://kalaburagi.nic.in/ | Written GDA authorization for layout/release check |
| **eCourts Services** | `guided_manual_upload` | https://services.ecourts.gov.in/ | Approved eCourts API access (human review for name false positives) |
| **High Court of Karnataka** | `guided_manual_upload` | https://karnatakajudiciary.kar.nic.in/ | Official court feed / certified PDF upload |
| **India Code / DPAL** | `local_curated_kb` | https://www.indiacode.nic.in/ | Scheduled verified legal editorial sync |
| **LIMBS** | `unauthorized_pending` | https://limbs.gov.in/ | Govt agency written authorization (complementary only) |

> **Hard Prohibitions:** No scraping of restricted portals, no CAPTCHA bypassing, no fake "live" status badges, and no caching of official personal records outside approved retention policies.
