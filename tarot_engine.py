"""
tarot_engine.py — a small, persona-agnostic tarot reading engine.

Built for AI companion / character projects that want a tarot reading as
one of the character's own activities rather than a bolt-on gimmick. The
design choices here came out of exactly that use case:

  - Real randomness. random.shuffle() + an independent coin flip per card
    for upright/reversed. Nobody — including the character doing the
    reading — knows what's at a given position until it's actually drawn.
    An LLM asked to "pick numbers from a shuffled deck" without a real
    shuffle behind it is just performing randomness, not producing it.

  - LLM-optional. Only resolve_spread() ever calls an LLM, and only when
    the requested spread isn't in tarot_spreads.json — everything else
    (loading, flattening, shuffling, grounding) is pure stdlib. Pass no
    llm_call and unrecognised spreads just fall back to a plain
    three-card spread instead of erroring.

  - No hardcoded persona. Nothing in this file assumes who is doing the
    reading, what they sound like, or what they're allowed to ask about.
    See example_reading.py for a full worked example of wiring this into
    a specific character's voice.

  - Real grounding, not free-association. card_context() gives an LLM
    something actual to read off before it interprets a card — real
    Rider-Waite-Smith iconography for the 22 major arcana, and, for the
    56 minor arcana, either a narrative-scene instruction (illustrated
    decks) or traditional number symbolism + suit element/domain (pip
    decks) — without a bare "upright: X, reversed: Y" line, a model has
    nothing to actually picture and just invents imagery, which it isn't
    trained to do accurately for a specific card. See card_context()'s
    docstring for a real domain wrinkle this handles: court cards
    (Page/Knight/Queen/King) are illustrated with a human figure in
    essentially every historical tradition, including "pip"-style ones
    like Tarot de Marseille — it's specifically the 40 numbered cards
    (Ace-Ten) that are drawn as plain suit-symbol patterns with no scene.
    A deck-wide "pip" flag therefore only changes how numbered cards are
    grounded; court cards always get the narrative treatment.

Data files (tarot_cards.json, tarot_decks.json, tarot_spreads.json) ship
alongside this module. tarot_cards.json is standard Rider-Waite-Smith
tradition card meanings, major-arcana imagery, and Ace-Ten number
symbolism; tarot_decks.json is example deck personalities you're meant to
replace or extend; tarot_spreads.json is standard spread layouts.
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Callable, Optional

LLMCall = Callable[[str], str]  # prompt -> response text

COURT_RANKS = frozenset({"Page", "Knight", "Queen", "King"})


def load_tarot_data(data_dir: Path | str) -> dict:
    """Load cards.json, decks.json, and spreads.json from data_dir."""
    data_dir = Path(data_dir)
    return {
        "cards": json.loads((data_dir / "tarot_cards.json").read_text(encoding="utf-8")),
        "decks": json.loads((data_dir / "tarot_decks.json").read_text(encoding="utf-8")).get("decks", []),
        "spreads": json.loads((data_dir / "tarot_spreads.json").read_text(encoding="utf-8")).get("spreads", []),
    }


def flatten_deck(cards_data: dict) -> list[dict]:
    """
    All 78 cards as a flat list. Major arcana carry 'imagery' (real, shared
    iconography, stable across traditions); minor arcana carry
    'rank'/'suit'/'element'/'domain' instead — real decks diverge on minor
    arcana artwork, so no imagery is asserted for them here (see
    card_context(), which uses these fields to ground a drawn card
    appropriately instead of guessing at artwork).
    """
    flat = []
    for c in cards_data.get("major_arcana", []):
        flat.append({
            "name": c["name"], "upright": c["upright"], "reversed": c["reversed"],
            "arcana": "major", "imagery": c.get("imagery", ""),
        })
    for suit_name, suit in cards_data.get("minor_arcana", {}).items():
        for c in suit.get("cards", []):
            flat.append({
                "name": f"{c['rank']} of {suit_name.capitalize()}",
                "upright": c["upright"], "reversed": c["reversed"],
                "arcana": "minor", "rank": c["rank"], "suit": suit_name,
                "element": suit.get("element", ""), "domain": suit.get("domain", ""),
            })
    return flat


def shuffle_deck(flat_deck: list[dict]) -> list[tuple[dict, bool]]:
    """
    Real shuffle + an independent upright/reversed roll per position.
    Returns a list of (card, is_reversed) in shuffled order.
    """
    order = list(flat_deck)
    random.shuffle(order)
    return [(card, random.random() < 0.5) for card in order]


def resolve_spread(
    spreads_data: list[dict],
    spread_name: str,
    llm_call: Optional[LLMCall] = None,
) -> tuple[str, list[str]]:
    """
    Match spread_name against known spreads (case-insensitive, lenient
    substring match on name or id). If nothing matches and llm_call is
    given, ask it to invent a plausible position-by-position structure —
    useful when a character names a spread that isn't pre-loaded but
    clearly has *some* real structure in mind. Falls back to a plain
    three-card spread if there's no match and no llm_call (or the call
    fails / returns nothing usable).

    Returns (resolved_display_name, positions).
    """
    name_lower = spread_name.lower().strip()
    for s in spreads_data:
        if (name_lower in s["name"].lower() or s["name"].lower() in name_lower
                or s.get("id", "") in name_lower):
            return (s["name"], list(s["positions"]))

    if llm_call is not None:
        prompt = (
            f'A tarot spread called "{spread_name}" isn\'t in the standard reference. '
            "Invent a plausible position-by-position structure for it, the way a real "
            "tarot spread would actually be laid out — 1 to 12 positions.\n"
            "Reply with one position per line, format: N. <what this position means>\n"
            "Nothing else."
        )
        try:
            raw = llm_call(prompt)
            positions = []
            for line in raw.splitlines():
                line = line.strip()
                dot = line.find(".")
                if dot > 0 and line[:dot].strip().isdigit():
                    positions.append(line[dot + 1:].strip())
            if positions:
                return (spread_name, positions[:12])
        except Exception:
            pass

    return ("Three Card — Past, Present, Future", ["Past", "Present", "Future"])


def draw(flat_deck: list[dict], positions: list[str], picks: Optional[list[int]] = None) -> list[dict]:
    """
    Shuffle and draw len(positions) cards.

    picks, if given, is a list of 1-indexed positions into the shuffled
    deck (e.g. numbers a character "chose" from a shuffled-but-unrevealed
    deck) — out-of-range or duplicate picks are dropped and padded with
    random distinct draws so the reading always completes. If omitted,
    draws the first len(positions) cards off the top of a fresh shuffle.

    Returns a list of dicts carrying everything needed either for a plain
    read (position/name/orientation/meaning) or for card_context()'s
    richer grounding (arcana/imagery or rank/suit/element/domain,
    depending on the card).
    """
    shuffled = shuffle_deck(flat_deck)
    n = len(positions)

    if picks is None:
        chosen = shuffled[:n]
    else:
        valid = []
        for p in picks:
            if 1 <= p <= len(shuffled) and p not in valid:
                valid.append(p)
        while len(valid) < n:
            candidate = random.randint(1, len(shuffled))
            if candidate not in valid:
                valid.append(candidate)
        chosen = [shuffled[p - 1] for p in valid[:n]]

    result = []
    for i, (card, is_reversed) in enumerate(chosen):
        entry = dict(card)  # carry through arcana/imagery/rank/suit/element/domain
        entry.update({
            "position": positions[i],
            "name": card["name"],
            "orientation": "reversed" if is_reversed else "upright",
            "meaning": card["reversed"] if is_reversed else card["upright"],
        })
        result.append(entry)
    return result


def card_context(entry: dict, deck: dict, cards_data: dict) -> str:
    """
    Ground one drawn card (an entry from draw()) in real reference
    material, instead of handing an LLM a bare meaning line and letting it
    free-associate imagery it wasn't trained to produce accurately for a
    specific card.

    Major arcana get real, shared imagery (stable across traditions).
    Minor arcana branch on the deck's minor_arcana_style, but NOT
    uniformly — court cards (Page/Knight/Queen/King) are illustrated with
    a human figure in essentially every tradition, including "pip" ones
    like Tarot de Marseille; it's specifically the 40 numbered cards
    (Ace-Ten) that are plain suit-symbol patterns with no scene in a pip
    deck. So minor_arcana_style only changes how *numbered* cards are
    grounded — court cards always get the narrative instruction, and
    number_symbolism (Ace-Ten only, by design — court cards aren't read
    by numerology) is only ever consulted for numbered cards. Getting this
    split wrong produces a sentence with an empty "traditionally means"
    clause for any pip-deck court-card draw.
    """
    lines = [f"{entry['position']}: {entry['name']} ({entry['orientation']}) — {entry['meaning']}"]

    if entry.get("arcana") == "major":
        if entry.get("imagery"):
            lines.append(f"  The card shows: {entry['imagery']}.")
    else:
        style = deck.get("minor_arcana_style", "illustrated")
        is_court = entry.get("rank", "") in COURT_RANKS
        if style == "pip" and not is_court:
            number_symbolism = cards_data.get("number_symbolism", {})
            num_meaning = number_symbolism.get(entry.get("rank", ""), "")
            lines.append(
                f"  In {deck['name']}, minor arcana cards have no illustrated scene — "
                f"just {entry.get('rank', '?')} {entry.get('suit', '')} symbols arranged in "
                f"the traditional pattern. Read it by number and suit: "
                f"{entry.get('rank', '?')} traditionally means {num_meaning}; "
                f"{entry.get('suit', '')} is the suit of {entry.get('domain', '')} "
                f"(element: {entry.get('element', '')})."
            )
        elif is_court and style == "pip":
            lines.append(
                f"  Unlike {deck['name']}'s numbered minor arcana, court cards are still "
                f"illustrated with a figure — read it narratively, the way the meaning "
                f"above suggests."
            )
        else:
            lines.append(
                f"  In {deck['name']}, this card is fully illustrated with a scene — "
                f"read it narratively, the way the meaning above suggests."
            )
    return "\n".join(lines)
