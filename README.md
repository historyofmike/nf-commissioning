# NF Commissioning Tool

A Normal Framework application for commissioning BACnet systems — verifies points, runs functional tests, and generates PDF reports.

## What it does

| Feature | Description |
|---|---|
| **Point Verification** | Checks every bound point for staleness, range violations, and stuck values |
| **Functional Tests** | Writes a test value to each writable point and confirms the system responds |
| **Live Dashboard** | Embedded NF UI tab showing live pass/fail/warn status per point |
| **PDF Report** | Generates a printable commissioning report with signature blocks |

---

## Installation in NF

### Option A — Install from Git (recommended)

1. Push this folder to a GitHub repo (public or private)
2. In the NF console go to **Applications → + Create**
3. Paste your Git URL and click Install
4. NF will clone the repo, run `npm install`, and register the hooks

### Option B — Manual install via NF API

```bash
# Create the application
curl -X POST http://localhost:8080/api/v2/app \
  -H "Content-Type: application/json" \
  -d '{"name": "nf-commissioning", "runtime": "javascript"}'

# Upload each file
curl -X PUT http://localhost:8080/api/v2/app/nf-commissioning/file/check.js \
  --data-binary @check.js

curl -X PUT http://localhost:8080/api/v2/app/nf-commissioning/file/functional-test.js \
  --data-binary @functional-test.js

curl -X PUT http://localhost:8080/api/v2/app/nf-commissioning/file/package.json \
  --data-binary @package.json

curl -X PUT http://localhost:8080/api/v2/app/nf-commissioning/file/static/index.html \
  --data-binary @static/index.html

# Install npm deps and restart
curl -X POST http://localhost:8080/api/v2/app/nf-commissioning/install-dependencies
curl -X POST http://localhost:8080/api/v2/app/nf-commissioning/restart
```

---

## Configuring hooks

After installation, go to the app in the NF console and configure each hook:

### Point Verification (`check.js`)
- **Bind points**: Select all points you want to commission
- **Run mode**: Manual (on-demand) or Schedule (every 15 min)

### Functional Test (`functional-test.js`)
- **Bind points**: Select writable points (AO, BO, setpoints)
- **Run mode**: Manual only — this writes to your BACnet devices!

---

## Generating a PDF report

After running at least one point check in NF:

```bash
pip install requests reportlab
python3 report.py --nf http://localhost:8080 --site "Building A" --tech "Mike Wilson"
```

Options:
```
--nf        NF base URL (default: http://localhost:8080)
--site      Site/building name
--tech      Commissioning technician name
--user      NF username (if auth is enabled)
--password  NF password
--output    Output PDF filename (default: commissioning_report_<timestamp>.pdf)
```

---

## Point range rules

The following ranges are checked by default (edit `check.js` → `RANGE_RULES` to customize):

| Point Type | Min | Max | Units |
|---|---|---|---|
| Zone Temp | 60 | 85 | °F |
| Supply Air Temp | 40 | 65 | °F |
| Return Air Temp | 60 | 80 | °F |
| Outdoor Air Temp | -20 | 110 | °F |
| CHW Supply Temp | 38 | 50 | °F |
| Duct Pressure | 0 | 3.0 | in. w.c. |
| CO₂ | 350 | 1100 | ppm |
| Humidity | 20 | 80 | %RH |
| Valve / Damper | 0 | 100 | % |

---

## Files

```
nf-commissioning/
├── check.js            — Point verification hook
├── functional-test.js  — Functional test hook  
├── app.json            — App manifest (hooks, UI, config)
├── package.json        — npm dependencies
├── report.py           — PDF report generator (run locally)
└── static/
    └── index.html      — Dashboard UI (embedded in NF console)
```
