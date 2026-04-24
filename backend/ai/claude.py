"""Claude API integration for note enrichment and dialogue."""
from __future__ import annotations
import json

import anthropic

from backend.config import ANTHROPIC_API_KEY
from backend.ai.prompts import ENRICHMENT_SYSTEM, ENRICHMENT_USER_TEMPLATE, DIALOGUE_SYSTEM

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
MODEL = "claude-sonnet-4-6"


def enrich_note(content: str, recent_summaries: list[dict]) -> dict:
    """
    Call Claude to generate ai_comment, tags, entities, relationships.
    Returns a dict with those keys.
    """
    summaries_text = "\n".join(
        f"- {s['id']}: {s['title']} ({', '.join(s.get('tags', []))})"
        for s in recent_summaries
    ) or "None yet."

    user_msg = ENRICHMENT_USER_TEMPLATE.format(
        content=content,
        recent_summaries=summaries_text,
    )

    response = _client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=[
            {
                "type": "text",
                "text": ENRICHMENT_SYSTEM,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_msg}],
    )

    raw = response.content[0].text.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Best-effort: return minimal structure if JSON is malformed
        return {
            "ai_comment": raw[:500],
            "tags": [],
            "entities": {"concepts": [], "people": [], "references": []},
            "relationships": [],
        }


def chat_with_note(note_content: str, dialogue_history: list[dict], user_message: str) -> str:
    """Socratic dialogue: returns Claude's response string."""
    messages = []
    for turn in dialogue_history:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": user_message})

    response = _client.messages.create(
        model=MODEL,
        max_tokens=512,
        system=[
            {
                "type": "text",
                "text": DIALOGUE_SYSTEM + f"\n\nNote being discussed:\n{note_content}",
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=messages,
    )
    return response.content[0].text.strip()


def auto_title(content: str) -> str:
    """Generate a short title from note content."""
    first_line = content.strip().split("\n")[0]
    return first_line[:80] if len(first_line) <= 80 else first_line[:77] + "..."
