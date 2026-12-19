# AI Emergency Response Coordination System

A full-stack platform that uses **multimodal AI (Gemini 2.5 Flash) with RAG** to triage emergency reports, and connects citizens, dispatchers, responders and hospitals on live dashboards.

A citizen describes an emergency in text, a photo or a voice note. Within seconds, the system:

1. **Triages it with AI**: severity score, P1–P3 priority, likely conditions and the type of responder needed.
2. **Grounds the advice in real protocols**: it finds the matching first-aid or safety protocol in a vector database and gives the caller step-by-step immediate actions, citing the protocol it used.
3. **Recommends who to send**: the nearest available unit of the right type, and the nearest hospital with free beds, with an ETA.
4. **Keeps everyone in sync**: status changes reach every dashboard in real time.

**Tech:** Python · Django REST Framework · Gemini API · ChromaDB (RAG) · PostgreSQL · Socket.IO · Next.js · TypeScript · Docker

---

## Walkthrough

### Landing page

<img width="1862" height="820" alt="Screenshot 2026-07-18 120419" src="https://github.com/user-attachments/assets/2dcd059e-b906-49c0-a623-dfc92df3b914" />
<img width="1891" height="958" alt="Screenshot 2026-07-18 120434" src="https://github.com/user-attachments/assets/c84b5eba-6bee-4985-bb5a-40afae0945c2" />

### Citizen dashboard: report an emergency, track its status

<img width="1835" height="681" alt="Screenshot 2026-07-18 122951" src="https://github.com/user-attachments/assets/264eefbe-3595-449f-9841-f3168e33fe88" />

### Dispatcher dashboard: AI triage, dispatch and hospital suggestions

<img width="1831" height="910" alt="Screenshot 2026-07-18 123033" src="https://github.com/user-attachments/assets/a5b14c48-bc6c-4a82-84da-6d8f96c4ee66" />

### Analytics dashboard: live operational metrics

<img width="1826" height="907" alt="Screenshot 2026-07-18 124235" src="https://github.com/user-attachments/assets/5857d734-da47-4eb4-b003-255e58994801" />

<img width="1823" height="912" alt="Screenshot 2026-07-18 124300" src="https://github.com/user-attachments/assets/0fb88f54-c5c4-48d3-a9a4-857e23aa2575" />

### Live emergency map: incidents and responders on one map

<img width="1831" height="908" alt="Screenshot 2026-07-18 124525" src="https://github.com/user-attachments/assets/5785913f-ddcc-4db3-8270-b89ddba27624" />

---

## How the AI works

```text
 Citizen report: text + photo + voice note
              │
              ▼
 ┌─────────────────────────────┐      ┌──────────────────────────────┐
 │ 1. Retrieve                 │      │ ChromaDB vector store        │
 │ embed the description       │─────>│ 14 emergency protocols       │
 │ (all-MiniLM-L6-v2)          │<─────│ cosine search, top 3,        │
 └─────────────────────────────┘      │ relevance threshold          │
              │                       └──────────────────────────────┘
              ▼
 ┌─────────────────────────────┐
 │ 2. Triage                   │   Gemini 2.5 Flash reads the text, the image
 │ multimodal LLM + protocols  │   and the audio, plus the retrieved protocols,
 │ → structured JSON           │   and must cite the protocol ids it used
 └─────────────────────────────┘
              │
              ▼
 ┌─────────────────────────────┐
 │ 3. Validate                 │   scores clamped, priority checked,
 │                             │   citations not actually retrieved are dropped
 └─────────────────────────────┘
              │
              ▼
 Saved on the emergency, pushed to dashboards over Socket.IO
```

Example of what the triage returns (shape shortened):

```json
{
  "severity": "critical",
  "severity_score": 88,
  "priority": "P1",
  "responder_type": "ambulance",
  "possible_conditions": ["Suspected heart attack"],
  "estimated_response_minutes": 8,
  "immediate_actions": [
    "Call 112 for an ambulance immediately",
    "Help them sit down and rest, knees bent",
    "Loosen tight clothing and keep them calm"
  ],
  "protocol_sources": [{"id": "heart_attack", "title": "Suspected Heart Attack (Chest Pain)"}],
  "analysis_engine": "gemini"
}
```

**Designed to keep working when parts fail:**

| If this fails… | …the system still |
|---|---|
| Gemini API (no key, quota, timeout, invalid JSON) | triages with a local keyword rule engine and still returns the closest protocol's immediate actions |
| Vector store | triages without retrieved context |
| Real-time socket | saves the change; dashboards pick it up on their next refresh |

**RAG design choices**

- **One chunk per protocol.** Protocols are short (150–250 words), and splitting one would separate its "Immediate actions" from its "Do not" list.
- **Relevance threshold.** Matches with cosine distance above 0.75 are dropped, so an unrelated report never gets a random protocol.
- **Idempotent indexing.** `upsert` keyed by protocol file name: re-indexing never duplicates documents, and edited protocols are re-embedded.
- **No PyTorch.** The embedding model runs through ONNX Runtime (built into ChromaDB), which keeps the Docker image small.

The protocols live in [`emergency_response/apps/ai_engine/protocols/`](emergency_response/apps/ai_engine/protocols). They are general first-aid guidance written for this project and are **not** a substitute for professional medical advice.

---

## Dispatch and hospital logic

- **Responders:** available units are ranked by matching unit type first (ambulance / fire / police, as recommended by the triage), then by Haversine distance from the incident.
- **Hospitals:** only hospitals with free beds are considered, ranked by distance, with an ETA estimated at an average 40 km/h.
- **The dispatcher decides.** The system recommends; a human dispatcher assigns.

---

## Architecture

```text
 Next.js 15 (TypeScript)                        Django REST Framework (ASGI, Uvicorn)
 ┌──────────────────────────┐  REST + JWT  ┌───────────────────────────────────────────┐
 │ Citizen / Dispatcher /   │─────────────>│ users        roles, JWT auth              │
 │ Responder / Hospital     │              │ emergencies  reports, assignment, status  │
 │ dashboards               │<─────────────│ ai_engine    Gemini triage, RAG, dispatch │
 │ Leaflet map, Recharts    │  Socket.IO   │ responders   units and live locations     │
 │ TanStack Query, Zustand  │  (JWT-authed)│ hospitals    beds, incoming patients      │
 └──────────────────────────┘              │ realtime     Socket.IO events, analytics  │
                                           └───────────────────────────────────────────┘
                                                │              │              │
                                           PostgreSQL       ChromaDB      Gemini API
```

---

## Engineering highlights

- **Role-based access** for 4 roles (citizen, dispatcher, responder, hospital), enforced with DRF permission classes on every endpoint.
- **JWT auth with refresh-token rotation:** each refresh issues a new refresh token and blacklists the old one, so a stolen refresh token stops working after the next legitimate refresh.
- **Authenticated real-time layer:** the Socket.IO server verifies the JWT on connect, and events are sent to the right rooms.
- **Multimodal input:** image and voice uploads go to Gemini alongside the text; the voice note is transcribed and added to the report's timeline.
- **Tests:** an end-to-end API flow test, plus RAG tests that run offline (in-memory ChromaDB and a test embedding).
- **Docker:** one `docker-compose up` starts PostgreSQL and the API, applies migrations, seeds demo data and builds the protocol index.

---

## Tech stack

| Layer | Technologies |
|---|---|
| AI | Google Gemini 2.5 Flash (multimodal), ChromaDB, all-MiniLM-L6-v2 embeddings, rule-based fallback |
| Backend | Python, Django 5, Django REST Framework, Simple JWT, python-socketio, Uvicorn (ASGI) |
| Database | PostgreSQL (SQLite for local development) |
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, Zustand, Leaflet, Recharts, socket.io-client |
| DevOps | Docker, Docker Compose |

---

## API overview

| Endpoint | Purpose |
|---|---|
| `POST /api/auth/login/`, `POST /api/auth/refresh/` | JWT login and token refresh |
| `POST /api/emergencies/report/` | Citizen reports an emergency (text, image, voice); triggers AI triage |
| `POST /api/ai/emergencies/<id>/analyze/` | Re-run AI triage on an emergency |
| `GET /api/ai/emergencies/<id>/suggest-dispatch/` | Ranked responder recommendations |
| `GET /api/ai/emergencies/<id>/suggest-hospital/` | Hospitals with free beds, distance and ETA |
| `GET /api/ai/protocols/search/?q=…` | Semantic search over the protocol knowledge base |
| `PATCH /api/emergencies/<id>/assign/`, `PATCH /api/emergencies/<id>/status/` | Dispatch and status updates |
| `GET /api/analytics/snapshot/` | Live operational metrics |

---

## Run it locally

**With Docker (quickest):**

```bash
git clone https://github.com/shiwanibanjare6/ai-emergency-response-system.git
cd ai-emergency-response-system
docker-compose up --build          # API on http://localhost:8000

cd frontend && npm install && npm run dev   # app on http://localhost:3000
```

To use real Gemini triage, set `GEMINI_API_KEY` in `docker-compose.yml`. Without it, the rule engine is used.

**Without Docker:**

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cd emergency_response
python manage.py migrate
python manage.py seed_data
python manage.py build_protocol_index --query "smell of gas in the kitchen"
uvicorn config.asgi:application --reload
```

The first `build_protocol_index` run downloads the embedding model (~80 MB).

**Environment variables** (`.env` in `emergency_response/`, or plain environment variables):

| Variable | Example | Notes |
|---|---|---|
| `DJANGO_SECRET_KEY` | `change-me` | required |
| `DJANGO_DEBUG` | `True` | |
| `USE_SQLITE` | `True` | `False` uses the `POSTGRES_*` variables |
| `GEMINI_API_KEY` | `your-key` | optional; without it the rule engine is used |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | in `frontend/.env.local` |

**Demo accounts** (created by `seed_data`, password `password123` for all):

| Role | Username |
|---|---|
| Citizen | `citizen1` |
| Dispatcher | `dispatcher1` |
| Responders (ambulance / police / fire) | `responder_unit1` / `responder_unit2` / `responder_unit3` |
| Hospital staff | `hospital_staff1` |

**Tests:**

```bash
cd emergency_response
USE_SQLITE=True python manage.py test
```

---

## Project structure

```text
ai-emergency-response-system/
├── emergency_response/          Django backend
│   ├── apps/
│   │   ├── ai_engine/           Gemini triage, RAG (rag.py, protocols/), dispatch & hospital suggestions
│   │   ├── emergencies/         reports, assignment, status history
│   │   ├── responders/          units and live locations
│   │   ├── hospitals/           beds, incoming patients
│   │   ├── realtime/            Socket.IO server, broadcasts, analytics
│   │   ├── notifications/
│   │   └── users/               roles, JWT auth
│   └── config/                  settings, URLs, ASGI
├── frontend/                    Next.js app (one dashboard per role)
├── Dockerfile, docker-compose.yml, entrypoint.sh
└── requirements.txt
```

---

## Roadmap

- Public deployment with a read-only demo mode
- Traffic-aware ETAs using a routing API
- Retrieval evaluation set to tune the relevance threshold
- Push / SMS notifications for responders

---

## Author

**Shiwani Banjare**, B.Tech Data Science and Artificial Intelligence, IIIT Naya Raipur · [GitHub](https://github.com/shiwanibanjare6)
