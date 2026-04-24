import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
GOOGLE_DRIVE_FOLDER_ID = os.environ.get("GOOGLE_DRIVE_FOLDER_ID", "")
GOOGLE_OAUTH_CREDENTIALS_FILE = os.environ.get("GOOGLE_OAUTH_CREDENTIALS_FILE", "credentials.json")
GOOGLE_TOKEN_FILE = os.environ.get("GOOGLE_TOKEN_FILE", "token.json")
GMAIL_LABEL_NAME = os.environ.get("GMAIL_LABEL_NAME", "ai-note")
SQLITE_DB_PATH = os.environ.get("SQLITE_DB_PATH", "notes.db")
GMAIL_POLL_INTERVAL = int(os.environ.get("GMAIL_POLL_INTERVAL", "300"))  # seconds
