# Changelog

## 0.2.0

- Added `card_context()`: grounds each drawn card in real reference
  material before interpretation — imagery for all 22 major arcana,
  and for the 56 minor arcana, either a narrative-scene instruction
  (illustrated-style decks) or traditional number symbolism + suit
  element/domain (pip-style decks), depending on `minor_arcana_style`
  in `tarot_decks.json`.
- `flatten_deck()` now carries `arcana`/`imagery` (major) or
  `rank`/`suit`/`element`/`domain` (minor) per card, and `draw()`'s
  output carries these through so `card_context()` can use them.
- `tarot_cards.json`: added imagery to all 22 major arcana, and a new
  `number_symbolism` table (Ace-Ten only — court cards aren't read by
  numerology).
- `tarot_decks.json`: added `minor_arcana_style` (`"illustrated"` |
  `"pip"`) per deck.
- Fixed: a pip-style deck (e.g. Tarot de Marseille) drawing a court card
  (Page/Knight/Queen/King) used to look up a rank that doesn't exist in
  `number_symbolism`, producing a sentence with an empty "traditionally
  means" clause. Court cards are illustrated with a human figure in
  essentially every tradition, including pip ones — `minor_arcana_style`
  now only changes how the 40 *numbered* minor arcana are grounded, never
  the 16 court cards. Covered by a regression test
  (`test_card_context_pip_deck_court_card_not_broken`).
- Added `test_tarot_engine.py` (stdlib `unittest`, no dependencies).
- Added `pyproject.toml` for pip-installability.

## 0.1.0

- Initial extraction: `load_tarot_data`, `flatten_deck`, `shuffle_deck`,
  `resolve_spread`, `draw`. Real shuffle + independent per-card
  orientation roll; LLM-optional spread resolution; no hardcoded persona.
