from __future__ import annotations
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field
import uuid


class Relationship(BaseModel):
    target_id: str
    type: Literal["extends", "contradicts", "references", "inspires"]


class Entities(BaseModel):
    concepts: list[str] = []
    people: list[str] = []
    references: list[str] = []


class DialogueTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class Note(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    content: str
    source: Literal["web", "gmail"] = "web"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    tags: list[str] = []
    entities: Entities = Field(default_factory=Entities)
    relationships: list[Relationship] = []
    ai_comment: str = ""
    dialogue: list[DialogueTurn] = []
    drive_file_id: str = ""


class NoteCreate(BaseModel):
    content: str
    source: Literal["web", "gmail"] = "web"
    title: str = ""


class NoteSummary(BaseModel):
    id: str
    title: str
    tags: list[str]
    created_at: datetime
    ai_comment: str


class GraphData(BaseModel):
    nodes: list[dict]
    edges: list[dict]
