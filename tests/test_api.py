"""API tests with the LLM stubbed: fast, free and offline."""
import asyncio
import time

import httpx
import pytest
from fastapi.testclient import TestClient
from groq import RateLimitError

from app import analysis, main, rate_limit

DOCS = {'resume': 'r' * 60, 'jd': 'j' * 60}
REPORT = analysis.FitReport(
    mustHaveScore=40, experienceScore=20, niceToHaveScore=5, missingMustHaveSkills=[],
    missingNiceToHaveSkills=[], strengths=['a'], risks=['b'])


def stub(monkeypatch, result, name='analyze_fit'):
    async def fake(resume, jd):
        if isinstance(result, Exception):
            raise result
        return result
    monkeypatch.setattr(analysis, name, fake)


@pytest.fixture
def client(monkeypatch):
    rate_limit._history.clear()
    stub(monkeypatch, REPORT)
    return TestClient(main.app)


def test_analyze_returns_computed_score_and_verdict(client):
    res = client.post('/api/analyze', json=DOCS)
    assert res.status_code == 200
    assert res.json()['matchScore'] == 65
    assert res.json()['verdict'] == 'possible'


@pytest.mark.parametrize('must, verdict', [(35, 'strong'), (34, 'possible'), (10, 'possible'), (9, 'weak')])
def test_verdict_boundaries(must, verdict):
    report = REPORT.model_copy(update={'mustHaveScore': must, 'experienceScore': 25, 'niceToHaveScore': 15})
    assert report.verdict == verdict


def test_prep(client, monkeypatch):
    stub(monkeypatch, analysis.InterviewPrep(tailoredBullets=['x'], interviewQuestions=['y']), 'prepare_interview')
    assert client.post('/api/prep', json=DOCS).json() == {'tailoredBullets': ['x'], 'interviewQuestions': ['y']}


@pytest.mark.parametrize('resume', [' ' * 100, 'short', 'a' * 10_001, None])
def test_invalid_input_is_rejected_and_not_counted(client, resume):
    assert client.post('/api/analyze', json={**DOCS, 'resume': resume}).status_code == 422
    assert not rate_limit._history


def test_large_and_unsized_bodies_are_rejected(client):
    assert client.post('/api/analyze', content=b'x' * (main.MAX_BODY_BYTES + 1)).status_code == 413
    assert client.post('/api/analyze', content=iter([b'x'])).status_code == 411


def test_longest_multibyte_input_fits_the_body_limit(client):
    assert client.post('/api/analyze', json={'resume': '履' * 10_000, 'jd': '歴' * 10_000}).status_code == 200


def test_provider_errors_are_mapped_and_not_leaked(client, monkeypatch):
    response = httpx.Response(429, request=httpx.Request('POST', 'http://groq'))
    stub(monkeypatch, RateLimitError('secret', response=response, body=None))
    assert client.post('/api/analyze', json=DOCS).status_code == 429
    stub(monkeypatch, ValueError('secret'))
    res = client.post('/api/analyze', json=DOCS)
    assert res.status_code == 502
    assert 'secret' not in res.text


def test_slow_provider_hits_deadline(client, monkeypatch):
    async def slow(resume, jd):
        await asyncio.sleep(5)
    monkeypatch.setattr(analysis, 'analyze_fit', slow)
    monkeypatch.setattr(main, 'LLM_DEADLINE_SECONDS', 0.05)
    assert client.post('/api/analyze', json=DOCS).status_code == 504


def test_rate_limit_is_per_user_and_expires(client):
    other = TestClient(main.app, client=('2.2.2.2', 1))
    assert [client.post('/api/analyze', json=DOCS).status_code for _ in range(4)] == [200, 200, 200, 429]
    assert 0 < int(client.post('/api/analyze', json=DOCS).headers['retry-after']) <= 60
    assert other.post('/api/analyze', json=DOCS).status_code == 200
    # Move the history back in time instead of waiting
    for key, times in rate_limit._history.items():
        rate_limit._history[key] = [t - 61 for t in times]
    assert client.post('/api/analyze', json=DOCS).status_code == 200


def test_daily_limit(client):
    rate_limit._history['testclient'] = [time.monotonic() - 3600] * 20
    res = client.post('/api/analyze', json=DOCS)
    assert res.status_code == 429
    assert 'tomorrow' in res.json()['detail']


def test_ipv6_users_are_grouped_by_network():
    assert rate_limit._user_key('2001:db8::1') == rate_limit._user_key('2001:db8::ffff')
    assert rate_limit._user_key('2001:db8::1') != rate_limit._user_key('2001:db8:0:1::1')
    assert rate_limit._user_key('::ffff:1.2.3.4') == '1.2.3.4'


def test_health_and_security_headers(client):
    res = client.get('/api/health')
    assert res.json() == {'status': 'ok'}
    assert "frame-ancestors 'none'" in res.headers['content-security-policy']
    assert res.headers['cache-control'] == 'no-store'
