"""Referee-controlled match harness for the Team 05 integration phase.

Member 5 (E) owns this file.  Every game is played by the official referee in
``original/Tablut.py``; the team's ``Player`` only supplies moves.  One row is
recorded per game with the winner, the concrete end reason, rounds, wall-clock
time per side, the slowest move, and referee-reported timeouts, illegal moves
and crashes.

The attacker and defender evaluators can be switched off independently, so the
same harness measures the attack module, the defense module and the plain
search baseline, including both sides of the attack/defense swap.

Run:

    python match.py --matchups eval-vs-plain plain-vs-eval --seconds 10
    python match.py --games 2 --seconds 60
    python match.py --matchups full-vs-full --games 1 --verbose
"""

from __future__ import annotations

import argparse
import csv
from contextlib import redirect_stdout
import io
from pathlib import Path
import sys
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "original"))

from Tablut import Tablut  # noqa: E402
from Team05 import Player  # noqa: E402
from tablut_bot import is_legal_move  # noqa: E402
from tablut_bot import search as search_module  # noqa: E402
from tablut_bot.attack import evaluate_attack  # noqa: E402
from tablut_bot.defense import evaluate_defense  # noqa: E402

_DEPTH = {"last": 0}
_ORIGINAL_ROOT_SEARCH = search_module._root_search


def _recording_root_search(*args, **kwargs):
    result = _ORIGINAL_ROOT_SEARCH(*args, **kwargs)
    depth = args[2] if len(args) > 2 else kwargs.get("depth", 0)
    _DEPTH["last"] = max(_DEPTH["last"], depth)
    return result


search_module._root_search = _recording_root_search

MATCHUPS = {
    "full-vs-full": ("eval", "eval"),
    "plain-vs-plain": ("plain", "plain"),
    "eval-vs-plain": ("eval", "plain"),
    "plain-vs-eval": ("plain", "eval"),
}

FIELD_ORDER = (
    "game",
    "matchup",
    "attacker",
    "defender",
    "winner",
    "reason",
    "attacker_points",
    "defender_points",
    "rounds",
    "plies",
    "attacker_seconds",
    "defender_seconds",
    "attacker_max_move",
    "defender_max_move",
    "attacker_depth",
    "defender_depth",
    "attacker_crashes",
    "defender_crashes",
    "attacker_illegal",
    "defender_illegal",
    "game_seconds",
)


class VariantPlayer(Player):
    """Player with the evaluator of one side optionally switched off."""

    def __init__(self, seconds: float, use_eval: bool) -> None:
        self.TOTAL_SECONDS = float(seconds)
        super().__init__()
        self.use_eval = use_eval

    def play_attacker(self, board):
        return self._play(board, True, evaluate_attack if self.use_eval else None)

    def play_defender(self, board):
        return self._play(board, False, evaluate_defense if self.use_eval else None)


class RecordingPlayer:
    """Wrap a player and record timing and contract violations."""

    def __init__(self, player) -> None:
        self.player = player
        self.moves = 0
        self.seconds = 0.0
        self.max_move = 0.0
        self.max_depth = 0
        self.crashes = 0
        self.illegal = 0

    def play_attacker(self, board):
        return self._call(board, True, self.player.play_attacker)

    def play_defender(self, board):
        return self._call(board, False, self.player.play_defender)

    def _call(self, board, is_attacker, play):
        _DEPTH["last"] = 0
        start = perf_counter()
        try:
            move = play(board)
        except Exception:
            self.crashes += 1
            raise
        elapsed = perf_counter() - start
        self.moves += 1
        self.seconds += elapsed
        self.max_move = max(self.max_move, elapsed)
        self.max_depth = max(self.max_depth, _DEPTH["last"])
        if not is_legal_move(board, is_attacker, move):
            self.illegal += 1
        return move


def _king_on_edge(board) -> bool:
    for row, line in enumerate(board):
        for col, piece in enumerate(line):
            if piece == "K" and (row in (0, len(board) - 1) or col in (0, len(line) - 1)):
                return True
    return False


def _attacker_count(board) -> int:
    return sum(piece == "A" for line in board for piece in line)


def classify_reason(board, winner, log: str) -> str:
    """Map the referee log and final board to one end-reason label."""

    if "exceeded time limit" in log:
        return "timeout"
    if "Illegal move" in log:
        return "illegal_move"
    if "Exception caught" in log:
        return "crash"
    if "Repeated position" in log:
        return "repetition"
    if "cannot move" in log:
        return "no_legal_move"
    if winner == "A":
        return "king_captured"
    if winner == "D":
        if _king_on_edge(board):
            return "king_escaped"
        if _attacker_count(board) < 2:
            return "attackers_reduced"
        return "defender_win"
    return "draw"


def run_game(matchup: str, seconds: float, verbose: bool = False) -> dict:
    attacker_variant, defender_variant = MATCHUPS[matchup]
    game = Tablut()
    attacker = RecordingPlayer(VariantPlayer(seconds, attacker_variant == "eval"))
    defender = RecordingPlayer(VariantPlayer(seconds, defender_variant == "eval"))
    log = io.StringIO()
    start = perf_counter()
    with redirect_stdout(log):
        game.play(attacker, defender)
    total = perf_counter() - start
    text = log.getvalue()
    if verbose:
        sys.stdout.write(text)
    winner = game.winner or "draw"
    return {
        "matchup": matchup,
        "attacker": attacker_variant,
        "defender": defender_variant,
        "winner": winner,
        "reason": classify_reason(game.board, game.winner, text),
        "attacker_points": 1.0 if winner == "A" else 0.5 if winner == "draw" else 0.0,
        "defender_points": 1.0 if winner == "D" else 0.5 if winner == "draw" else 0.0,
        "rounds": attacker.moves,
        "plies": attacker.moves + defender.moves,
        "attacker_seconds": round(attacker.seconds, 2),
        "defender_seconds": round(defender.seconds, 2),
        "attacker_max_move": round(attacker.max_move, 3),
        "defender_max_move": round(defender.max_move, 3),
        "attacker_depth": attacker.max_depth,
        "defender_depth": defender.max_depth,
        "attacker_crashes": attacker.crashes,
        "defender_crashes": defender.crashes,
        "attacker_illegal": attacker.illegal,
        "defender_illegal": defender.illegal,
        "game_seconds": round(total, 2),
    }


def summarize(rows) -> None:
    for name in dict.fromkeys(row["matchup"] for row in rows):
        games = [row for row in rows if row["matchup"] == name]
        wins_a = sum(row["winner"] == "A" for row in games)
        wins_d = sum(row["winner"] == "D" for row in games)
        draws = len(games) - wins_a - wins_d
        points_a = sum(row["attacker_points"] for row in games) / len(games)
        points_d = sum(row["defender_points"] for row in games) / len(games)
        plies = sum(row["plies"] for row in games) / len(games)
        slowest = max(max(row["attacker_max_move"], row["defender_max_move"]) for row in games)
        depth = max(max(row["attacker_depth"], row["defender_depth"]) for row in games)
        crashes = sum(row["attacker_crashes"] + row["defender_crashes"] for row in games)
        illegal = sum(row["attacker_illegal"] + row["defender_illegal"] for row in games)
        print(
            f"{name}: attacker {wins_a} / defender {wins_d} / draw {draws} | "
            f"points A {points_a:.2f} / D {points_d:.2f} | "
            f"avg plies {plies:.1f} | slowest move {slowest:.2f}s | "
            f"max depth {depth} | crashes {crashes} | illegal {illegal}"
        )


def run_batch(matchups, games: int, seconds: float, csv_path, verbose: bool = False):
    if seconds < 10.0:
        print(
            "warning: budgets below 10 s are depth-starved; use them for harness "
            "checks, not strength conclusions"
        )
    rows = []
    for name in matchups:
        for index in range(1, games + 1):
            row = {"game": index, **run_game(name, seconds, verbose)}
            rows.append(row)
            print(
                f"{name} #{index}: {row['winner']} ({row['reason']}) "
                f"rounds={row['rounds']} A={row['attacker_seconds']}s "
                f"D={row['defender_seconds']}s depth A/D={row['attacker_depth']}/"
                f"{row['defender_depth']} total={row['game_seconds']}s"
            )
    if csv_path is not None:
        path = Path(csv_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELD_ORDER)
            writer.writeheader()
            writer.writerows(rows)
        print(f"wrote {len(rows)} games to {path}")
    summarize(rows)
    return rows


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Team 05 referee-controlled matches")
    parser.add_argument("--matchups", nargs="+", choices=sorted(MATCHUPS), default=list(MATCHUPS))
    parser.add_argument("--games", type=int, default=1)
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--csv", default=str(PROJECT_ROOT / "experiments" / "matches.csv"))
    parser.add_argument("--no-csv", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    run_batch(
        args.matchups,
        max(1, args.games),
        args.seconds,
        None if args.no_csv else args.csv,
        args.verbose,
    )


if __name__ == "__main__":
    main()
