import chess
import pytest
from pathlib import Path

from puzzle_tutor.puzzle import Puzzle, load_puzzles

CSV_PATH = Path(__file__).parent / "data" / "sample_puzzles.csv"


@pytest.fixture(scope="module")
def puzzles() -> list[Puzzle]:
    return list(load_puzzles(CSV_PATH))


def test_loads_all_puzzles(puzzles):
    assert len(puzzles) == 3


def test_puzzle_ids(puzzles):
    ids = [p.puzzle_id for p in puzzles]
    assert ids == ["backrank01", "hanging01", "fork01"]


def test_themes_parsed(puzzles):
    back = puzzles[0]
    assert "backRankMate" in back.themes
    assert "mateIn1" in back.themes

    hanging = puzzles[1]
    assert "hangingPiece" in hanging.themes

    fork = puzzles[2]
    assert "fork" in fork.themes


def test_setup_move_applied(puzzles):
    """start_board reflects the position AFTER Moves[0]."""
    back = puzzles[0]
    # backrank01: FEN has black king on g8; after g8h8 it's on h8
    assert back.start_board.king(chess.BLACK) == chess.H8


def test_solver_color(puzzles):
    # All three puzzles: FEN has black to move, so after Moves[0] it's white's turn
    for p in puzzles:
        assert p.solver_color == chess.WHITE


def test_solver_moves_indices(puzzles):
    back = puzzles[0]
    # Moves = [g8h8, a1a8]; solver move is Moves[1]
    assert back.solver_moves == ["a1a8"]
    assert back.opponent_moves == []


def test_solver_opponent_interleaving(puzzles):
    fork = puzzles[2]
    # Moves = [e8d7, c4b6, d7e8, b6a8]
    assert fork.solver_moves == ["c4b6", "b6a8"]
    assert fork.opponent_moves == ["d7e8"]


def test_hanging_puzzle_has_reply(puzzles):
    hanging = puzzles[1]
    # Moves = [e8e7, d1d5, e7f6]
    assert hanging.solver_moves == ["d1d5"]
    assert hanging.opponent_moves == ["e7f6"]


def test_start_board_is_independent_copy(puzzles):
    """Mutating start_board must not affect other puzzles."""
    p = puzzles[0]
    original_fen = p.start_board.fen()
    p.start_board.push(chess.Move.from_uci(p.solver_moves[0]))
    assert p.start_board.fen() != original_fen
    # Other puzzles unaffected
    assert puzzles[1].start_board.fen() != original_fen
