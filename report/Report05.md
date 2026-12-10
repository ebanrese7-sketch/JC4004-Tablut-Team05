# Team 05 — Tablut Bot

**JC4004 Computational Intelligence — Final Report**

Team 05: members A (rules and simulation), B (search and time management), C
(attacker evaluation), D (defender evaluation), E (experiments, integration and
release).

## 1. Introduction

Tablut is a two-player game on a 9×9 board. Sixteen attackers try to capture
the defending king, while eight defenders and the king try to reach the edge of
the board. All pieces move orthogonally any number of free squares, the central
castle may be crossed but not occupied, and a piece is captured when it is
sandwiched between two enemy pieces or between an enemy piece and the castle.
The king is captured by four attackers inside the castle, by three attackers
when standing beside the castle, and by two attackers on opposite sides
elsewhere; a king standing on an edge square has escaped and wins for the
defenders. Each program receives sixty seconds of cumulative time per game,
measured only inside its own move callbacks.

The two sides have different objectives, so a single symmetric heuristic cannot
serve both well. The team therefore built one shared rules and search layer,
two separate static evaluators, and a tournament entry point that selects the
correct evaluator for the side it is asked to play. This report describes the
design, the evidence collected for each module, and the results of the final
integrated build. The submitted program passes 110 unit tests, including 20
independent acceptance tests, agrees with the official referee on every tested
position, uses only the Python standard library, and never exceeded the time
limit in the recorded matches.

## 2. Theoretical Basis

### 2.1 Search

The search is an iterative-deepening minimax with alpha-beta pruning. A single
routine serves both sides: the root is always maximised from the viewpoint of
the player that owns the current `Player` instance, nodes where the root side
moves are maximised, opponent nodes are minimised, and terminal scores are
converted to the root viewpoint before propagation. Iterative deepening lets
the program return the best move from the last completed depth when the
deadline interrupts a deeper iteration, which is essential under a wall-clock
budget.

Terminal positions are detected before the heuristic is evaluated, so a forced
king capture always beats any positive heuristic score and a forced king escape
always beats any attacker score. Terminal values use a large mate constant plus
the remaining depth, which prefers quicker wins and slower losses among
decisive lines. Draws are exactly zero. Repetition is handled with one local
`seen` set per search path, keyed by the board and the side to move; a key is
inserted before expanding children and removed afterwards, so sibling branches
cannot see each other's history. This is required because the course rules
treat a repeated board-and-turn as a draw.

Move ordering uses a cheap priority computed before alpha-beta: king moves that
land near an edge, attacker moves that approach the king, defender moves that
approach the king, and moves that reduce enemy material are tried first. The
ordering is deliberately independent of the evaluation function; it only
improves pruning and remains valid when evaluators change.

### 2.2 Attacker Evaluation

The attacker evaluator is a hand-crafted static function that compresses the
asymmetric goals of Tablut into five weighted features. A siege feature
measures progress towards the surround the king's current square requires (four
attackers in the castle, three beside it, two on opposite sides elsewhere, so
perpendicular adjacency earns no progress) and adds a threat bonus one move
before completion. An escape feature treats the four orthogonal rays from the
king to the board edge as escape routes: rays blocked by attackers score
positively, open rays are penalised in proportion to how short the remaining
run is, and every open ray is penalised again once the king is within two steps
of the edge, because near the edge each open ray is a one-move win. A castle
feature rewards denying the four squares around the empty castle, a shield
feature punishes defenders parked next to the king that enable counter-captures,
and a material feature tracks piece counts relative to the opening. Component
weights were validated by position tests and by ablation self-play.

### 2.3 Defender Evaluation

The defender evaluator scores the board from the defender's viewpoint. Its main
signal is the king's route to the edge: it counts the edge squares the king can
reach directly along the four orthogonal rays (castle transparent, pieces
blocking), then squares that can reach an edge after one turn, then the king's
legal landing squares and its distance to the nearest edge. Material is scored
from the defender's perspective. Two safety terms dominate the small positional
weights: whether the king can be captured on the next move (−16000, computed
with the castle, adjacent-castle and open-square capture geometry) and how many
ordinary defenders can be captured next move (−20 each, counting each piece
once and respecting the defender-protects-king exception). Weights are set by
hand because several threatened defenders represent several weaknesses that the
attacker cannot necessarily exploit in one move; the terms were checked by
position tests, ablation and a controlled 87-game benchmark.

## 3. Implementation Details

### 3.1 Rules and State Simulation

`tablut_bot/rules.py` is a pure module with no global state. `legal_moves(board,
is_attacker)` scans every own piece in the four orthogonal directions, emitting
each empty destination until a piece blocks the ray; the castle square `X` may
be crossed but not landed on. `is_legal_move` normalises list or tuple
coordinates, rejects malformed or out-of-bounds input, and checks membership in
the generated move list. `apply_legal_move` copies the board, moves the piece
(restoring `X` when the castle is vacated), and resolves captures. Captures are
computed from the landing square only, can affect several pieces at once, and
follow the rule geometry for ordinary pieces and for the king in the castle,
beside the castle and on an open square. The input board is never modified.

`outcome(board, is_attacker_next, seen, available_moves=None)` returns `A`, `D`,
`draw` or `None`. A king on an edge wins for the defenders; a missing king wins
for the attackers; fewer than two attackers win for the defenders; no legal
move and a repeated board-and-turn are draws. The optional `available_moves`
argument lets the search reuse moves it has already generated. `state_key`
returns the board-and-turn tuple used for repetition.

### 3.2 Search and Time Management

`tablut_bot/search.py` exposes `choose_move(board, is_attacker, deadline,
evaluate=None, order_moves=True, initial_seen=None)`. Evaluation is bounded to
±1,000,000 and non-finite or failing evaluators fall back to zero, so a faulty
callback can never corrupt the mate scale. The search keeps a per-path
repetition set and accepts an advisory cross-turn history from the player, so
it avoids moves that the referee would treat as repeated draws. The maximum
nominal depth is six; in practice the clock decides how many iterations finish.

`tablut_bot/player.py` implements the tournament contract: `play_attacker` and
`play_defender` return a two-coordinate move and do all work inside the
callback. The player stores the remaining seconds, deducts the measured
duration of every call, reserves two seconds for scheduling safety, caps a
single move at 1.5 seconds, and returns the first legal move if the budget or
the internal deadline is exhausted. It records board-and-turn keys across its
own turns and passes them to the search as `initial_seen`. No background
processes or work outside the callback are used.

### 3.3 Attacker Evaluator

`tablut_bot/attack.py` exposes `evaluate_attack(board) -> float`, written from
the attacker's viewpoint and called only at leaf nodes. The function is pure
static analysis: one board scan plus a few ray walks, with no move generation;
2000 opening evaluations cost about 0.03 s. Scores stay well below the search
mate constant, so forced wins and losses always outrank the heuristic. A
terminal board returns ±900000 with the correct sign even if a caller mis-wires
the callback. `attack_components()` and `make_evaluator(enabled)` expose the
five terms individually, so tests and ablations can disable one idea at a time.
`player.py` imports the evaluator through an optional import and wires it into
`play_attacker` only.

The weights are set on the scale “one attacker = 100”: material +100 per
attacker and −120 per defender; siege +140 per covered side, +250 when one move
short, +25 per attacker within distance two; escape +30 per edge step, +60 per
attacker-blocked ray, +20 per defender-blocked or hanging-blocked ray, −90 per
free square in front of the king per ray (capped at four), and −120 per fully
open ray while the king is within two steps of the edge; castle +45 per
attacker and −30 per defender on the ring while the king is away; shield −30
per defender orthogonally adjacent to the king. An adjacent attacker earns no
siege credit when a defender can sandwich it next move, which prevents the
evaluator from rewarding pieces that are about to be captured.

### 3.4 Defender Evaluator

`tablut_bot/defense.py` exposes `evaluate_defender(board) -> float` and is
called only at non-terminal leaves. It reads the board and never mutates it.
On a terminal board it returns −100000 when the king is gone and +100000 when
the king has reached an edge or fewer than two attackers remain. The non-
terminal score is a weighted sum of seven features: directly reachable edge
squares +1200, intermediate squares that reach an edge after one turn +30, the
king's legal landing squares +5, the king's distance to the nearest edge −4,
ordinary defenders +14 and attackers −20, the king capturable next move
−16000, and each ordinary defender capturable next move −20. The capture
checks reuse the rule geometry, including the castle, adjacent-castle and open-
square cases, and count each threatened piece once.

### 3.5 Integration, Tooling and Release

`Team05.py` is the no-argument entry point that exports `Player`; the player
selects `evaluate_attack` or `evaluate_defense` from the side it is asked to
play, so the same package serves both roles in a tournament. The shared
interface is documented in `rules_contract.md`.

Beyond the bot, the team added reproducible integration tooling.
`match.py` runs complete games under the official referee, records winner, end
reason, points, rounds, wall-clock time per side, slowest move, completed search
depth, timeouts, exceptions and illegal moves, and can switch either
evaluator off to compare against the plain search. `build_team.py` copies
`Team05.py` and `tablut_bot/` into a clean directory, rejects imports outside
the standard library with an AST check, runs an import and legal-move smoke
test in the packaged tree, and produces `dist/Team05.zip`.
`tests/test_acceptance.py` re-derives every rule case from the public interface
without reusing other members' fixtures, and `tests/test_match.py` and
`tests/test_build.py` cover the harness and the packaging check.

## 4. Experiments and Results

### 4.1 Rules and Referee Agreement

On the standard opening position the engine generates 80 legal attacker moves
and 56 legal defender moves. Every generated move was accepted by
`Tablut.make_move()`, no duplicates were produced, the input board was
unchanged, and a 40-ply replay matched the referee board by board. The
acceptance tests also cover castle crossing without landing, ordinary and
simultaneous captures, all three king-capture geometries, the special defender
capture case, edge escape, one remaining attacker, repetition, no legal move,
malformed and out-of-bounds input, and the expired-deadline fallback.

### 4.2 Search Efficiency

At a fixed depth of three plies from the opening, counting `outcome()` calls as
visited nodes:

| Configuration | Nodes | Reduction |
| --- | ---: | ---: |
| Alpha-beta and move ordering | 23,931 | 93.4% |
| Alpha-beta only | 26,311 | 92.7% |
| Ordering only | 362,240 | 0.0% |
| Neither | 362,240 | baseline |

Pruning provides almost all of the saving; ordering removes a further small
share once pruning is active. Replacing the full-board material scan in the
ordering key with a four-square check reduced the three-ply benchmark from
about 12.2 s to 5.9 s, and the fast transition path added by the rules module
brought it to about 1.2 s.

### 4.3 Attacker Evaluation

Three curated positions each isolate one idea. With one-ply search and ordering
disabled, the full evaluator finds 3/3; `no_siege` and `no_castle` each find
2/3, missing exactly the position their component decides; the zero evaluator
finds 0/3. The hand-computed opening decomposition (material 0, siege 0, escape
200, castle 0, shield −120) is locked by unit tests.

Self-play against a fixed no-evaluator defender used 18 games per baseline. On
the passive baseline with ordering on, every variant converts at depth two,
because the approach-the-king ordering plus terminal detection is enough, but
conversion speed still isolates material (105 plies without it versus 27). With
ordering off on the midgame conversion drill, only evaluators that keep both
siege and material finish the surround; removing either, or using no evaluator,
draws. The depth-three spot check shows the same split, so beyond the search
horizon the static evaluation is what converts. Scaling the siege weights by
1.4 stalls the opening into a 300-ply draw, while 0.7 gains two plies on one
axis only; the default weights satisfy the adoption rule of a clear win on both
starts with no suite loss.

### 4.4 Defender Evaluation

The defender benchmark contains 87 distinct games: 44 ablation games, 27 v1
games and 27 v2 games, with 11 games shared between the ablation and v1 tables.
Each game starts from the standard position, both sides receive 60 seconds, and
the defender always uses the release `Player`; only the defender scorer is
replaced or a weight is disabled. A replay script checks opponent conditions,
duplicate records, time ranges, scoring and every move against the official
referee. Counted as 2 points for a win and 1 for a draw, v1 scored 50/54 and v2
scored 54/54; v2 won all 27 conditions, while v1 won 24, drew 2 and lost 1. The
maximum defender time in a single game was 33.691 s (v1: 31.381 s). A separate
self-play game ended in a repetition draw on round 20.

The ablation shows that even a zero non-terminal score wins the nine
first-legal-move conditions, because terminal detection and move ordering remain
active. Against the full attacker, the zero scorer lost the king on round 12,
the routes-and-material variant drew by repetition on round 26, and v1 won on
round 20. The distance-only scorer also won all 11 ablation games, so the
sample is too small to prove that every individual feature improves strength.

### 4.5 Integrated Matches

Eleven referee-controlled games were recorded with zero timeouts, exceptions or
illegal moves. At 60 seconds per side the slowest side used 57.3 s and the
search completed two or three plies. With one evaluator enabled and the other
disabled, the defender won all four games in both attacker/defender orders. The
mirror match with both evaluators enabled was balanced: one attacker win, one
defender win and one draw, 1.5 points each. At five seconds per side the
attacker lost all four games at depth one or two, which identifies the time
budget rather than the rules as the cause; the same five-second input
reproduced the same results.

An early build, before the defender evaluator was merged, finished an official
self-play game with an attacker win in 12 rounds. That result is superseded and
is not used as evidence for the final build.

### 4.6 Profiling and Weight Sensitivity

A 1.5-second cProfile sample of the opening search made 2,174,671 function
calls. `legal_moves` took 0.399 s (27%), `_move_order_key` 0.332 s (22%),
`evaluate_attack` 0.266 s (18%) and `_find_king` 0.166 s (11%). Move generation
and ordering therefore cost more than the evaluation function, and
`_find_king` is called 33,341 times from the ordering key. Disabling ordering
did not increase the completed depth; it only changed the root move.

A weight-sensitivity sweep overrides the evaluator constants for one
measurement and restores them afterwards. With a one-second budget and depth
two, changing `WEIGHT_RAY_OPEN` to 0 or 180 altered the chosen move in 2 of 6
attacker variants, while scaling or zeroing the king-edge and siege weights
altered none of 6. On the defender side, changing `EXPOSED_GUARD_PENALTY` to 0
or 60 altered 3 of 4 variants, while halving `CAPTURE_PENALTY` altered none of
2. At this depth the weights change scores more than decisions.

### 4.7 Packaging and Regression

The merged suite passes 110 tests. The packaged tree imports in a clean
directory, plays a legal move, contains no third-party dependency, and the
program uses no more than 60 seconds per side. The release archive contains
only `Team05.py` and the six source files of `tablut_bot/`, with no bytecode or
cache files.

## 5. Discussion and Limitations

The integrated program is rule-correct and stable, but its playing strength is
limited by search depth. With the release allowance of 1.5 seconds per move,
the opening completes about two plies; member C measured roughly 0.4 s at depth
two, 8.2 s at depth three and more than 60 s at depth four from the opening. A
six-ply king march therefore remains outside the search horizon, and only the
static escape penalties oppose it. The defender benchmark reached 54/54, but 17
of its 27 conditions use a capture-first sparring policy, so the score cannot
be extrapolated to a tournament win rate. The integrated sample is also small:
three or four games per configuration, at depth two or three, cannot establish
a stable attacker or defender advantage. Game outcomes at this depth depend on
machine load because the time budget truncates different iterations. Finally,
the team did not add a transposition table, because path-dependent repetition
detection must remain correct; this is the main deferred optimisation.

## 6. Individual Roles

| Member | Share | Contribution | Main files |
|---|---:|---|---|
| A | 20% | Rules and state simulation: legal moves, successor boards, ordinary and simultaneous captures, king special rules, terminal and repetition detection, input immutability | `tablut_bot/rules.py`, `tests/test_rules.py`, `tests/test_captures.py`, `tests/test_after_move.py`, `tests/test_outcome.py`, `report/rules-notes.md` |
| B | 20% | Search and whole-game time management: minimax, alpha-beta, iterative deepening, move ordering, terminal priority, timeout fallback, cumulative clock, shared `Player` | `tablut_bot/search.py`, `tablut_bot/player.py`, `tests/test_search.py`, `tests/test_player.py`, `report/search-notes.md` |
| C | 20% | Attacker strategy and evaluation: five-feature static scorer, hanging-attacker safety check, position suite, self-play ablation, weight tuning | `tablut_bot/attack.py`, `tests/test_attack.py`, `experiments/attack_ablation.py`, `experiments/attack_tuning.py`, `report/attack-notes.md`, `report/attacker-report-draft.md` |
| D | 20% | Defender strategy and evaluation: edge-route, mobility, material and capture-threat terms, 87-game benchmark and replay verification | `tablut_bot/defense.py`, `tests/test_defense.py`, `experiments/defense_benchmark.py`, `experiments/verify_defense.py`, `report/defense-notes.md` |
| E | 20% | Integration and release: referee match harness, packaging and clean-room checks, independent acceptance tests, profiling and weight sweep, integrated match data, report merge | `match.py`, `build_team.py`, `tests/test_acceptance.py`, `tests/test_match.py`, `tests/test_build.py`, `experiments/profile_search.py`, `experiments/weight_sweep.py`, `report/evaluation-notes.md` |

C and D supplied the attack and defence experiment data; E combined both
datasets with the integrated match data and checked every reported number
against the code. The remaining cross-check is for each member to confirm the
paragraphs attributed to their module before submission.

## 7. Conclusions

All five modules are integrated in `Team05.py` and pass 110 unit tests,
including 20 independent acceptance tests written by role E that re-derive
every rule case from the public interface instead of reusing the other members'
fixtures. On the 80 opening attacker moves and 56 defender moves the internal
engine and the official referee agree completely, and a 40-ply replay matches
the referee board by board. The package imports in a clean directory, uses only
the Python standard library and stays inside the 60-second budget.

Eleven referee-controlled games were recorded with zero timeouts, exceptions or
illegal moves. At 60 seconds per side the slowest side used 57.3 seconds and the
search completed only two or three plies. Single-evaluator matches ended in
defender wins in all four games across both attacker and defender orders, while
the mirror match was balanced: one attacker win, one defender win and one draw,
1.5 points each. The five-second run lost all four attacker games at depth one
or two, which identifies the time budget rather than the rules as the cause.

Profiling attributes 27% of cumulative time to move generation and 22% to move
ordering, against 18% for the evaluation function; disabling ordering did not
increase depth. A weight-sensitivity sweep changed the chosen move in only two
of twelve attacker variants and three of six defender variants, so the current
weights shape scores more than decisions at this depth.

The evidence supports three conclusions. The integrated program is
rule-correct, stable and within the time limit. Playing strength is limited by
shallow search rather than by evaluation quality. The sample of three or four
games per configuration cannot establish a stable attacker or defender
advantage, so larger samples and a faster search remain the next steps.

## 8. References

1. Knuth, D. E., & Moore, R. W. (1975). An analysis of alpha-beta pruning.
   *Artificial Intelligence*, 6(4), 293–326.
2. Korf, R. E. (1985). Depth-first iterative-deepening: An optimal admissible
   tree search. *Artificial Intelligence*, 27(1), 97–109.
3. Russell, S., & Norvig, P. (2021). *Artificial Intelligence: A Modern
   Approach* (4th ed.). Pearson.
4. Shannon, C. E. (1950). Programming a computer for playing chess.
   *Philosophical Magazine*, 41(314), 256–275.
5. Murray, H. J. R. (1951). *A History of Board-Games Other Than Chess*.
   Oxford University Press.
6. Python Software Foundation. *Python 3.12 Documentation*.
   https://docs.python.org/3.12/

## 9. Generative AI Acknowledgement

Generative AI tools were used as development assistants. Codex assisted member
D with the defender implementation, its tests, the experiment scripts and the
data verification. An AI coding assistant supported member E in drafting the
match and release tooling, the independent acceptance tests, the profiling and
weight-sweep scripts, the integrated experiment data and the editing of this
report. All AI-assisted output was executed, tested and reviewed by the member
responsible for that section, and every reported number was reproduced from
the committed code and data. The submitted program does not call any AI service
or non-standard library at runtime. All members have reviewed and confirmed
this acknowledgement.
