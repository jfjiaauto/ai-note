"""Google Drive storage layer — source of truth for all notes."""
from __future__ import annotations
import json
import os
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaInMemoryUpload

from backend.config import (
    GOOGLE_DRIVE_FOLDER_ID,
    GOOGLE_OAUTH_CREDENTIALS_FILE,
    GOOGLE_TOKEN_FILE,
)

SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/gmail.modify",
]

_service = None
_gmail_service = None


def _get_credentials() -> Credentials:
    creds = None
    if os.path.exists(GOOGLE_TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(GOOGLE_TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                GOOGLE_OAUTH_CREDENTIALS_FILE, SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open(GOOGLE_TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
    return creds


def get_drive_service():
    global _service
    if _service is None:
        creds = _get_credentials()
        _service = build("drive", "v3", credentials=creds)
    return _service


def get_gmail_service():
    global _gmail_service
    if _gmail_service is None:
        creds = _get_credentials()
        _gmail_service = build("gmail", "v1", credentials=creds)
    return _gmail_service


def ensure_folder() -> str:
    """Return the Drive folder ID, creating it if needed."""
    if GOOGLE_DRIVE_FOLDER_ID:
        return GOOGLE_DRIVE_FOLDER_ID

    svc = get_drive_service()
    results = (
        svc.files()
        .list(
            q="name='AI Notes' and mimeType='application/vnd.google-apps.folder' and trashed=false",
            fields="files(id)",
        )
        .execute()
    )
    files = results.get("files", [])
    if files:
        return files[0]["id"]

    folder = (
        svc.files()
        .create(
            body={"name": "AI Notes", "mimeType": "application/vnd.google-apps.folder"},
            fields="id",
        )
        .execute()
    )
    return folder["id"]


def create_note_file(note_id: str, data: dict) -> str:
    """Upload note JSON to Drive, return file ID."""
    svc = get_drive_service()
    folder_id = ensure_folder()
    content = json.dumps(data, default=str).encode()
    media = MediaInMemoryUpload(content, mimetype="application/json")
    file_meta = {"name": f"{note_id}.json", "parents": [folder_id]}
    result = svc.files().create(body=file_meta, media_body=media, fields="id").execute()
    return result["id"]


def update_note_file(drive_file_id: str, data: dict) -> None:
    svc = get_drive_service()
    content = json.dumps(data, default=str).encode()
    media = MediaInMemoryUpload(content, mimetype="application/json")
    svc.files().update(fileId=drive_file_id, media_body=media).execute()


def get_note_file(drive_file_id: str) -> dict:
    svc = get_drive_service()
    content = svc.files().get_media(fileId=drive_file_id).execute()
    return json.loads(content)


def list_note_files() -> list[dict]:
    """Return list of {id, name} for all notes in the AI Notes folder."""
    svc = get_drive_service()
    folder_id = ensure_folder()
    results = (
        svc.files()
        .list(
            q=f"'{folder_id}' in parents and name!='graph.json' and trashed=false",
            fields="files(id, name)",
            orderBy="createdTime desc",
            pageSize=1000,
        )
        .execute()
    )
    return results.get("files", [])


def save_graph_file(data: dict) -> None:
    svc = get_drive_service()
    folder_id = ensure_folder()
    content = json.dumps(data).encode()
    media = MediaInMemoryUpload(content, mimetype="application/json")

    results = (
        svc.files()
        .list(
            q=f"name='graph.json' and '{folder_id}' in parents and trashed=false",
            fields="files(id)",
        )
        .execute()
    )
    files = results.get("files", [])
    if files:
        svc.files().update(fileId=files[0]["id"], media_body=media).execute()
    else:
        svc.files().create(
            body={"name": "graph.json", "parents": [folder_id]},
            media_body=media,
            fields="id",
        ).execute()


def load_graph_file() -> Optional[dict]:
    svc = get_drive_service()
    folder_id = ensure_folder()
    results = (
        svc.files()
        .list(
            q=f"name='graph.json' and '{folder_id}' in parents and trashed=false",
            fields="files(id)",
        )
        .execute()
    )
    files = results.get("files", [])
    if not files:
        return None
    content = svc.files().get_media(fileId=files[0]["id"]).execute()
    return json.loads(content)
