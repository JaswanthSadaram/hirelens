# HireLens

Compare a resume with a job description and get an explained fit score, skill gaps, and interview prep.

**Stack:** React, FastAPI, LangChain, Groq (gpt-oss-120b), Docker, Caddy, GitHub Actions

## Features

- **Explained score:** separate points for must-have skills, experience and nice-to-have skills, plus strengths, risks and missing skills
- **Interview prep:** resume bullets reworded for the job, and likely interview questions
- **Private file reading:** PDF and TXT files are read in the browser and never uploaded; only the text is sent
- **Abuse protection:** per-user rate limits, input and body size limits, a deadline on every LLM call

## How it works

```
Browser ──HTTPS──> Caddy ──> FastAPI ──> Groq
(reads PDFs)       (TLS)     (serves the React build and /api)
```

| Path | Purpose |
|---|---|
| `app/main.py` | HTTP layer: validation, security headers, error handling |
| `app/analysis.py` | Prompts, output schemas and scoring |
| `app/rate_limit.py` | Per-user limits |
| `frontend/src/` | React app |
| `tests/` | Offline API tests, and live checks of the model's quality |

## Run locally

Needs Python 3.14 and Node 24. Copy `.env.example` to `.env` and add your [Groq API key](https://console.groq.com/keys).

```
python -m venv venv
venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

In a second terminal:

```
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173.

## Test

```
pytest            # offline, LLM stubbed
pytest -m live    # calls the real model and uses quota
```

## Deploy

On a server with Docker and ports 80 and 443 open:

1. Point your domain's DNS at the server.
2. Create `.env` with `GROQ_API_KEY` and `DOMAIN`.
3. Run `docker compose up -d --build`.

Caddy obtains and renews the HTTPS certificate. To try the same setup on your own machine, leave `DOMAIN=localhost` and accept the browser's certificate warning.

## Known limits

- Rate limits are kept in memory, so the app runs as one process and restarting it resets them.
- Users are identified by IP address, so people on the same network share a limit.
- Scanned PDFs contain no text and must be pasted instead.
- Scores come from an LLM and can vary slightly between runs. They should not be the only basis for a hiring decision.
