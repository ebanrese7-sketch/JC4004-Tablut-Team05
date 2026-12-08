"""Run from the repository root with python -B -m experiments.defense_benchmark OUTPUT."""
import argparse
import csv
import io
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from random import Random
from time import perf_counter
from unittest.mock import patch

from original.Tablut import Tablut
from Team05 import Player
from tablut_bot import attack, defense, player, rules


BASE_SEEDS = (11, 23, 37, 53, 71, 89, 101, 113, 127)
EXTRA_SEEDS = (149, 163, 179, 193, 211, 227, 241, 257)
ABLATIONS = ("neutral", "distance_only", "routes_material")


def distance_only(board):
    # Search resolves wins and draws before evaluating a leaf.
    for row, line in enumerate(board):
        if "K" in line:
            col = line.index("K")
            return -float(min(row, col, 8 - row, 8 - col))
    return -float(defense.WIN_SCORE)


def configure_defense(stack, variant):
    if variant == "neutral":
        stack.enter_context(patch.object(player, "evaluate_defense", lambda board: 0.0))
    elif variant == "distance_only":
        stack.enter_context(patch.object(player, "evaluate_defense", distance_only))
    elif variant in ("routes_material", "v1"):
        stack.enter_context(patch.object(defense, "EXPOSED_GUARD_PENALTY", 0))
        if variant == "routes_material":
            stack.enter_context(patch.object(defense, "CAPTURE_PENALTY", 0))
    elif variant != "v2":
        raise ValueError(variant)


class PracticeAttacker:
    def __init__(self, policy, seed):
        self.policy = policy
        self.rng = Random(seed)

    def play_attacker(self, board):
        moves = rules.legal_moves(board, True)
        if self.policy == "baseline":
            return moves[0]
        self.rng.shuffle(moves)

        def rank(move):
            child = rules.apply_legal_move(board, move)
            if self.policy == "ranked_attack":
                return attack.evaluate_attack(child)
            captured_king = all("K" not in row for row in child)
            return captured_king, -sum(row.count("D") for row in child)

        return max(moves, key=rank)


class Recorder:
    def __init__(self, bot, history):
        self.bot = bot
        self.history = history
        self.seconds = 0.0

    def record(self, callback, board):
        start = perf_counter()
        move = callback(board)
        self.seconds += perf_counter() - start
        self.history.append(move)
        return move

    def play_attacker(self, board):
        return self.record(self.bot.play_attacker, board)

    def play_defender(self, board):
        return self.record(self.bot.play_defender, board)


def play(variant, policy, seed):
    if player.evaluate_attack is not attack.evaluate_attack or player.evaluate_defense is not defense.evaluate_defense:
        raise RuntimeError("Team05 evaluator wiring is incomplete")
    game = Tablut()
    history = []
    opponent = Player() if policy == "team05" else PracticeAttacker(policy, seed)
    attacker = Recorder(opponent, history)
    defender = Recorder(Player(), history)
    with ExitStack() as stack, redirect_stdout(io.StringIO()) as log:
        configure_defense(stack, variant)
        game.play(attacker, defender)
    message = " | ".join(log.getvalue().splitlines())
    if any(error in message for error in ("Illegal", "exceeded", "Exception")):
        raise RuntimeError(message)
    return dict(variant=variant, attacker=policy, seed=seed, winner=game.winner or "draw",
                defender_points={"A": 0, "D": 2, None: 1}[game.winner],
                attacker_seconds=round(attacker.seconds, 6), defender_seconds=round(defender.seconds, 6),
                plies=len(history), arbiter_message=message, moves=json.dumps(history, separators=(",", ":")))


def fixtures():
    base = [("team05", None), ("baseline", None)]
    base.extend(("capture_first", seed) for seed in BASE_SEEDS)
    extra = [(policy, seed) for seed in EXTRA_SEEDS for policy in ("ranked_attack", "capture_first")]
    for policy, seed in base + extra:
        variants = ("v1", "v2") if (policy, seed) in extra else (*ABLATIONS, "v1", "v2")
        for variant in variants:
            yield variant, policy, seed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the three CSV files")
    parser.add_argument("--workers", type=int, default=1, help="Independent games run concurrently")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    args.output.mkdir(parents=True, exist_ok=False)
    games = list(fixtures())
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs = {pool.submit(play, *game): game for game in games}
        results = {}
        for job in as_completed(jobs):
            results[jobs[job]] = job.result()
            print(f"{len(results)}/{len(games)} {jobs[job]} {job.result()['winner']}", flush=True)

    for label in ("comparison", "upgrade_v1", "upgrade_v2"):
        path = args.output / f"defense_{label}.csv"
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(results[games[0]]), lineterminator="\n")
            writer.writeheader()
            for game in games:
                variant, _, seed = game
                if label == "comparison":
                    if variant == "v2" or seed in EXTRA_SEEDS:
                        continue
                elif label != f"upgrade_{variant}":
                    continue
                writer.writerow(results[game])


if __name__ == "__main__":
    main()
