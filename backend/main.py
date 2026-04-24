"""FastAPI backend for AI Note service."""
from __future__ import annotations
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.models import Note, NoteCreate, GraphData
from backend.storage import drive, index as db
from backend.ai.claude import enrich_note, chat_with_note, auto_title
from backend.graph import knowledge as graph
from backend.inputs.gmail_poller import set_note_callback, gmail_poll_loop

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Note creation pipeline (shared by web input + gmail poller)
# ---------------------------------------------------------------------------

async def create_note_pipeline(content: str, title: str = "", source: str = "web") -> Note:
    """Create a note, enrich it with Claude, store in Drive + SQLite, update graph."""
    note = Note(
        content=content,
        source=source,
        title=title or auto_title(content),
    )

    # Get recent summaries for relationship detection
    recent = db.list_notes(limit=20)

    # Enrich with Claude (blocking but fast enough for MVP)
    enrichment = await asyncio.to_thread(enrich_note, content, recent)

    note.ai_comment = enrichment.get("ai_comment", "")
    note.tags = enrichment.get("tags", [])
    note.entities.concepts = enrichment.get("entities", {}).get("concepts", [])
    note.entities.people = enrichment.get("entities", {}).get("people", [])
    note.entities.references = enrichment.get("entities", {}).get("references", [])
    note.relationships = enrichment.get("relationships", [])

    # Store in Drive
    note_dict = note.model_dump()
    drive_file_id = await asyncio.to_thread(drive.create_note_file, note.id, note_dict)
    note.drive_file_id = drive_file_id

    # Update Drive file with the file ID itself
    note_dict["drive_file_id"] = drive_file_id
    await asyncio.to_thread(drive.update_note_file, drive_file_id, note_dict)

    # Update SQLite index
    db.upsert_note(note_dict)

    # Update in-memory graph
    graph.add_note_to_graph(note_dict)

    log.info("Note created: %s (source=%s)", note.id, source)
    return note


# ---------------------------------------------------------------------------
# App lifecycle
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Init DB
    db.init_db()

    # Sync from Drive on startup (best-effort)
    try:
        log.info("Syncing notes from Drive...")
        files = await asyncio.to_thread(drive.list_note_files)
        all_notes = []
        for f in files:
            if not db.note_exists(f["name"].replace(".json", "")):
                note_data = await asyncio.to_thread(drive.get_note_file, f["id"])
                db.upsert_note(note_data)
                all_notes.append(note_data)
            else:
                # Still need it for graph rebuild
                note_data = await asyncio.to_thread(drive.get_note_file, f["id"])
                all_notes.append(note_data)

        graph_data = graph.rebuild_graph(all_notes)
        log.info("Loaded %d notes from Drive, graph has %d nodes", len(all_notes), len(graph_data["nodes"]))
    except Exception as e:
        log.warning("Drive sync skipped (likely first run or auth needed): %s", e)

    # Register gmail callback and start poller
    from backend.storage.index import mark_gmail_message_imported as _mark
    set_note_callback(create_note_pipeline)
    poller_task = asyncio.create_task(gmail_poll_loop())

    yield

    poller_task.cancel()
    try:
        await poller_task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="AI Note Service", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    message: str

class NoteUpdate(BaseModel):
    title: str = ""
    content: str


@app.post("/notes", status_code=201)
async def create_note(body: NoteCreate):
    note = await create_note_pipeline(body.content, body.title, body.source)
    return {"id": note.id, "title": note.title, "ai_comment": note.ai_comment, "tags": note.tags}


@app.get("/notes")
async def list_notes(limit: int = Query(50, le=200), offset: int = 0):
    return db.list_notes(limit=limit, offset=offset)


@app.get("/notes/{note_id}")
async def get_note(note_id: str):
    rows = db.get_all_ids_with_drive_ids()
    drive_id = next((d for n, d in rows if n == note_id), None)
    if not drive_id:
        raise HTTPException(404, "Note not found")
    note_data = await asyncio.to_thread(drive.get_note_file, drive_id)
    return note_data


@app.patch("/notes/{note_id}")
async def update_note(note_id: str, body: NoteUpdate):
    rows = db.get_all_ids_with_drive_ids()
    drive_id = next((d for n, d in rows if n == note_id), None)
    if not drive_id:
        raise HTTPException(404, "Note not found")

    note_data = await asyncio.to_thread(drive.get_note_file, drive_id)
    note_data["content"] = body.content
    note_data["title"] = body.title or auto_title(body.content)
    note_data["updated_at"] = datetime.utcnow().isoformat()

    # Re-enrich with Claude on updated content
    recent = db.list_notes(limit=20)
    enrichment = await asyncio.to_thread(enrich_note, body.content, recent)
    note_data["ai_comment"] = enrichment.get("ai_comment", "")
    note_data["tags"] = enrichment.get("tags", [])
    note_data["entities"] = enrichment.get("entities", {"concepts": [], "people": [], "references": []})
    note_data["relationships"] = enrichment.get("relationships", [])

    await asyncio.to_thread(drive.update_note_file, drive_id, note_data)
    db.upsert_note(note_data)
    graph.add_note_to_graph(note_data)

    return note_data


@app.post("/notes/{note_id}/chat")
async def chat(note_id: str, body: ChatRequest):
    rows = db.get_all_ids_with_drive_ids()
    drive_id = next((d for n, d in rows if n == note_id), None)
    if not drive_id:
        raise HTTPException(404, "Note not found")

    note_data = await asyncio.to_thread(drive.get_note_file, drive_id)
    dialogue = note_data.get("dialogue", [])

    response = await asyncio.to_thread(
        chat_with_note, note_data["content"], dialogue, body.message
    )

    dialogue.append({"role": "user", "content": body.message, "timestamp": datetime.utcnow().isoformat()})
    dialogue.append({"role": "assistant", "content": response, "timestamp": datetime.utcnow().isoformat()})
    note_data["dialogue"] = dialogue
    note_data["updated_at"] = datetime.utcnow().isoformat()

    await asyncio.to_thread(drive.update_note_file, drive_id, note_data)
    db.upsert_note(note_data)

    return {"response": response, "dialogue": dialogue}


@app.get("/search")
async def search(q: str = Query(..., min_length=1)):
    return db.search_notes(q)


@app.get("/graph")
async def get_graph():
    return graph.serialize_graph()


@app.post("/graph/rebuild")
async def rebuild_graph_endpoint():
    rows = db.get_all_ids_with_drive_ids()
    all_notes = []
    for note_id, drive_id in rows:
        if drive_id:
            note_data = await asyncio.to_thread(drive.get_note_file, drive_id)
            all_notes.append(note_data)
    data = graph.rebuild_graph(all_notes)
    await asyncio.to_thread(drive.save_graph_file, data)
    return {"nodes": len(data["nodes"]), "edges": len(data["edges"])}


@app.post("/gmail/poll")
async def poll_gmail_now():
    from backend.inputs.gmail_poller import poll_once
    from backend.storage.index import mark_gmail_message_imported
    notes = await asyncio.to_thread(poll_once)
    created = []
    for note_data in notes:
        note = await create_note_pipeline(note_data["content"], note_data["title"], "gmail")
        mark_gmail_message_imported(note_data["gmail_message_id"])
        created.append({"id": note.id, "title": note.title})
    return {"imported": len(created), "notes": created}


@app.get("/gmail/debug")
async def gmail_debug():
    from backend.storage.drive import get_gmail_service
    from backend.config import GMAIL_LABEL_NAME
    svc = get_gmail_service()
    labels = svc.users().labels().list(userId="me").execute().get("labels", [])
    label_match = [l for l in labels if l["name"].lower() == GMAIL_LABEL_NAME.lower()]
    if not label_match:
        return {"error": f"Label '{GMAIL_LABEL_NAME}' not found", "all_labels": [l["name"] for l in labels]}
    label_id = label_match[0]["id"]
    # All messages with label (read + unread)
    all_msgs = svc.users().messages().list(userId="me", labelIds=[label_id], maxResults=10).execute()
    unread_msgs = svc.users().messages().list(userId="me", labelIds=[label_id, "UNREAD"], maxResults=10).execute()
    return {
        "label": label_match[0],
        "total_with_label": all_msgs.get("resultSizeEstimate", 0),
        "unread_with_label": unread_msgs.get("resultSizeEstimate", 0),
        "messages": [m["id"] for m in all_msgs.get("messages", [])],
    }


@app.get("/health")
async def health():
    return {"status": "ok"}
