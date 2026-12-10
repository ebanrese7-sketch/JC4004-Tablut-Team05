# JC4004 Team 05 Tablut Bot

This repository contains the merged implementation of the five-person Team 05
submission for the JC4004 Computational Intelligence coursework. Members A, B,
C and D delivered the rules, search, attacker evaluation, defender evaluation,
tests and experiment evidence described below. Member E owns the integration
harness, the release package, the independent acceptance tests and the merged
report.

## Repository layout

- `original/`: unmodified course reference files (`Tablut.py`, `Team00.py`,
  `requirements.txt`). Do not edit.
- `Team05.py`: official no-argument entry point that exports `Player`.
- `tablut_bot/`: the bot package:
  - `rules.py`: member A, legal moves, captures, terminal and repetition.
  - `search.py`: member B, iterative-deepening alpha-beta and time fallback.
  - `attack.py`: member C, attacker static evaluation.
  - `defense.py`: member D, defender static evaluation.
  - `player.py`: the shared tournament `Player` that wires the modules together.
- `tests/`: unit tests for rules, search, attacker, defender, the match
  harness, the packaging check and the independent acceptance suite.
- `experiments/`: reproducible ablation, tuning, match, profiling and replay
  scripts plus CSVs.
- `probes/`: official-referee comparison scripts.
- `report/`: each member's working notes and the merged final report
  `Report05.md`.
- `rules_contract.md`: shared interfaces between the rules and search layers.
- `match.py`: referee-controlled match harness used for the integrated games.
- `build_team.py`: clean-directory packaging, dependency check and smoke test.

## Run the checks

Run the complete test suite from the repository root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

Run a complete referee-controlled self-play game:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=original:. python3 - <<'PY'
from Tablut import Tablut
from Team05 import Player

game = Tablut()
game.play(Player(), Player())
print("winner:", game.winner)
PY
```

Replay and verify the committed defender experiments:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m experiments.verify_defense
```

Re-run the defender experiment grid into a new output directory:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m experiments.defense_benchmark defense_rerun --workers 10
```

Re-run the attacker experiment suite:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 experiments/attack_ablation.py --suite-only
```

Rebuild and smoke-test the release package:

```bash
python build_team.py
```

## Member deliverables

| Member | Code | Tests and evidence |
|---|---|---|
| A | `tablut_bot/rules.py` | `tests/test_rules.py`, `tests/test_captures.py`, `tests/test_after_move.py`, `tests/test_outcome.py`, `report/rules-notes.md` |
| B | `tablut_bot/search.py`, `tablut_bot/player.py` | `tests/test_search.py`, `tests/test_player.py`, `report/search-notes.md` |
| C | `tablut_bot/attack.py` | `tests/test_attack.py`, `experiments/attack_ablation.py`, `experiments/attack_tuning.py`, `report/attack-notes.md`, `report/attacker-report-draft.md` |
| D | `tablut_bot/defense.py` | `tests/test_defense.py`, `experiments/defense_benchmark.py`, `experiments/verify_defense.py`, `report/defense-notes.md` |
| E | `match.py`, `build_team.py` | `tests/test_acceptance.py`, `tests/test_match.py`, `tests/test_build.py`, `experiments/matches*.csv`, `experiments/profile_search.py`, `experiments/weight_sweep.py`, `report/Report05.md` |

## Remaining integration work

- Convert `report/Report05.md` into `Report05.pdf` before submission.
- Finalise the `Team05.py` release bundle.
