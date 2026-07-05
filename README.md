# ClinicFlow AI

ClinicFlow AI is a hackathon-ready blood-test lab prototype combining patient
booking, technician scheduling, and explainable emergency schedule repair.

The prepared demo marks pediatric phlebotomist **Anjali** unavailable tomorrow
from 9 AM to 1 PM. The application finds qualified replacements, changes only
the appointments that must move, and prepares simulated WhatsApp messages for
manager approval.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

The application creates `clinicflow.db` and seeds 20 patients, 6 technicians,
2 chairs, and 30 appointments automatically.

The AI integration is optional. Without a key, the prepared demo sentence is
handled by the offline parser. To enable live parsing:

```powershell
$env:OPENAI_API_KEY = "your-key-set-locally"
$env:OPENAI_MODEL = "gpt-5.4-mini"
streamlit run app.py
```

Never commit the API key or paste it into the application.

## Three-minute judge demo

1. Open **Receptionist dashboard** and show the valid schedule.
2. Open **Patient booking** and book a pediatric blood test.
3. Open **Emergency repair**.
4. Use: `Anjali is sick and unavailable tomorrow from 9 AM to 1 PM.`
5. Generate the repair proposal and explain the before/after metrics.
6. Expand the simulated WhatsApp messages.
7. Approve the proposal and return to the updated dashboard.

Use **About → Reset deterministic demo data** before every rehearsal.

## Test

```powershell
python -m pytest -q
```

Tests cover seed validity, booking capacity, skill constraints, offline parsing,
non-mutating proposal generation, emergency repair, frozen appointments, and
impossible schedules.

## Architecture

- `app.py`: Streamlit patient, receptionist, and emergency workflows
- `clinicflow/db.py`: SQLite schema, seeds, booking, and proposal application
- `clinicflow/scheduler.py`: OR-Tools CP-SAT repair engine and validation
- `clinicflow/ai.py`: optional OpenAI Responses API parsing and offline fallback

All data is synthetic. This prototype does not store medical records, process
payments, or send real messages.
