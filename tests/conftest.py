import os

from dotenv import load_dotenv

# Real key from .env for live tests; a dummy lets the offline tests run in CI
load_dotenv()
os.environ.setdefault('GROQ_API_KEY', 'test-key')
