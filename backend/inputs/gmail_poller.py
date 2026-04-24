"""Poll Gmail label 'ai-note' and import new messages as notes."""
from __future__ import annotations
import asyncio
import base64
import email
import logging
from datetime import datetime

from backend.config import GMAIL_LABEL_NAME, GMAIL_POLL_INTERVAL
from backend.storage.drive import get_gmail_service
from backend.storage.index import gmail_message_imported, mark_gmail_message_imported

log = logging.getLogger(__name__)

_note_callback = None  # set by main.py at startup


def set_note_callback(callback) -> None:
    """Register the async function to call when a new note is found."""
    global _note_callback
    _note_callback = callback


def _get_or_create_label(svc) -> str:
    labels = svc.users().labels().list(userId="me").execute().get("labels", [])
    for label in labels:
        if label["name"].lower() == GMAIL_LABEL_NAME.lower():
            return label["id"]
    created = (
        svc.users()
        .labels()
        .create(userId="me", body={"name": GMAIL_LABEL_NAME})
        .execute()
    )
    return created["id"]


def _decode_body(payload: dict) -> str:
    """Extract plain text from Gmail message payload."""
    if payload.get("mimeType") == "text/plain":
        data = payload.get("body", {}).get("data", "")
        return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")

    for part in payload.get("parts", []):
        if part.get("mimeType") == "text/plain":
            data = part.get("body", {}).get("data", "")
            return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
        if part.get("mimeType", "").startswith("multipart"):
            result = _decode_body(part)
            if result:
                return result
    return ""


def poll_once() -> list[dict]:
    """Fetch messages with the 'ai-note' label not yet imported. Returns list of {title, content, gmail_message_id}."""
    try:
        svc = get_gmail_service()
        label_id = _get_or_create_label(svc)

        results = (
            svc.users()
            .messages()
            .list(userId="me", labelIds=[label_id], maxResults=50)
            .execute()
        )
        messages = results.get("messages", [])
        notes = []

        for msg_ref in messages:
            if gmail_message_imported(msg_ref["id"]):
                continue

            msg = (
                svc.users()
                .messages()
                .get(userId="me", id=msg_ref["id"], format="full")
                .execute()
            )
            headers = {h["name"]: h["value"] for h in msg["payload"].get("headers", [])}
            subject = headers.get("Subject", "Email note")
            body = _decode_body(msg["payload"])

            notes.append({"title": subject, "content": body or subject, "gmail_message_id": msg_ref["id"]})

        return notes
    except Exception as e:
        log.error("Gmail poll error: %s", e)
        return []


async def gmail_poll_loop() -> None:
    """Background async loop that polls Gmail every GMAIL_POLL_INTERVAL seconds."""
    log.info("Gmail poller started (label=%s, interval=%ds)", GMAIL_LABEL_NAME, GMAIL_POLL_INTERVAL)
    while True:
        await asyncio.sleep(GMAIL_POLL_INTERVAL)
        notes = await asyncio.to_thread(poll_once)
        for note_data in notes:
            if _note_callback:
                await _note_callback(
                    content=note_data["content"],
                    title=note_data["title"],
                    source="gmail",
                )
                mark_gmail_message_imported(note_data["gmail_message_id"])
