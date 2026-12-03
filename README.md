# CodeMentor AI

**Learn to Code. Think. Debug. Master.**

CodeMentor AI is an AI-powered programming mentor. It does not hand out answers. It gives students **progressive hints**, explains **real** compiler and runtime errors, and recommends what to study next based on how they **actually** performed.

| Layer | Stack |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS v4, Monaco Editor, Axios, React Router, Recharts, Lucide icons, React Hot Toast |
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2, Uvicorn, pydantic-settings |
| AI | Groq API (OpenAI-compatible). Calls are server-side only, and the model is read from `GROQ_MODEL` |
| Database | SQLite via SQLAlchemy ORM |
| Analysis | Pylint, Flake8, `node --check` (plus ESLint if installed), and sandboxed GCC / G++ / javac |
| Execution | Throwaway Docker containers: no network, non-root, memory/CPU/PID limits, read-only root filesystem, timeouts |

---

## Quick start

### 1. Prerequisites
- Python 3.11+ and Node.js 20+
- Docker Desktop / Docker Engine, running. You only need it to *execute* code. Everything else works without it.
- A Groq API key, for the AI mentor

### 2. Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                     # then edit: GROQ_API_KEY, SECRET_KEY
uvicorn app.main:app --reload --port 8000
```
On first start the server creates the SQLite database and seeds **36 practice problems** (19 topics, Easy/Medium/Hard).
API docs: http://localhost:8000/docs

### 3. Sandbox images (for running code)
Pull the images once:
```bash
docker pull python:3.12-slim
docker pull node:22-slim
docker pull gcc:14                 # C and C++
docker pull eclipse-temurin:21-jdk # Java
```
The app checks each language separately. If Docker or an image is missing, that language shows **"Execution unavailable"** and setup instructions. Code is **never** run on the host as a fallback.

### 4. Frontend
```bash
cd frontend
npm install
cp .env.example .env        # VITE_API_BASE_URL=http://localhost:8000/api/v1
npm run dev                 # http://localhost:5173
```

### 5. Tests
```bash
cd backend
pytest                                   # 31 tests; sandbox tests auto-skip if Docker/image is missing
TEST_ALL_LANGUAGES=1 pytest              # also run JS / C / C++ / Java end-to-end (needs all images)
```

---

## The core features

### A. Progressive Hint Intelligence
- **Get Hint** gives level 1, a *gentle nudge*: a concept and a guiding question, with no code.
- **Next Hint** goes to level 2, *guided direction*: it points at the likely problem area and the concept to revisit.
- **Next Hint** again goes to level 3, *detailed guidance*: pseudocode or a partial skeleton with TODOs.
- **Next Hint** is **capped at level 3 on the server**. It can never escalate into a solution.
- **Show Solution** needs an explicit confirmation dialog in the UI *and* `confirm_solution: true` in the API.
- The hint level, earlier hints, the problem, the code and the language are stored per `MentorSession`. Previous hints are sent back so the model builds on them.
- A leak guard: the model reports `contains_full_solution`. In hint mode, a reply that leaks the answer is retried with stricter instructions. If it still leaks, the reply is withheld.

### B. Evidence-Based Debugging (`POST /mentor/debug`)
1. The backend runs static analysis (Pylint/Flake8, `node --check`, or the compiler in the sandbox).
2. If the syntax is OK, it runs the code or the problem's tests in the Docker sandbox.
3. The **actual** diagnostics, with line numbers, plus stdout/stderr and failing-test details go to the model.
4. The model returns structured issues: type, line, explanation, why it happened, fix and prevention tip. Each one has a `source`. Real tool output is labeled **"Actual · compiler/runtime/…"**. The model's own ideas are labeled **"AI suggestion"**.
5. If the AI is unavailable, the real diagnostics are still returned and shown.

### C. Personalized Learning Path
- `TopicProgress` is updated **only by executed submissions**. Submissions saved while the sandbox is offline don't count.
- Mastery = 60% × (distinct problems solved ÷ problems in the topic) + 40% × (accepted ÷ attempts).
- **A topic is complete** when at least half of its problems are solved and mastery is ≥ 60%.
- Recommendations are rule-based and use stored data. Topics are flagged as weak if mastery < 45% or acceptance < 50%. Then come in-progress topics, then the next unstarted topic. Each recommendation includes a concrete unsolved problem.

### D. AI Code Explanation
In the workspace, select some code (or nothing, for the whole file), then open **Explain ▾** and pick one of: what does this line do, explain this function, step by step, time complexity, space complexity, can this be optimized, or beginner-friendly.

### E. Interactive Practice
There are 36 problems. Each has a description, input/output format, constraints, 2 visible sample tests and 2–5 hidden tests. Hidden test inputs and outputs are never sent to the client. Every expected output was generated by a reference solution (`backend/tools/build_seed.py`), so the tests are consistent.

---

## Security notes
- Passwords are hashed with **bcrypt** (12 rounds). JWT access tokens carry a `jti`, and logout revokes it server-side.
- Every user-owned query filters by `user_id`. Another user's submission or session returns 404.
- Sandbox: `--network none`, a non-root uid, `--read-only`, a 32 MB `tmpfs` for `/tmp`, `--cap-drop ALL`, `no-new-privileges`, memory, swap, CPU and PID limits, `nofile`/`fsize` ulimits, a timeout inside the container plus a backstop on the host, a 32 KB output cap that kills the container, and forced `docker rm`.
- Language ids are validated against a fixed allow-list. Images and docker arguments come only from server config. Code and stdin sizes are limited.
- Compilers never run on the host, because `#include "/etc/passwd"` would leak host files into the error messages. C, C++ and Java diagnostics are produced inside the sandbox.
- Expensive endpoints are rate-limited per user (`RATE_LIMIT_AI_PER_MIN`, `RATE_LIMIT_EXEC_PER_MIN`). The limiter is in-memory, so swap it for Redis if you run multiple workers.
- The Groq key exists only in `backend/.env`. The frontend only knows `VITE_API_BASE_URL`.
- If you run the backend itself inside Docker, bind-mount paths refer to the host. Set `SANDBOX_WORKDIR` to a directory that has the same path on the host and in the container.

## AI configuration
| Situation | Behaviour |
|---|---|
| No `GROQ_API_KEY` | `503 AI_NOT_CONFIGURED` with a clear message. The UI shows a banner. No fake answers. |
| Bad key / no model access | `502 AI_AUTH_FAILED` / `AI_PERMISSION_DENIED` / `AI_MODEL_NOT_FOUND` |
| Provider rate limit | `429 AI_RATE_LIMITED` |
| Timeout / network / outage | `504 AI_TIMEOUT`, `503 AI_UNREACHABLE` / `AI_PROVIDER_ERROR` |
| Empty or malformed output | `502 AI_EMPTY_RESPONSE` / `AI_INVALID_RESPONSE` |

Structured output works by forcing a tool call whose JSON schema the backend defines. The result is then validated with Pydantic.

> **Model note:** the default in `.env.example` is `openai/gpt-oss-120b`. Set `GROQ_MODEL` to any model your Groq key can access.

## API (prefix `/api/v1`)
| Area | Endpoints |
|---|---|
| Health | `GET /health` |
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` |
| Mentor | `POST /mentor` (action: chat/hint/next_hint/solution), `POST /mentor/explain`, `POST /mentor/debug`, `GET /mentor/status`, `GET/POST /mentor/sessions`, `GET/DELETE /mentor/sessions/{id}`, `DELETE /mentor/sessions/{id}/messages` |
| Analysis | `POST /analyze` |
| Execution | `POST /run`, `POST /run-tests`, `GET /runtimes` |
| Problems | `GET /problems` (filters: difficulty, topic, language, status, search), `GET /problems/{id}`, `POST /problems` (admin, via `ADMIN_EMAILS`) |
| Learning | `GET /recommendations`, `GET /learning-path`, `GET /learning-path/progress`, `POST /activity` |
| Dashboard | `GET /dashboard`, `GET /analytics?days=` |
| Submissions | `GET /submissions`, `GET /submissions/{id}`, `POST /submissions` |
| Profile | `GET /profile`, `PUT /profile`, `POST /profile/password` |
| Snippets | `GET/POST /snippets`, `PUT/DELETE /snippets/{id}` |

All errors use one shape: `{"error": {"code", "message", "details"}}`.

## Project structure
```
codementor-ai/
├── backend/
│   ├── app/
│   │   ├── main.py              # app factory, CORS, routers, DB init + seeding
│   │   ├── core/                # config, database, security (bcrypt/JWT), errors, rate limiting
│   │   ├── models/              # SQLAlchemy models
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── api/v1/              # auth, profile, problems, execution, submissions, learning, mentor, snippets
│   │   ├── services/            # ai.py, sandbox.py, analysis.py, learning.py
│   │   └── seed/                # problems.json + loader
│   ├── tools/build_seed.py      # regenerates problems.json from reference solutions
│   ├── tests/                   # pytest suite
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── lib/                 # api client + services, auth context, monaco setup, theme, helpers
    │   ├── components/          # design-system primitives, layout, charts, workspace panels
    │   └── pages/               # Landing, Auth, Dashboard, Workspace, Problems, LearningPath, Submissions, Analytics, Profile, Settings
    └── .env.example
```

## Notes and limits
- Coding time is tracked by a heartbeat once a minute. It only counts while the editor tab is visible and you have typed in the last 2 minutes.
- "Format" runs Monaco's real formatter for JavaScript. For other languages it only tidies whitespace, and the toast says so.
- Execution time includes about 0.3 s of container start-up.
