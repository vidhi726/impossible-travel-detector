# 🛡️ Impossible Travel Detector

A UEBA-inspired detection engine that analyzes authentication logs, performs GeoIP lookups (with automatic `ip-api.com` fallback), calculates travel speed between login events, enriches alerts with live threat intelligence (VPN/TOR/Hosting), assigns risk scores, and visualizes results on an interactive SOC-style dashboard.

🌐 **Live Demo:** [https://impossible-travel-detector.vercel.app](https://impossible-travel-detector.vercel.app)

![Severity Distribution](screenshots/dashboard-overview.png)

---

## 🚀 What It Does

Modern attackers often log in from stolen credentials using infrastructure far from the victim's real location. This tool simulates how security platforms like Microsoft Entra ID, Google Workspace, and Okta detect impossible travel:

1. Parses authentication logs (user, timestamp, IP, status)
2. Resolves each IP to a geographic location using local `GeoLite2-City.mmdb` when available, automatically falling back to `ip-api.com` with in-memory caching
3. Calculates the geodesic distance and required travel speed between consecutive logins
4. Flags any login pair exceeding realistic travel speed (commercial aircraft ≈ 900 km/h)
5. Enriches the alert with live threat intelligence — checks if the IP is a known VPN/proxy, TOR exit node, or datacenter/hosting IP via `ip-api.com` (cached per session to stay within free-tier rate limits)
6. Calculates a weighted risk score and assigns a severity level (`INFO`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`)
7. Displays everything on an interactive Flask dashboard with charts, a world travel map, and an analyst triage workflow

---

## 🧱 Architecture

```text
Login Logs (CSV)
│
▼
Log Parser  →  pairs consecutive logins per user
│
▼
GeoIP Lookup  →  GeoLite2-City.mmdb (primary) or ip-api.com (fallback + cache)
│
▼
Distance + Speed Engine  →  geodesic distance, km/h
│
▼
Threat Intelligence  →  VPN / TOR / Hosting check (ip-api.com + cache)
│
▼
Risk Scoring Engine  →  weighted score → severity → recommendation
│
▼
Flask Dashboard  →  SQLite storage, Plotly.js charts, travel map, analyst triage
```

![Architecture Diagram](screenshots/architecture.png)

---

## ✨ Features

- **Out-of-the-box GeoIP resolution** — uses MaxMind `GeoLite2-City.mmdb` if present, otherwise seamlessly falls back to `ip-api.com`
- **In-memory API caching** — minimizes repeated external calls and respects `ip-api.com`'s 45 requests/minute free limit
- **Real travel speed detection** using geodesic distance via GeoPy
- **Live threat intelligence** — checks real VPN/proxy, TOR, and hosting status via `ip-api.com` (no hardcoded IP lists)
- **Weighted risk scoring** combining speed, new country, threat intel, and failed login signals
- **Interactive dashboard** — severity pie chart, risk score bar chart, curved world travel map showing each user's login journey with hover tooltips
- **Filterable alerts table** by user, severity, threat intel type, and open/approved status
- **Analyst triage workflow** — approve legitimate business travel or reopen alerts while preserving an audit trail
- **Duplicate-safe re-analysis** — running analysis multiple times never duplicates alerts or overwrites approvals
- **Deployment-ready** — runs locally with persistent `alerts.db` and on Vercel serverless Python using `/tmp/alerts.db` (auto-initialized on cold start)

![Travel Map](screenshots/travel-map.png)

---

## 🛠️ Tech Stack

| Tool | Purpose |
|---|---|
| Python 3.12 | Core detection logic |
| Flask | Web dashboard and REST API (`/api/alerts`) |
| Pandas | Log parsing and sorting |
| GeoPy | Geodesic distance calculation |
| GeoLite2 (MaxMind) | Optional local IP → geographic location database |
| ip-api.com | Fallback GeoIP lookup and live VPN / TOR / hosting detection |
| SQLite | Alert persistence (`alerts.db` locally, `/tmp/alerts.db` on Vercel) |
| Plotly.js (CDN) | Charts and interactive world map |
| Vercel | Live serverless deployment |

---

## 📦 Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/vidhi726/impossible-travel-detector.git
cd impossible-travel-detector
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
venv\Scripts\activate      # Windows
source venv/bin/activate   # Mac/Linux
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. (Optional) Download the GeoLite2 database

The app works immediately out of the box using the `ip-api.com` fallback. If you prefer offline local GeoIP lookups:

1. Sign up free at [maxmind.com/en/geolite2/signup](https://www.maxmind.com/en/geolite2/signup)
2. Download `GeoLite2-City.mmdb`
3. Place it in the project root folder

### 5. Run the app

```bash
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) and click **▶ Run Analysis**.

---

## ☁️ Deployment (Vercel)

This repository includes `vercel.json` and automatic serverless SQLite handling in `app.py`:

- On Vercel, `DB_FILE` automatically switches to `/tmp/alerts.db` because the deployment filesystem is read-only.
- On cold starts where `/tmp/alerts.db` is empty, the `/` route automatically runs the analysis pipeline against `sample_logs/login_logs.csv` so the dashboard loads populated.
- The unused `plotly` Python package was removed from `requirements.txt` because Plotly.js is loaded from CDN in `templates/index.html`.

> **Security Note:** This public deployment runs strictly on **synthetic sample logs** for demonstration. Real authentication logs contain PII (usernames, IPs, locations) and should only be deployed inside a private network/VPC with proper authentication, persistent storage, and access controls.

---

## 📊 Sample Detection Results

Running the detector on the included `sample_logs/login_logs.csv` (20 records across 8 users → 12 login pairs) flags **10 impossible travel alerts**, including:

![Alerts Table](screenshots/alerts-table.png)

| User | Route | Speed | Threat Intel | Risk Score | Severity |
|---|---|---|---|---|---|
| Aditya | Mumbai, India → Brandenburg an der Havel, Germany | 189,373.8 km/h | VPN / Hosting | 90/100 | CRITICAL |
| Divya | Mumbai, India → Sydney, Australia | 608,911.2 km/h | VPN / Hosting | 80/100 | CRITICAL |
| Aditya | Mumbai, India → Berlin, Germany | 12,593.74 km/h | Hosting | 70/100 | HIGH |
| Arjun | Mumbai, India → Spokane, United States | 752,549.4 km/h | Clean | 70/100 | HIGH |
| Priya | Mumbai, India → Sao Paulo, Brazil | 41,346.24 km/h | Hosting | 70/100 | HIGH |
| John | Ashburn, United States → Lagos, Nigeria | 21,071.66 km/h | Clean | 60/100 | HIGH |

*(Exact cities, threat intel flags, and risk scores may vary slightly over time as live `ip-api.com` intelligence updates.)*

---

## ✅ Analyst Triage Workflow

![Approve Workflow](screenshots/approve-workflow.png)

Every alert starts as **OPEN**. Analysts can:
- Click **✓ Approve** to mark an alert as legitimate business travel
- Keep the record permanently in the database for auditability
- Click **↺ Undo** to reopen if the decision changes
- Filter the table by User, Severity, Threat Intel, or Status at any time

![Triage Workflow](screenshots/whitelist-flow.png)

---

## 📌 Notes

- `GeoLite2-City.mmdb`, `alerts.db`, and `venv/` are excluded from this repo (see `.gitignore`)
- Sample login logs are synthetic data for demonstration purposes only
- `ip-api.com` free tier allows 45 requests/minute; in-memory caching keeps repeat lookups minimal
- On Vercel, `/tmp/alerts.db` is ephemeral — approval changes persist within a warm instance and reset on cold start

---

## 📄 License & Attribution

Licensed under the [MIT License](LICENSE). Original concept and base implementation by Aditya Pitale; updated with GeoIP fallback, API caching, and Vercel serverless deployment support.