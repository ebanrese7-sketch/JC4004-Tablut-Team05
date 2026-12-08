# Search Development Notes

## Scope

This file records the evidence for the search and whole-game time-management
contribution. It is a working note that can later supply material for the
course report.

## Chosen Method

The search module implements iterative deepening minimax with alpha-beta
pruning. A single search routine serves both sides of the asymmetric game:

- The root position is always maximised from the viewpoint of the side that
  owns the current `Player`.
- Nodes where the root side is to move are maximised.
- Nodes where the opponent is to move are minimised.
- Terminal results are converted to the root viewpoint before propagation.

## Terminal Handling

Before expanding a node, the search asks `outcome()` whether the position is
already finished. Finished positions never reach the heuristic layer, so:

- A forced king capture beats every positive heuristic score.
- A forced king escape to the edge beats every attacker score.
- Draws are treated as exactly zero.

Terminal scores use a large constant plus the remaining depth, which makes the
program prefer quicker wins and slower losses when several lines are decisive.

## Repetition Handling

The search maintains one local `seen` set per path:

- `state_key(board, is_attacker_next)` records the board and the side to move.
- A node's key is added before expanding its children and removed afterwards.
- Sibling branches therefore cannot see each other's history.

This is required because the course rules treat a repeated board plus turn as
a draw.

## Move Ordering

Before alpha-beta runs at a node, successors are sorted with a cheap priority:

- King moves that land close to an edge are tried early.
- Attacker moves that approach the king are tried early.
- Defender moves that approach the king are tried early.
- Moves that reduce the number of enemy pieces are tried early.

The ordering is deliberately not the same as the evaluation function. It only
improves pruning and can be replaced after member 3 and member 4 provide the
real attack and defence scorers.

## Time Management

The official budget is sixty seconds per bot for the whole game, measured only
inside `play_attacker()` and `play_defender()`. The implementation:

- Stores the remaining seconds on the `Player` object.
- Deducts the measured duration of every callback.
- Reserves two seconds for scheduling safety.
- Caps a single move at 1.5 seconds while the budget allows it.
- Returns the first legal move if the budget or the internal deadline is
  exhausted.
- Performs no work outside the active callback and starts no background
  processes.

The `Player` also keeps a set of board-and-turn keys observed during its own
turns across the whole game.  This cross-turn history is handed to the search
as `initial_seen`, so search paths avoid actively returning to a position that
the official referee would call as a repeated draw.  The history is advisory
and does not replace the local per-path repetition handling.

## Verification

The member 2 tests cover:

- An immediate attacker king capture.
- An immediate defender edge win.
- Blocking the only immediate king escape at depth two.
- Avoiding a one-move king capture at depth two.
- Returning a legal move immediately when the deadline is already expired.
- Keeping the input board unchanged.
- Returning the two-coordinate move format for both sides.
- Keeping repetition history local to a search path.

These tests are run with:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

The full development suite currently passes 79 tests. A complete self-play game
under the official referee also finishes without an illegal move, exception, or
time forfeit.

## Pruning and Move Ordering Evidence

To measure the effect of pruning and ordering in a controlled way, the search
was run at a fixed depth of three plies from the official opening position
with a small temporary attacker heuristic.  The number of `outcome()` calls
was used as the count of visited nodes:

| Configuration | Nodes visited | Reduction versus neither |
| --- | ---: | ---: |
| Alpha-beta pruning and move ordering | 23,931 | 93.4% |
| Alpha-beta pruning only | 26,311 | 92.7% |
| Move ordering only | 362,240 | 0.0% |
| No pruning, no ordering | 362,240 | baseline |

The table shows two points:

- Alpha-beta pruning produces the largest saving.
- Once pruning is enabled, move ordering removes a further small share of the
  visited nodes.

The comparison supports keeping both mechanisms in the default configuration.
The temporary heuristic used for the experiment is not part of the submission;
the real scorers will be supplied by member 3 and member 4.

Move ordering originally counted enemy pieces with a full-board scan for every
successor.  It now checks only the four squares around the landing square,
which reduced the three-ply opening benchmark from about 12.2 seconds to about
5.9 seconds with pruning and ordering enabled.  Member 1 subsequently added
`apply_legal_move()` so the search no longer re-validates already generated
moves.  With that fast path the same three-ply benchmark now completes in about
1.2 seconds, which fits comfortably inside the per-move time allowance.

## Pending Follow-ups

- Import `evaluate_attack()` and `evaluate_defense()` once member 3 and
  member 4 add those modules.
- Measure completed search depth and wall-clock time on the release version
  once the real scorers are available.
- Add a transposition table only after verifying that path-dependent draw
  detection remains correct.
