"""Evaluation-weight sensitivity sweep owned by member 5 (role E).

The attacker and defender evaluators are used unchanged; only their module
level weight constants are overridden for the duration of one measurement and
then restored.  Each configuration chooses one move on an opening and a
midgame position with a fixed one second budget, so the table shows whether a
weight change alters the chosen move, the completed depth and the score of the
selected move.

Run from the project root:

    python experiments/weight_sweep.py
"""

from __future__ import annotations

import csv
from pathlib import Path
import sys
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from tablut_bot import apply_legal_move, legal_moves  # noqa: E402
from tablut_bot import attack as attack_module  # noqa: E402
from tablut_bot import defense as defense_module  # noqa: E402
from tablut_bot import search as search_module  # noqa: E402
from tablut_bot.attack import evaluate_attack  # noqa: E402
from tablut_bot.defense import evaluate_defense  # noqa: E402

CSV_PATH = PROJECT_ROOT / "experiments" / "weight_sweep.csv"
BUDGET = 1.0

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
    ("attacker", "baseline", attack_module, {}),
    ("attacker", "king-edge=0", attack_module, {"WEIGHT_KING_EDGE_DISTANCE": 0.0}),
    ("attacker", "king-edge=60", attack_module, {"WEIGHT_KING_EDGE_DISTANCE": 60.0}),
    ("attacker", "ray-open=0", attack_module, {"WEIGHT_RAY_OPEN": 0.0}),
    ("attacker", "ray-open=180", attack_module, {"WEIGHT_RAY_OPEN": 180.0}),
    ("attacker", "siege-threat=0", attack_module, {"WEIGHT_SIEGE_THREAT": 0.0}),
    ("attacker", "siege-threat=500", attack_module, {"WEIGHT_SIEGE_THREAT": 500.0}),
    ("defender", "baseline", defense_module, {}),
    ("defender", "guard-penalty=0", defense_module, {"EXPOSED_GUARD_PENALTY": 0}),
    ("defender", "guard-penalty=60", defense_module, {"EXPOSED_GUARD_PENALTY": 60}),
    ("defender", "capture-penalty=8000", defense_module, {"CAPTURE_PENALTY": 8000}),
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


def measure(side, overrides, board):
    module = attack_module if side == "attacker" else defense_module
    evaluate = evaluate_attack if side == "attacker" else evaluate_defense
    saved = {name: getattr(module, name) for name in overrides}
    for name, value in overrides.items():
        setattr(module, name, value)
    try:
        _DEPTH["last"] = 0
        start = perf_counter()
        move = search_module.choose_move(
            board,
            side == "attacker",
            start + BUDGET,
            evaluate=evaluate,
            order_moves=True,
        )
        elapsed = perf_counter() - start
        score = evaluate(apply_legal_move(board, move))
    finally:
        for name, value in saved.items():
            setattr(module, name, value)
    return move, score, elapsed, _DEPTH["last"]


def format_move(move) -> str:
    return f"{move[0][0]},{move[0][1]}-{move[1][0]},{move[1][1]}"


def main() -> None:
    positions = {"opening": opening(), "midgame": midgame()}
    rows = []
    baseline = {}
    for position_name, board in positions.items():
        for side, label, _, overrides in CONFIGS:
            move, score, elapsed, depth = measure(side, overrides, board)
            if label == "baseline":
                baseline[(side, position_name)] = move
            rows.append(
                {
                    "side": side,
                    "config": label,
                    "position": position_name,
                    "depth": depth,
                    "seconds": round(elapsed, 3),
                    "move": format_move(move),
                    "score": round(score, 1),
                    "changed": "",
                }
            )
    for row in rows:
        row["changed"] = row["move"] != format_move(baseline[(row["side"], row["position"])])
    with CSV_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=tuple(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{'side':<10}{'config':<20}{'position':<10}{'depth':>6}{'sec':>7}  {'move':<12}{'score':>12}  changed")
    for row in rows:
        print(
            f"{row['side']:<10}{row['config']:<20}{row['position']:<10}"
            f"{row['depth']:>6}{row['seconds']:>7.3f}  {row['move']:<12}"
            f"{row['score']:>12.1f}  {row['changed']}"
        )
    for side in ("attacker", "defender"):
        subset = [row for row in rows if row["side"] == side and row["config"] != "baseline"]
        changed = sum(row["changed"] for row in subset)
        print(f"{side}: {changed}/{len(subset)} weight changes altered the chosen move")
    print(f"\nwrote {CSV_PATH.name}")


if __name__ == "__main__":
    main()
