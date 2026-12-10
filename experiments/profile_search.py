"""Search profiling and parameter comparison owned by member 5 (role E).

Compares completed search depth and wall-clock time for four attacker settings
and two defender settings on an opening and a midgame position, then records a
cProfile hotspot report.  Nothing in tablut_bot is modified: the depth counter
wraps the private per-depth search function from the outside.

Run from the project root:

    python experiments/profile_search.py
"""

from __future__ import annotations

import cProfile
import csv
from pathlib import Path
import pstats
import sys
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from tablut_bot import apply_legal_move, legal_moves  # noqa: E402
from tablut_bot import search as search_module  # noqa: E402
from tablut_bot.attack import evaluate_attack  # noqa: E402
from tablut_bot.defense import evaluate_defense  # noqa: E402

OUT_DIR = PROJECT_ROOT / "experiments"
CSV_PATH = OUT_DIR / "profile_search.csv"
TEXT_PATH = OUT_DIR / "profile_search.txt"
BUDGET = 1.0
PROFILE_BUDGET = 1.5

OPENING = (
    "...AAA...",
    "....A....",
    "....D....",
    "A...D...A",
    "AADDKDDAA",
    "A...D...A",
    "....D....",
    "....A....",
    "...AAA...",
)

CONFIGS = (
    ("attacker-eval-order", True, evaluate_attack, True),
    ("attacker-eval-no-order", True, evaluate_attack, False),
    ("attacker-plain-order", True, None, True),
    ("attacker-plain-no-order", True, None, False),
    ("defender-eval-order", False, evaluate_defense, True),
    ("defender-plain-order", False, None, True),
)

_DEPTH = {"last": 0}
_ORIGINAL_ROOT_SEARCH = search_module._root_search


def _recording_root_search(*args, **kwargs):
    result = _ORIGINAL_ROOT_SEARCH(*args, **kwargs)
    depth = args[2] if len(args) > 2 else kwargs.get("depth", 0)
    _DEPTH["last"] = max(_DEPTH["last"], depth)
    return result


search_module._root_search = _recording_root_search


def opening():
    return [list(row) for row in OPENING]


def midgame():
    board = opening()
    is_attacker = True
    for _ in range(8):
        moves = legal_moves(board, is_attacker)
        if not moves:
            break
        board = apply_legal_move(board, moves[-1])
        is_attacker = not is_attacker
    return board


def measure(positions) -> list[dict]:
    rows = []
    for position_name, board in positions.items():
        for label, is_attacker, evaluate, order_moves in CONFIGS:
            _DEPTH["last"] = 0
            start = perf_counter()
            move = search_module.choose_move(
                board,
                is_attacker,
                start + BUDGET,
                evaluate=evaluate,
                order_moves=order_moves,
            )
            elapsed = perf_counter() - start
            rows.append(
                {
                    "position": position_name,
                    "config": label,
                    "depth": _DEPTH["last"],
                    "seconds": round(elapsed, 3),
                    "move": f"{move[0][0]},{move[0][1]}-{move[1][0]},{move[1][1]}",
                }
            )
    return rows


def write_csv(rows) -> None:
    with CSV_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=("position", "config", "depth", "seconds", "move"),
        )
        writer.writeheader()
        writer.writerows(rows)


def write_profile() -> None:
    profiler = cProfile.Profile()
    profiler.enable()
    search_module.choose_move(
        opening(),
        True,
        perf_counter() + PROFILE_BUDGET,
        evaluate=evaluate_attack,
        order_moves=True,
    )
    profiler.disable()
    with TEXT_PATH.open("w", encoding="utf-8") as handle:
        handle.write("cProfile: attacker evaluate_attack, order_moves=True, 1.5s\n")
        pstats.Stats(profiler, stream=handle).sort_stats("cumulative").print_stats(20)


def print_summary(rows) -> None:
    print(f"{'position':<10}{'config':<26}{'depth':>6}{'seconds':>9}  move")
    for row in rows:
        print(
            f"{row['position']:<10}{row['config']:<26}"
            f"{row['depth']:>6}{row['seconds']:>9.3f}  {row['move']}"
        )


def main() -> None:
    positions = {"opening": opening(), "midgame": midgame()}
    rows = measure(positions)
    write_csv(rows)
    write_profile()
    print_summary(rows)
    print(f"\nwrote {CSV_PATH.name} and {TEXT_PATH.name}")


if __name__ == "__main__":
    main()
