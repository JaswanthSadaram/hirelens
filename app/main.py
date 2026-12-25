import asyncio
import logging
import time
from collections.abc import Awaitable
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from groq import RateLimitError
from pydantic import BaseModel, StringConstraints

from . import analysis
from .rate_limit import check_rate_limit

logger = logging.getLogger('uvicorn.error')

MAX_BODY_BYTES = 128 * 1024
LLM_DEADLINE_SECONDS = 60  # covers all retries
FRONTEND_DIR = Path(__file__).parent.parent / 'frontend' / 'dist'
SECURITY_HEADERS = {
    'Content-Security-Policy': "default-src 'self'; img-src 'self' data:; object-src 'none'; "
                               "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer',
}

# API docs are off: the only client is our own frontend
app = FastAPI(title='HireLens', openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Keep these limits in sync with frontend/src/App.jsx
Content = Annotated[str, StringConstraints(
    strip_whitespace=True, min_length=50, max_length=10_000)]


class Documents(BaseModel):
    resume: Content
    jd: Content


@app.middleware('http')
async def protect(request: Request, call_next):
    # Reject big bodies before they are read into memory; the server enforces Content-Length
    length = request.headers.get('content-length')
    if request.method == 'POST' and length is None:
        response = JSONResponse({'detail': 'Content-Length is required.'}, 411)
    elif length and int(length) > MAX_BODY_BYTES:
        response = JSONResponse({'detail': 'The request is too large.'}, 413)
    else:
        response = await call_next(request)

    response.headers.update(SECURITY_HEADERS)
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    elif request.url.path.startswith('/assets/') and response.status_code == 200:
        # Vite puts a content hash in these file names, so they never change
        response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
    else:
        response.headers['Cache-Control'] = 'no-cache'
    return response


async def run_llm[T](name: str, call: Awaitable[T]) -> T:
    """Await an LLM call, turning failures into safe HTTP errors and logging the outcome."""
    start = time.monotonic()
    outcome = 'cancelled'
    try:
        async with asyncio.timeout(LLM_DEADLINE_SECONDS):
            result = await call
        outcome = 'ok'
        return result
    except RateLimitError:
        outcome = 'provider rate limit'
        raise HTTPException(429, 'Too many requests right now. Please try again in a minute.')
    except TimeoutError:
        outcome = 'timeout'
        raise HTTPException(504, 'This is taking too long. Please try again in a minute.')
    except Exception as e:
        # Log only the error type: provider errors can echo resume text
        outcome = type(e).__name__
        raise HTTPException(502, 'The analysis failed. Please try again.')
    finally:
        logger.info('llm call=%s outcome=%s seconds=%.1f', name, outcome, time.monotonic() - start)


# The limit is checked inside each endpoint, after validation, so rejected input is not counted
@app.post('/api/analyze')
async def analyze(body: Documents, request: Request) -> analysis.FitReport:
    check_rate_limit(request)
    return await run_llm('analyze', analysis.analyze_fit(body.resume, body.jd))


@app.post('/api/prep')
async def prep(body: Documents, request: Request) -> analysis.InterviewPrep:
    check_rate_limit(request)
    return await run_llm('prep', analysis.prepare_interview(body.resume, body.jd))


@app.get('/api/health')
async def health():
    return {'status': 'ok'}


# In development Vite serves the frontend, so the build may not exist
if FRONTEND_DIR.is_dir():
    app.mount('/', StaticFiles(directory=FRONTEND_DIR, html=True))
