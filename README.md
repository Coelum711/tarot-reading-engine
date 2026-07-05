# tarot-reading-engine

A small, persona-agnostic tarot reading engine — built for AI companion /
character projects that want tarot as one of the character's own
activities, not a bolt-on gimmick.

Extracted from a larger personal companion project where it's one of
several deliberately-not-random-rolled activities a character can choose
for themselves.

## Design principles

- **Real randomness, not performed randomness.** The deck is actually
  shuffled (`random.shuffle`) with an independent upright/reversed coin
  flip per card. If your character "picks numbers" from the deck, they're
  picking blind — nothing in this engine lets an LLM know or influence
  what's actually at a position before it's drawn. Asking a model to
  "act like it's drawing cards" without a real shuffle underneath is
  theater, not a reading.

- **LLM-optional.** Only one function ever calls a model —
  `resolve_spread()`, and only when the requested spread name isn't in
  `tarot_spreads.json`. Everything else (loading data, flattening the
  deck, shuffling, drawing) is plain stdlib. No API key required to use
  the core engine at all.

- **No hardcoded persona.** The engine doesn't know or care who's doing
  the reading. `example_reading.py` shows a full 3-stage flow (the
  character decides what they're really asking + which deck + which
  spread → a real draw → an interpretation) with `persona_name` and
  `persona_voice` as plain parameters, and your own `llm_call` function.

- **Real grounding, not free-association.** `card_context()` gives an
  LLM something actual to read off before it interprets a card, instead
  of a bare "upright: X, reversed: Y" line it has to invent imagery for.
  Major arcana get real Rider-Waite-Smith iconography (stable across
  virtually every tradition). Minor arcana are trickier — real decks
  genuinely diverge on how they're illustrated — so each deck declares
  its own `minor_arcana_style`:
  - `"illustrated"` (Rider-Waite-Smith and descendants): every minor
    arcana card depicts a full scene; grounded with a "read it
    narratively" instruction.
  - `"pip"` (Tarot de Marseille and older): the 40 *numbered* minor
    arcana (Ace-Ten) are plain suit-symbol patterns with no scene, so
    they're grounded with traditional number symbolism + the suit's
    element/domain instead — how pip decks are actually read in
    practice. The 16 *court* cards (Page/Knight/Queen/King) are
    illustrated with a human figure in essentially every tradition,
    including pip ones, so they always get the narrative treatment
    regardless of the deck's style — this split matters: an earlier
    version of this logic got it wrong and produced a broken sentence
    for exactly this case (see `CHANGELOG.md` 0.2.0, and the regression
    test in `test_tarot_engine.py`).

## Files

| File | What it is |
|---|---|
| `tarot_engine.py` | The engine: `load_tarot_data`, `flatten_deck`, `shuffle_deck`, `resolve_spread`, `draw`, `card_context`. |
| `tarot_cards.json` | Standard 78-card Rider-Waite-Smith tradition meanings (upright + reversed), major-arcana imagery, and Ace-Ten number symbolism. |
| `tarot_decks.json` | Example deck personalities — voice wrappers around the same card meanings. Replace or extend freely; the engine uses `id`, `name`, `personality`, and `minor_arcana_style`. |
| `tarot_spreads.json` | Standard spread layouts (single card, three-card variants, relationship spread, horseshoe, Celtic Cross). |
| `example_reading.py` | A full worked example wiring the engine into a specific persona. Runnable as-is with a stub `llm_call`. |
| `test_tarot_engine.py` | Stdlib `unittest`, no dependencies — `python3 -m unittest test_tarot_engine.py -v`. |

## Quick use

```python
from tarot_engine import load_tarot_data, flatten_deck, resolve_spread, draw, card_context
from pathlib import Path

data = load_tarot_data(Path("."))
flat_deck = flatten_deck(data["cards"])
deck = data["decks"][0]

# No LLM needed for a basic grounded draw:
_, positions = resolve_spread(data["spreads"], "Three Card — Past, Present, Future")
reading = draw(flat_deck, positions)
for card in reading:
    print(card_context(card, deck, data["cards"]))
```

For the full self-initiated flow (a character deciding their own question,
deck, and spread, then interpreting what came up), see
`example_reading.py::run_reading()`.

## What this is not

Not a tarot app, not a fortune-telling product, not a claim that tarot
predicts anything. It's a small, honest randomness engine plus standard
reference data, meant to give an AI character a genuine, unpredictable
occult-flavored activity rather than an LLM narrating a fake draw.

## License

MIT — see `LICENSE`.
