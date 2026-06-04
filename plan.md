# Puzzle Tutor Engine — v1 Plan

## Context

You're building a **chess puzzle tutor** on top of `python-chess` (1.11.2, already installed; Python 3.14). The
goal of this first iteration is a deterministic **tutor engine** that reads a Lichess puzzle, reconstructs the
position and solution line, and produces a rich, **human-style structured analysis** of the starting position and of
what changes after each move. The analysis is serialized to **JSON** so that a later iteration can hand it to an LLM
to coach a player and give graduated hints.

The current `src/` holds only two scratch files (`tactics.py` empty, `scratch.py` experiments with `attackers()` /
`is_check()`); this is effectively greenfield.

**Decisions locked in during planning:**

1. **Output:** typed `@dataclass` objects computed by the engine, serialized to JSON now (`to_dict()`); a prose
   `.render()` layer is deferred to a later iteration.
2. **Evaluation:** pure `python-chess` heuristics for v1. No Stockfish — but isolate evaluation behind a seam so
   Stockfish can be added later (notably to explain a user's *wrong* move).
3. **v1 scope (all four):** Puzzle loader (CSV), Position analyzer, Per-move delta, Graduated hint generator.
   The **LLM prompt wrapper is the next iteration** — but the JSON is designed to be LLM-ready.
4. **Lichess convention handled:** the FEN is the position *before* `Moves[0]`. The loader auto-applies `Moves[0]`
   (opponent setup move) to reach the real puzzle start; all analysis is framed from the **solver's** perspective.
   Solver plays `Moves[1], Moves[3], …`; opponent replies are `Moves[2], Moves[4], …`.
5. **Motifs are theme-guided.** Use the CSV `Themes` as ground-truth labels. The engine's job is to detect that a
   position/move *realizes* a theme and emit the **structured facts** (the "evidence") for it — NOT to write prose.
   The element breakdown / "why it works" narrative is the LLM's job later.
6. Rename the analyzed-position concept from "Situation" → **`Position`**.
7. Start with **simple, low-rated puzzles** and a **small starter motif set**: `hangingPiece`, `fork`, `pin`,
   `backRankMate`, `mateInN`. Registry is extensible for more themes later.

## Proposed layout

- [ ] Create package skeleton (`src/puzzle_tutor/` + `tests/` dirs, `__init__.py`, empty module files, `requirements.txt`)

```
src/
  puzzle_tutor/
    __init__.py        # public exports
    puzzle.py          # Puzzle dataclass + Lichess CSV loader
    pieces.py          # small shared value objects (PieceRef, value tables, square/uci helpers)
    position.py        # Position analyzer: primitives -> Position dataclass
    motifs.py          # theme-guided evidence extractors + registry
    delta.py           # per-move MoveDelta + line walking
    analysis.py        # PuzzleAnalysis orchestrator (start position + full line)
    hints.py           # graduated hint generator
    serialize.py       # to_dict / JSON helpers (chess types -> primitives)
  scratch.py           # leave as-is
  tactics.py           # leave as-is (or delete later)
tests/
  test_loader.py
  test_position.py
  test_motifs.py
  data/sample_puzzles.csv   # a few hand-verified simple puzzles (back-rank, fork, hanging)
requirements.txt           # python-chess, pytest
```

## Leveraging python-chess

python-chess does the heavy lifting; our code is mostly a thin **interpretation layer** over its board queries. We do
NOT reimplement move generation, attack maps, check/mate detection, or SAN.

| Engine need | python-chess API we use |
| --- | --- |
| Parse FEN / build position | `chess.Board(fen)` |
| Parse `Moves` column, apply setup move + walk line | `chess.Move.from_uci()`, `board.push()` / `board.push_uci()` |
| Human-readable move text | `board.san(move)`, `board.variation_san(moves)` |
| Whose move (solver perspective) | `board.turn`, `chess.WHITE/BLACK`, `chess.COLOR_NAMES` |
| Check / mate / stalemate | `board.is_check()`, `board.is_checkmate()`, `board.is_stalemate()`, `board.checkers()` |
| "Checks available" without mutating | `board.gives_check(move)` over `board.legal_moves` |
| Captures available | `board.is_capture(move)`, `board.legal_moves` |
| Mate-in-1 scan | push each legal move → `board.is_checkmate()` (pop after) |
| **Attackers / defenders of a square** (core of hanging, fork, SEE-lite) | `board.attackers(color, square)` → `chess.SquareSet`; `board.is_attacked_by(color, square)` |
| What a piece hits (fork target scan) | `board.attacks(square)` ∩ enemy `piece_map()` |
| Pins | `board.pin(color, square)`, `board.is_pinned(color, square)` |
| King safety / back rank | `board.king(color)`, `board.attacks(king_sq)`, `chess.BB_RANK_1/BB_RANK_8`, `chess.square_rank/file` |
| Enumerate / count pieces, material | `board.piece_map()`, `board.piece_at()`, `board.pieces(type, color)`, `chess.popcount` |
| Square geometry / naming | `chess.square_name`, `chess.parse_square`, `chess.SQUARES`, `chess.SquareSet` |
| Legality checks | `board.is_legal(move)`, `board.parse_san()` |
| Future Stockfish seam | `chess.engine.SimpleEngine.popen_uci()` (NOT used in v1, just the seam) |

**Known gap:** python-chess has no full Static Exchange Evaluation. Our SEE-lite in `pieces.py` compares cheapest
attacker value vs. piece value and defender count — the only chess logic we add on top of the library.

## Step 1 — Puzzle loader (`puzzle.py`)

- [ ] `Puzzle` dataclass with raw CSV fields
- [ ] `Puzzle.from_csv_row(row: dict)` factory — parse moves/themes, apply `Moves[0]` (setup move), derive `start_board` and `solver_color`
- [ ] `load_puzzles(path) -> Iterator[Puzzle]` using `csv.DictReader`
- [ ] `tests/data/sample_puzzles.csv` with 3–4 hand-verified simple puzzles (back-rank, fork, hanging-piece)
- [ ] `tests/test_loader.py` — setup move applied, `solver_color` correct, solver/opponent ply classification

## Step 2 — Shared primitives (`pieces.py`)

- [ ] `PieceRef` dataclass — square (name), piece_type, color, value (P=1 N=3 B=3 R=5 Q=9 K=0)
- [ ] `piece_value(piece_type) -> int` helper
- [ ] `attackers_of(board, color, square) -> list[PieceRef]` wrapper around `board.attackers()`
- [ ] SEE-lite: `is_hanging(board, square, color) -> bool` — cheapest attacker < piece value or defender count == 0

## Step 3 — Position analyzer (`position.py`)

- [ ] Supporting dataclasses: `MaterialBalance`, `HangingPiece`, `CheckMove`, `CaptureMove`, `KingSafety`, `Pin`
- [ ] `analyze_position(board, perspective) -> Position` — single entry point computing all primitives:
  - material balance + coarse label
  - hanging pieces (SEE-lite from `pieces.py`)
  - checks available (`board.gives_check`)
  - captures available (winning/even/losing tag)
  - mate-in-1 scan
  - king safety (escape squares, back-rank flag, adjacent attackers)
  - pins (`board.pin` / `board.is_pinned`)
- [ ] `tests/test_position.py` — material label, mate-in-1, hanging detection, king escape squares

## Step 4 — Theme-guided motif evidence (`motifs.py`)

- [ ] `THEME_EXTRACTORS: dict[str, Callable]` registry
- [ ] `ForkEvidence` extractor — forking piece, forked targets (2+), values, defended status, forker safety
- [ ] `HangingPieceEvidence` extractor — piece, attackers, defenders, `capturable_safely`
- [ ] `PinEvidence` extractor — pinned piece, pinner, pinned-to, `pinned_piece_immobile`, value shielded
- [ ] `BackRankEvidence` extractor — king sq, blocking pawns, escape squares, delivering piece, attacker of mating sq
- [ ] `MateEvidence` extractor — mating move, king sq, escape squares, king attackers, n plies to mate
- [ ] `run_motif_extractors(board_before, move, board_after, themes) -> list[Evidence]`
- [ ] `tests/test_motifs.py` — ForkEvidence correct targets; BackRankEvidence zero escapes; evidence on right ply

## Step 5 — Per-move delta (`delta.py`)

- [ ] `MoveDelta` dataclass — `check_given`, `capture`, `material_swing`, `new_hanging`, `new_threats`, `theme_evidence`
- [ ] `MoveAnalysis` dataclass — `ply_index`, `san`, `uci`, `side`, `position_after`, `delta`
- [ ] `walk_line(puzzle) -> list[MoveAnalysis]` — push each move, compute `Position` + `MoveDelta`, collect evidence

## Step 6 — Orchestrator (`analysis.py`)

- [ ] `PuzzleAnalysis` dataclass — `puzzle`, `themes`, `start_position`, `line: list[MoveAnalysis]`
- [ ] `analyze_puzzle(puzzle) -> PuzzleAnalysis` top-level call
- [ ] `__main__` block: `python -m puzzle_tutor.analysis <csv>` prints JSON for each puzzle

## Step 7 — Serialization (`serialize.py`)

- [ ] `chess_type_converter` for `dataclasses.asdict` — moves → uci, squares → names, colors → `"white"/"black"`
- [ ] `to_dict(obj) -> dict` and `to_json(obj) -> str`
- [ ] Golden snapshot test: `to_dict()` output for one known puzzle locked in `test_loader.py`

## Step 8 — Graduated hints (`hints.py`)

- [ ] `Hint` dataclass — `level: int`, `text: str`
- [ ] `generate_hints(analysis: PuzzleAnalysis, max_level: int = 4) -> list[Hint]` — pool of observations ordered L1→L4:
  - L1 Orient: whose move, something forcing exists
  - L2 Target: the loose/vulnerable piece (no move named)
  - L3 Mechanism: motif type ("look for a fork")
  - L4 Almost: the piece to move or target square (never the full move)
- [ ] Solution move SAN/uci never appears in any hint text

## Verification (end-to-end)

- [ ] `python -m puzzle_tutor.analysis tests/data/sample_puzzles.csv` — eyeball JSON output (perspective, material, evidence, deltas)
- [ ] `pytest -q` from repo root passes all tests
- [ ] Spot-check hint list: vague → specific, solution move absent at all levels

## Out of scope (later iterations)

- LLM prompt wrapper / coaching dialogue (JSON is built ready for it).
- Prose `.render()` on the dataclasses.
- Stockfish-backed evaluation and wrong-move explanation (seam only).
- Broader motif library (skewer, discovered attack, deflection, overload, trapped piece, sacrifice…).

