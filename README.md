# Lang Practice

An AI-powered English learning platform where learners don't just read lessons — they get **real-time pronunciation feedback**, **per-word scoring**, and **personalized coaching** from an AI language tutor. Built on a genuine microservice architecture with internal gRPC, JWT authentication, and an async task queue, making it a practical end-to-end playground for distributed system design with AI integration.

---

## Highlights

### AI Pronunciation Practice

- **Record directly in the browser** — tap the mic, read an English phrase, system accepts audio in WebM/WAV/OGG.
- **Speech-to-Text with Whisper** (`faster-whisper`, CPU, quantized int8) — accurately transcribes what the learner said.
- **Per-word pronunciation scoring with Wav2Vec2** (Facebook, `wav2vec2-base`) — compares audio embeddings against the target text, identifies mispronounced words, and assigns a confidence score.
- **Word-level alignment** — knows exactly which second each word appears in the audio file.
- **Natural feedback from an LLM (DeepSeek / OpenAI)** — AI acts as a friendly English teacher, praising or encouraging the learner and giving specific tips on mispronounced words.
- **Async processing with Celery + Redis** — returns a `submission_id` immediately after upload; frontend polls for results without blocking the user.
- **Audio storage on MinIO (S3-compatible)** — every recording is saved and can be replayed.

### Learning Platform

- **Hierarchical content catalog**: Level (A1→C1) → Category (Life, Tech, Work) → Unit → Phrase → Example.
- **Onboarding flow**: pick a level → pick topics → start learning immediately.
- **Progress tracking**: mark units as `in_progress` / `completed`, review active topics.
- **Multiple exercise types**: pronunciation exercise (speak aloud), word-order exercise (arrange words).

### Architecture & System Design

- **API Gateway** validates JWT once and injects an `X-User-Id` header — downstream services never see `SECRET_KEY`.
- **Internal gRPC**: gateway calls auth-service (`VerifyToken`), auth-service calls user-service (`CreateProfile`) right after registration.
- **Single PostgreSQL instance, 4 separate schemas** — domain isolation without running 4 database servers.
- **Celery Worker** handles the heavy AI pipeline (Whisper + Wav2Vec2 + LLM) off the API thread.
- **Monolithic variant** (`lang-practice-mono`) with 100% API compatibility, runs on a 1 GB RAM VPS — ideal for demos and comparing trade-offs against the microservice version.

---

## Screenshots

### Home
After login, users immediately see their current level (top-right badge), a level strip A1→C1 for quick switching, and their active topics with remaining lesson counts. Levels with no content show a dimmed "Coming soon" card instead of disappearing — learners always see the full roadmap.

![Home](docs/images/home.png)

### Lesson Detail
Each unit lists English phrases with Vietnamese translations and two real-world example sentences, all with audio playback. The "Start practicing" button at the bottom launches the AI-scored pronunciation exercise.

![Lesson Detail](docs/images/lession.png)

### Profile
Avatar auto-generated from the first letter of the username, current level displayed at a glance, and one-tap access to change level or topics — no need to redo the full onboarding flow.

![Profile](docs/images/profile.png)

---

## Architecture

```
Browser (React + Vite)
    │
    ▼
lang-practice-gateway  :8000   ← single entry point, JWT verified via gRPC
    │
    ├── /auth/*     ──► auth-service     :8001  gRPC :50051
    │                        └── gRPC CreateProfile ──► user-service
    ├── /users/*    ──► user-service     :8002  gRPC :50052
    ├── /catalog/*  ──► catalog-service  :8003
    ├── /progress/* ──► progress-service :8004
    └── /audio/*    ──► audio-service    :8005
                             │
                             ├── MinIO  (object storage — audio files)
                             ├── Redis  (Celery broker)
                             └── Celery Worker
                                      ├── Whisper    (speech-to-text, CPU int8)
                                      ├── Wav2Vec2   (pronunciation scoring)
                                      └── LLM        (DeepSeek / OpenAI — AI feedback)

PostgreSQL (1 instance, schemas: auth | profile | catalog | progress | audio)
```

### AI Audio Pipeline

```
POST /audio/submissions  (upload file + target_text)
    │
    ▼
Upload to MinIO ──► create AudioSubmission (status: pending) ──► Celery.delay()
    │
    ▼  (async, Celery worker)
VAD — detect speech regions
    │
    ▼
Whisper — speech-to-text + word timestamps
    │
    ▼
Wav2Vec2 — per-word pronunciation score, detect mispronounced words
    │
    ▼
LLM (DeepSeek / OpenAI) — generate personalized feedback
    │
    ▼
Save AudioResult (transcript, score, mispronounced[], feedback_text, word_alignments[])

GET /audio/submissions/:id  ← frontend polls for result
```

---

## Repositories

| Repo | Role |
|------|------|
| `lang-practice-proto` | Shared gRPC contracts between services |
| `lang-practice-gateway` | API Gateway — JWT auth, routing, single entry point |
| `lang-practice-auth` | Register, login, JWT issuance |
| `lang-practice-user` | User profiles, onboarding |
| `lang-practice-catalog` | Learning content: levels, categories, units, phrases, examples |
| `lang-practice-progress` | Progress tracking: selected categories, unit status |
| `lang-practice-audio` | AI audio service: Whisper + Wav2Vec2 + LLM feedback |
| `lang-practice-infra` | Docker Compose, DB init, infrastructure config |
| `lang-practice-web` | React 19 frontend — recording UI, AI feedback display |

---

## Frontend (lang-practice-web)

**Tech stack:** React 19 + Vite + TypeScript + TanStack Query + Zustand

### Run locally

```bash
cd lang-practice-web
npm install        # first time only
npm run dev        # http://localhost:5173
```

> Frontend calls the API through the gateway at `http://localhost:8000` — backend must be running.

### Production build

```bash
npm run build      # outputs to dist/
npm run preview    # preview build at http://localhost:4173
```

---

## Onboarding Flow

```
Register → Login
  │
  ▼
POST /users/me/level              ← pick level (A1→C1)
  │
  ▼
POST /progress/categories         ← pick topics (Life, Tech, Work)
  │
  ▼
PATCH /users/me/onboarding-complete
  │
  ▼
GET /catalog/units?level_id=&category_id=   ← lesson list
  │
  ▼
Practice: read aloud → AI scores pronunciation → receive feedback
```

---

## Local Setup

### Requirements

- Docker Desktop

### Clone all repos into one directory

```bash
mkdir lang-practice && cd lang-practice

git clone https://github.com/you/lang-practice-proto
git clone https://github.com/you/lang-practice-gateway
git clone https://github.com/you/lang-practice-auth
git clone https://github.com/you/lang-practice-user
git clone https://github.com/you/lang-practice-catalog
git clone https://github.com/you/lang-practice-progress
git clone https://github.com/you/lang-practice-audio
git clone https://github.com/you/lang-practice-infra
git clone https://github.com/you/lang-practice-web
```

### Create .env

```bash
cp lang-practice-infra/.env.example lang-practice-infra/.env
# Fill in SECRET_KEY, DEEPSEEK_API_KEY (or OPENAI_API_KEY)
```

### Start

```bash
# First time: start full stack → migrate → seed data
make init

# Or step by step
make start   # build + start each service in order, stops on failure
make setup   # migrate all services + seed catalog data
```

> `make start` waits for each service to respond over HTTP before moving to the next.

---

## API

All requests go through the gateway at `http://localhost:8000`.

### Auth (no JWT required)

```
POST /auth/register    Create account
POST /auth/login       Login, returns access_token + refresh_token
POST /auth/refresh     Exchange refresh_token for a new token pair
```

### User (JWT required)

```
GET   /users/me                      Get profile
PATCH /users/me                      Update display_name, bio, avatar_url
PATCH /users/me/level                Set level  { level_id }
PATCH /users/me/onboarding-complete  Complete onboarding
```

### Catalog (JWT required)

```
GET /catalog/levels                               List levels A1→C1
GET /catalog/categories                           List topics
GET /catalog/units?level_id=&category_id=         List lessons
GET /catalog/units/:id                            Lesson detail + phrases + examples
```

### Progress (JWT required)

```
GET  /progress/categories              Selected topics
POST /progress/categories              Select topics  { category_ids: [...] }
GET  /progress/units/:id/progress      Progress for one unit
POST /progress/units/:id/progress      Update progress  { status: in_progress | completed }
```

### Audio — AI Pronunciation Check (JWT required)

```
POST /audio/submissions      Upload audio file + target_text → { submission_id, poll_url }
GET  /audio/submissions/:id  Poll AI result: transcript, score, mispronounced[], feedback_text
```

**Example: pronunciation check**

```bash
TOKEN="<access_token>"

# Upload recording
curl -X POST http://localhost:8000/audio/submissions \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@recording.webm;type=audio/webm" \
  -F "exercise_type=pronunciation" \
  -F "target_id=<phrase_uuid>" \
  -F "target_text=Hello, how are you doing today?"

# Poll for result
curl http://localhost:8000/audio/submissions/<submission_id> \
  -H "Authorization: Bearer $TOKEN"

# Sample response when complete:
# {
#   "status": "completed",
#   "transcript": "hello how are you doing today",
#   "pronunciation_score": 0.82,
#   "mispronounced": [{"word": "doing", "score": 0.45}],
#   "feedback_text": "Great effort! Watch the word 'doing' — try to stretch the /uː/ sound a bit longer.",
#   "word_alignments": [{"word": "hello", "start": 0.12, "end": 0.48}, ...]
# }
```

---

## Ports

| Service | HTTP | gRPC | Exposed |
|---------|------|------|---------|
| gateway | 8000 | — | public |
| auth-service | 8001 | 50051 | internal |
| user-service | 8002 | 50052 | internal |
| catalog-service | 8003 | — | internal |
| progress-service | 8004 | — | internal |
| audio-service | 8005 | — | internal |
| PostgreSQL | 5432 | — | internal |
| MinIO | 9000 | — | internal |
| Redis | 6379 | — | internal |

Only the gateway is exposed externally. All other services communicate within the Docker network.

---

## Make Commands

| Command | Description |
|---------|-------------|
| `make init` | First run: start + migrate + seed |
| `make start` | Build and start each service in order |
| `make setup` | Migrate all services + seed catalog |
| `make down` | Stop stack, keep data |
| `make down-clean` | Stop stack, delete database volumes |
| `make ps` | Show container status |
| `make logs` | Tail logs for all services |
| `make logs-<service>` | Tail logs for one service |
| `make rebuild-<service>` | Rebuild and restart one service |

```bash
make logs-audio-service
make rebuild-gateway
```

---

## Adding New Lessons

No code changes or database migrations needed. Just create a `.txt` file in the right format and re-run the seed script.

### File format

```
1. Phrase text (Vietnamese translation)
① First example sentence.
② Second example sentence.

2. Next phrase (Vietnamese translation)
① First example sentence.
② Second example sentence.
```

Every 2 consecutive phrases are automatically grouped into one unit. A file with 10 phrases produces 5 units.

### Real example (`data/life1.txt`)

```
1. Stick to a routine (Kiên trì giữ một thói quen)
① It is hard but rewarding to stick to a routine of exercising every morning.
② If you want to improve your English, you need to stick to a study routine.

2. Squeeze in a workout (Tranh thủ thời gian để tập thể dục)
① Even on busy days, I try to squeeze in a workout like a quick 20-minute run.
② I usually squeeze in a workout in the evening after finishing all my tasks.
```

### Steps

**1. Create the data file** under `lang-practice-catalog/data/` (or `lang-practice-mono/data/`):

```bash
# Example: add Work lessons at B2 level
touch data/work2.txt
# Write content following the format above
```

**2. Register the file** in `scripts/seed.py`:

```python
FILE_MAP = {
    "life2.txt": ("life", "A2"),
    "life1.txt": ("life", "B1"),
    "tech.txt":  ("tech", "B1"),
    "tech2.txt": ("tech", "B2"),
    "work1.txt": ("work", "B1"),
    "work2.txt": ("work", "B2"),   # ← add this line
}
```

**3. Run seed** (idempotent — already-seeded files are skipped, no duplicates):

```bash
# Microservice
make setup

# Monolithic
docker compose exec app python scripts/seed.py
```

New lessons appear on the UI immediately after seeding — no service restart needed.

---

## Monolithic Variant (`lang-practice-mono`)

A lightweight version replacing 10+ containers with **1 FastAPI app + PostgreSQL**, 100% API compatible — ideal for demos on a $6/month VPS (1 GB RAM, ~440 MB used).

> See details: [`lang-practice-mono/README.md`](lang-practice-mono/README.md)

| | Microservice | Monolithic |
|---|---|---|
| Containers | 10+ | 2 (app + db) |
| Minimum RAM | ~4 GB | ~440 MB |
| AI audio service | Separate Celery Worker | Not yet integrated (coming soon) |
| gRPC | gateway → auth, auth → user | None — direct function calls |
