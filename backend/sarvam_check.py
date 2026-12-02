"""One Sarvam AI chat-completion call, to confirm the API key works.

Run from backend/:  .venv/bin/python sarvam_check.py
Reads SARVAM_API_KEY from backend/.env (or the environment). The key is never printed.
"""
import os
import sys

from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv()
api_key = os.environ.get("SARVAM_API_KEY", "").strip()
if not api_key:
    sys.exit("SARVAM_API_KEY is empty. Paste your key into backend/.env first.")

client = SarvamAI(api_subscription_key=api_key)
response = client.chat.completions(
    model="sarvam-105b-conversations",
    messages=[{"role": "user", "content": "Correct the grammar: 'She have a important meeting tomorrow.'"}],
)
print(response.choices[0].message.content)
