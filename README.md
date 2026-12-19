# 🚨 AI Emergency Response Coordination System

An **AI-powered Emergency Response Coordination System** that enables citizens, dispatchers, responders, and hospitals to collaborate efficiently during emergency situations.

The platform leverages **Google Gemini AI**, **real-time communication**, and **geospatial intelligence** to analyze emergencies, recommend responders, identify suitable hospitals, and coordinate emergency response from a centralized dashboard.

---

# 📌 Problem Statement

Traditional emergency response systems often suffer from:

- Delayed emergency analysis
- Manual responder allocation
- Lack of hospital awareness
- Poor coordination
- Limited real-time monitoring

This project solves these problems through AI-assisted emergency triage, intelligent dispatching, live tracking, and hospital coordination.

---

# ✨ Features

## 🤖 AI Emergency Analysis

- AI-powered emergency severity prediction
- Priority generation (P1, P2, P3)
- Severity score (0–100)
- Confidence estimation
- Emergency condition prediction
- Recommended responder type
- Hospital recommendation
- Estimated response time
- Gemini multimodal support (Text, Image & Voice)
- Automatic fallback to local rule engine

---

## 📚 RAG over Emergency Protocols (ChromaDB)

The AI triage is grounded in a knowledge base of **14 emergency protocols** (cardiac arrest, stroke, burns, gas leak, fire, road accident, snakebite, assault and more) kept in `emergency_response/apps/ai_engine/protocols/`.

```text
Citizen report ──> embed (all-MiniLM-L6-v2) ──> ChromaDB cosine search ──> top-3 protocols
                                                                              │
                         Gemini 2.5 Flash  <── report text + image + voice + protocols
                                │
                                ▼
     severity, priority, responder type, immediate_actions, protocol_sources
```

- **Embeddings:** all-MiniLM-L6-v2 (384-dim) run through ChromaDB's ONNX runtime, so no PyTorch is needed.
- **Vector store:** persistent ChromaDB collection using cosine distance. Indexing uses `upsert`, so re-running it never duplicates documents.
- **Chunking:** one chunk per protocol. They are short, and splitting would separate a protocol's "Immediate actions" from its "Do not" list.
- **Relevance threshold:** matches with cosine distance above 0.75 are dropped, so an unrelated report doesn't get a random protocol.
- **Grounded output:** Gemini must cite the `protocol_id`s it used. Ids that were not actually retrieved are removed, so it can't cite a protocol it was never shown.
- **Works without the LLM:** if Gemini is unavailable, the rule engine still returns the closest protocol's immediate actions. If the vector store is unavailable, triage continues without retrieved context.

Results are saved on each emergency as `immediate_actions` and `protocol_sources`. A semantic search endpoint is also available:

```bash
GET /api/ai/protocols/search/?q=smell of gas in the kitchen
```

> The protocols are general first-aid guidance written for this project and are **not** a substitute for professional medical advice.

---

## 🚑 Smart Emergency Dispatch

- Automatic responder recommendation
- GPS-based responder discovery
- Haversine distance calculation
- Availability-aware dispatch
- Multiple responder unit support

---

## 🏥 Hospital Recommendation

- Nearby hospital discovery
- Bed availability monitoring
- ICU capacity awareness
- Distance estimation
- AI-assisted hospital recommendation

---

## 📍 Real-Time Coordination

- Live emergency updates
- Real-time responder tracking
- Emergency timeline
- WebSocket communication
- Dispatcher command center

---

## 🔐 Authentication & Role Management

Role-based authentication (JWT access + refresh tokens, with refresh-token rotation and blacklisting) for:

- 👤 Citizen
- 🎛️ Dispatcher
- 🚑 Responder
- 🏥 Hospital Staff
- 👨‍💼 Administrator

---

# 🏗️ System Workflow

```text
Citizen Reports Emergency
            │
            ▼
AI Emergency Analysis
            │
            ▼
Dispatcher Dashboard
            │
            ▼
Nearest Responder Recommendation
            │
            ▼
Hospital Recommendation
            │
            ▼
Responder Assigned
            │
            ▼
Real-Time Tracking
            │
            ▼
Hospital Notification
            │
            ▼
Emergency Resolved
```

---

# 📷 Screenshots

> Add your screenshots inside a folder named **screenshots**.

### Landing Page

<img width="1862" height="820" alt="Screenshot 2026-07-18 120419" src="https://github.com/user-attachments/assets/2dcd059e-b906-49c0-a623-dfc92df3b914" />
<img width="1891" height="958" alt="Screenshot 2026-07-18 120434" src="https://github.com/user-attachments/assets/c84b5eba-6bee-4985-bb5a-40afae0945c2" />

### Citizen Dashboard

<img width="1835" height="681" alt="Screenshot 2026-07-18 122951" src="https://github.com/user-attachments/assets/264eefbe-3595-449f-9841-f3168e33fe88" />


### Dispatcher Dashboard

<img width="1831" height="910" alt="Screenshot 2026-07-18 123033" src="https://github.com/user-attachments/assets/a5b14c48-bc6c-4a82-84da-6d8f96c4ee66" />



### Emergency AI Analysis



### Analytics Dashboard

<img width="1826" height="907" alt="Screenshot 2026-07-18 124235" src="https://github.com/user-attachments/assets/5857d734-da47-4eb4-b003-255e58994801" />

<img width="1823" height="912" alt="Screenshot 2026-07-18 124300" src="https://github.com/user-attachments/assets/0fb88f54-c5c4-48d3-a9a4-857e23aa2575" />


### Live Emergency Map

<img width="1831" height="908" alt="Screenshot 2026-07-18 124525" src="https://github.com/user-attachments/assets/5785913f-ddcc-4db3-8270-b89ddba27624" />


---

# 🛠️ Tech Stack

## Frontend

- Next.js 15
- React 19
- TypeScript
- Tailwind CSS
- shadcn/ui
- TanStack Query
- Recharts
- Leaflet Maps

## Backend

- Django
- Django REST Framework
- Django Channels
- JWT Authentication

## AI

- Google Gemini API (gemini-2.5-flash, multimodal)
- RAG: ChromaDB vector store + all-MiniLM-L6-v2 embeddings
- Rule-Based Emergency Classification (fallback)

## Database

- SQLite
- PostgreSQL

## Real-Time

- WebSockets
- ASGI
- Uvicorn

## DevOps

- Docker
- Docker Compose

---

# 📂 Project Structure

```text
AI-Emergency-Response-System
│
├── backend/
│   ├── apps/
│   ├── config/
│   ├── requirements.txt
│   └── manage.py
│
├── frontend/
│   ├── app/
│   ├── components/
│   ├── hooks/
│   ├── services/
│   ├── types/
│   └── public/
│
├── docker-compose.yml
├── README.md
└── .env.example
```

---

# 🚀 Installation

## Clone Repository

```bash
git clone https://github.com/shiwanibanjare6/ai-emergency-response-system.git

cd ai-emergency-response-system
```

---

## Backend Setup

Create virtual environment

```bash
python -m venv .venv
```

Activate

Windows

```bash
.venv\Scripts\activate
```

Linux / macOS

```bash
source .venv/bin/activate
```

Install dependencies

```bash
pip install -r requirements.txt
```

---

## Environment Variables

Create a `.env` file.

```env
DJANGO_SECRET_KEY=your-secret-key

DJANGO_DEBUG=True

DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

USE_SQLITE=True

GEMINI_API_KEY=your_gemini_api_key
```

---

## Database

```bash
python manage.py migrate
```

(Optional)

```bash
python manage.py seed_data
```

---

## Build the protocol index (RAG)

```bash
python manage.py build_protocol_index --query "smell of gas in the kitchen"
```

The first run downloads the embedding model (~80 MB). If you skip this step, the index is built automatically on the first triage request.

## Run Backend

```bash
python manage.py runserver
```

or

```bash
uvicorn config.asgi:application --reload
```

Backend

```
http://127.0.0.1:8000
```

---

## Frontend

```bash
cd frontend

npm install

npm run dev
```

Frontend

```
http://localhost:3000
```

---

# 👥 Demo Accounts

| Username | Password | Role |
|------------|------------|------------|
| citizen1 | password123 | Citizen |
| dispatcher1 | password123 | Dispatcher |
| responder_unit1 | password123 | Ambulance |
| responder_unit2 | password123 | Police |
| responder_unit3 | password123 | Fire |
| hospital_staff1 | password123 | Hospital |

---

# 📊 Major Modules

- Citizen Portal
- Dispatcher Dashboard
- AI Emergency Analysis
- Analytics Dashboard
- Emergency Timeline
- Hospital Dashboard
- Responder Dashboard
- Live Map Tracking
- Notification System

---

# 🔥 Key Highlights

- AI-powered emergency severity prediction
- RAG-grounded first-response guidance with cited protocols
- Multimodal emergency analysis
- Intelligent responder recommendation
- Hospital recommendation engine
- Real-time dashboards
- Live location tracking
- Secure JWT authentication
- WebSocket communication
- Responsive UI
- Modern dashboard interface

---

# 🐳 Docker

Run the complete application.

```bash
docker-compose up --build
```

---

# 🧪 Tests

```bash
cd emergency_response
USE_SQLITE=True python manage.py test
```

The RAG tests use an in-memory ChromaDB client and a small deterministic embedding, so they run offline.

---

# 🚀 Future Enhancements

- Mobile Application
- Traffic-aware Routing
- Drone-assisted Emergency Response
- Emergency Heatmaps
- Predictive Emergency Analytics
- GIS Integration
- Federated AI Models
- Offline Emergency Reporting

---

# 👩‍💻 Author

**Shiwani Banjare**


International Institute of Information Technology, Naya Raipur

---

## ⭐ If you found this project useful, consider giving it a star.

testing webhook 6 august

