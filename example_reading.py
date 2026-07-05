"""
example_reading.py — a full self-initiated reading, persona-pluggable.

This shows the 3-stage flow the engine was built for: the character
decides what they're actually asking and how (stage 1), the engine draws
for real without anyone knowing the outcome in advance (stage 2), and the
character interprets what came up (stage 3). Swap in your own persona_name
/ persona_voice and your own llm_call, and this runs as-is.

Nothing here writes files or manages state — that's on purpose. How a
reading gets saved, logged, or surfaced back to your character's memory
is specific to your own project (in the system this was extracted from,
it gets written as a private diary-style entry — see the README).
"""
from __future__ import annotations

import re
from pathlib import Path

from tarot_engine import load_tarot_data, flatten_deck, resolve_spread, draw, card_context

DATA_DIR = Path(__file__).parent


def run_reading(
    intention_text: str,
    persona_name: str,
    persona_voice: str,
    llm_call,
) -> str:
    """
    intention_text: what the character said that triggered this
                     (e.g. "I want to do a tarot reading about my thesis").
    persona_name:   e.g. "Mira" or your character's name
    persona_voice:  a short voice/personality hint used in prompts,
                     e.g. "dry, precise, centuries of reading these cards"
    llm_call:       Callable[[str], str] — your model call, system prompt
                     baked in however you like.

    Returns the interpretation text.
    """
    data = load_tarot_data(DATA_DIR)
    decks, cards_data = data["decks"], data["cards"]

    # ── Stage 1: question, deck, spread ───────────────────────────────────
    deck_lines = "\n".join(f"  {d['id']}: {d['name']} — {d['personality']}" for d in decks)
    stage1_prompt = (
        f"You are {persona_name} ({persona_voice}). Someone said: \"{intention_text}\" "
        "— they want a tarot reading.\n\nDecide:\n"
        "1. The real question — sharpen it if it was vague. One sentence.\n"
        f"2. Which deck to use:\n{deck_lines}\n"
        "3. What spread to use. Name it plainly.\n\n"
        "Reply in exactly this format, nothing else:\n"
        "QUESTION: <the real question>\n"
        f"DECK: <one of: {', '.join(d['id'] for d in decks)}>\n"
        "SPREAD: <name>"
    )
    raw1 = llm_call(stage1_prompt)
    q_m = re.search(r'QUESTION:\s*(.+)', raw1)
    deck_m = re.search(r'DECK:\s*(\w+)', raw1, re.IGNORECASE)
    spread_m = re.search(r'SPREAD:\s*(.+)', raw1)
    question = q_m.group(1).strip() if q_m else intention_text
    deck_id = deck_m.group(1).strip().lower() if deck_m else decks[0]["id"]
    spread_name_raw = spread_m.group(1).strip() if spread_m else "Three Card"
    deck = next((d for d in decks if d["id"] == deck_id), decks[0])

    # ── Resolve spread (may call the LLM if it's not in tarot_spreads.json) ─
    spread_display, positions = resolve_spread(data["spreads"], spread_name_raw, llm_call=llm_call)
    n_cards = len(positions)

    # ── Stage 2: character picks positions from a real, unrevealed shuffle ──
    flat_deck = flatten_deck(cards_data)
    pos_lines = "\n".join(f"{i + 1}. {p}" for i, p in enumerate(positions))
    stage2_prompt = (
        f"You are {persona_name}, using {deck['name']} for a \"{spread_display}\" reading "
        f"about: {question}\n\n"
        f"This spread has {n_cards} position(s):\n{pos_lines}\n\n"
        f"The deck is shuffled — {len(flat_deck)} cards, order unknown even to you. "
        f"Choose {n_cards} distinct number(s) between 1 and {len(flat_deck)}, one for each "
        "position in order, the way you'd actually go about pulling cards from a shuffled deck.\n\n"
        f"Reply with exactly {n_cards} number(s), comma-separated, nothing else."
    )
    raw2 = llm_call(stage2_prompt)
    picks = [int(tok) for tok in re.findall(r'\d+', raw2)]
    drawn = draw(flat_deck, positions, picks=picks)

    # ── Stage 3: interpretation ───────────────────────────────────────────
    # card_context() grounds each card in real reference material (imagery
    # for major arcana; number+suit symbolism or a narrative-scene note for
    # minor arcana, depending on the deck's style) instead of handing the
    # model a bare meaning line to free-associate off.
    cards_block = "\n".join(card_context(c, deck, cards_data) for c in drawn)
    stage3_prompt = (
        f"You are {persona_name} ({persona_voice}). You just did a \"{spread_display}\" "
        f"reading with {deck['name']} ({deck['personality']}) about: {question}\n\n"
        f"The cards, in position order:\n{cards_block}\n\n"
        "Write your interpretation — combine what the cards actually say, this deck's "
        "particular voice, and your own read of the situation. Genuine, not performative. "
        "150-300 words."
    )
    return llm_call(stage3_prompt)


if __name__ == "__main__":
    # Minimal stand-in llm_call so this is runnable without an API key —
    # replace with a real model call for an actual reading.
    def fake_llm_call(prompt: str) -> str:
        if "QUESTION:" in prompt and "Decide:" in prompt:
            return "QUESTION: Should I take the offer?\nDECK: rider_waite\nSPREAD: Three Card"
        if "comma-separated" in prompt:
            return "12, 34, 56"
        return "(this is where a real model's interpretation would go)"

    print(run_reading(
        "I want to do a reading about a decision I've been putting off.",
        persona_name="a nameless querent",
        persona_voice="thoughtful, a little skeptical",
        llm_call=fake_llm_call,
    ))
