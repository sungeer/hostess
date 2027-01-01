import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

dotenv_path = BASE_DIR / '.env'
if dotenv_path.exists():
    load_dotenv(dotenv_path)

BASH_PATH = os.environ.get('BASH_PATH')

LLM_BASE_URL = (os.environ.get('LLM_BASE_URL') or os.environ.get('API_BASE_URL') or '').rstrip('/')
LLM_KEY = os.environ.get('LLM_KEY') or os.environ.get('API_KEY')
LLM_MODEL = os.environ.get('LLM_MODEL') or os.environ.get('MODEL')
