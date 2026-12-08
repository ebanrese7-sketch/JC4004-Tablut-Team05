"""Verify the three defender CSVs by replaying every move with the official referee."""
import argparse
import csv
import io
import json
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

from original.Tablut import TIME_BUDGET, Tablut
from experiments.defense_benchmark import ABLATIONS, EXTRA_SEEDS, fixtures


class RecordedMoves:
    def __init__(self, moves):
        self.moves = iter(moves)
        self.played = 0

    def next_move(self, board):
        self.played += 1
        return next(self.moves)

    play_attacker = next_move
    play_defender = next_move


def replay(row):
    moves = json.loads(row["moves"])
    sequence = RecordedMoves(moves)
    game = Tablut()
    with redirect_stdout(io.StringIO()) as log:
        game.play(sequence, sequence)
    message = " | ".join(log.getvalue().splitlines())
    if message != row["arbiter_message"] or any(s in message for s in ("Illegal", "exceeded", "Exception")):
        raise ValueError(f"Referee mismatch: {message}")
    if sequence.played != len(moves) or len(moves) != int(row["plies"]):
        raise ValueError("Incorrect move count")
    winner = game.winner or "draw"
    if winner != row["winner"] or int(row["defender_points"]) != {"A": 0, "D": 2, "draw": 1}[winner]:
        raise ValueError("Incorrect result or points")
    for field in ("attacker_seconds", "defender_seconds"):
        if not 0 <= float(row[field]) <= TIME_BUDGET:
            raise ValueError(f"Invalid recorded time: {field}")


def read_results(path, expected):
    rows = {}
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["variant"], row["attacker"], int(row["seed"]) if row["seed"] else None
            if key in rows:
                raise ValueError(f"Duplicate game in {path}: {key}")
            rows[key] = row
    if set(rows) != expected:
        raise ValueError(f"Incorrect fixtures in {path}: {set(rows) ^ expected}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=Path(__file__).parent)
    directory = parser.parse_args().directory
    games = set(fixtures())
    comparison = {key for key in games if key[0] != "v2" and key[2] not in EXTRA_SEEDS}
    tables = {"comparison": comparison,
              "upgrade_v1": {key for key in games if key[0] == "v1"},
              "upgrade_v2": {key for key in games if key[0] == "v2"}}
    checked = {}
    for name, expected in tables.items():
        rows = read_results(directory / f"defense_{name}.csv", expected)
        for key, row in rows.items():
            if key in checked:
                if checked[key] != row:
                    raise ValueError(f"Shared control differs: {key}")
                continue
            replay(row)
            checked[key] = row
        for variant in (*ABLATIONS, "v1", "v2"):
            subset = [row for row in rows.values() if row["variant"] == variant]
            if subset:
                counts = Counter(row["winner"] for row in subset)
                points = sum(int(row["defender_points"]) for row in subset)
                print(name, variant, "W/D/L", counts["D"], counts["draw"], counts["A"], "points", points)
    print(f"Verified {len(checked)} games")
    extra = directory / "defense_selfplay.json"
    if extra.exists():
        row = json.loads(extra.read_text(encoding="utf-8"))
        if (row["variant"], row["attacker"], row["seed"]) != ("v2", "team05", None):
            raise ValueError("Unexpected self-play configuration")
        replay(row)
        print("Separate self-play verified:", row["arbiter_message"])


if __name__ == "__main__":
    main()
