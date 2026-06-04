from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

import chess


@dataclass
class Puzzle:
    puzzle_id: str
    fen: str                          # FEN before Moves[0] (as stored in Lichess CSV)
    moves: list[str]                  # all moves in UCI, Moves[0] is the setup move
    rating: int
    themes: list[str]
    start_board: chess.Board = field(repr=False)  # position after setup move (solver to move)
    solver_color: chess.Color = field(repr=False)

    @classmethod
    def from_csv_row(cls, row: dict) -> "Puzzle":
        fen = row["FEN"]
        moves = row["Moves"].split()
        rating = int(row["Rating"])
        themes = row["Themes"].split()

        # Apply Moves[0] (opponent's last move that sets up the puzzle)
        board = chess.Board(fen)
        board.push(chess.Move.from_uci(moves[0]))

        return cls(
            puzzle_id=row["PuzzleId"],
            fen=fen,
            moves=moves,
            rating=rating,
            themes=themes,
            start_board=board,
            solver_color=board.turn,
        )

    @property
    def solver_moves(self) -> list[str]:
        """UCI strings for the solver's plies: Moves[1], Moves[3], …"""
        return self.moves[1::2]

    @property
    def opponent_moves(self) -> list[str]:
        """UCI strings for the opponent's reply plies: Moves[2], Moves[4], …"""
        return self.moves[2::2]


def load_puzzles(path: str | Path) -> Iterator[Puzzle]:
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            yield Puzzle.from_csv_row(row)
