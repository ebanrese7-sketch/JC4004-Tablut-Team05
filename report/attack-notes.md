# Attacker Evaluation Development Notes

## Scope

This file records the evidence for the attacker strategy and evaluation
contribution (member 3).  It supplies the material for the attacker part of
the course report and for the integration phase with member 2's search.

## Interface With The Search

`tablut_bot/attack.py` exposes one callback consumed by
`search.choose_move(..., evaluate=...)`:

```python
def evaluate_attack(board) -> float
```

- The score is written from the attacker's viewpoint: positive favours the
  attackers.  `player.py` wires it into `play_attacker()` only, so the root
  of the search always maximises the same perspective the callback returns.
- The callback is pure static analysis: one board scan plus a few neighbour
  checks, no move generation.  2000 evaluations of the opening board take
  about 0.03 s in the unit tests, so leaf cost stays negligible against move
  generation.
- Scores stay inside `search.MAX_EVAL_SCORE` and far below the mate score,
  so any forced win or loss always outranks the heuristic.
- Boards that are already terminal (king gone, or fewer than two attackers)
  return `+/-900000` so a mis-wired caller still gets the right sign.
- `attack_components(board)` returns the five named terms and
  `make_evaluator(enabled)` builds reduced scorers; both exist so tests and
  ablation experiments can switch single ideas off.

## Evaluation Design

The score is a weighted sum of five components.  Weights are hand-tuned on
the scale "one attacker = 100".

| Component | Idea | Main weights |
| --- | --- | --- |
| `material` | piece counts relative to the opening | +100 per attacker, -120 per defender |
| `siege` | progress towards the surround the king's square requires (4 in the castle, 3 beside it, 2 on opposite sides elsewhere) | +140 per covered side, +250 when one move short, +25 per attacker within distance 2 |
| `escape` | king edge distance, free squares on the four escape rays, and uncovered routes near the edge | +30 per edge step, +60 safe attacker-blocked ray, +20 defender-blocked or hanging-blocked ray, -90 per free square in front of the king per ray (capped 4), -120 per fully open ray while the king is within 2 of the edge |
| `castle` | denial of the four squares around the empty castle once the king has left it | +45 attacker on the ring, -30 defender on the ring |
| `shield` | defenders orthogonally next to the king, which enable king+defender counter-captures of approaching attackers | -30 per shielding defender |

Design notes:

- Escape rays treat the castle as transparent because the king may travel
  through it; only `A` and `D` block a ray.  The penalty counts the free
  squares in front of the king, not just fully open rays, so a blocker far
  behind the run still leaves a gradient that pulls it towards the king.
- The `siege` requirement follows the course rules: four attackers around
  the king in the castle, three beside the castle, two elsewhere.  On an
  ordinary square the two attackers must sit on opposite sides, so progress
  is the better-covered axis, not the raw adjacent count: paying for
  perpendicular adjacency plateaus the score one move before a capture that
  never comes (see the plateau failure case below).  The one-move-short
  bonus makes the search finish surrounds it can see.
- The multi-escape penalty (`-120` per open ray within edge distance 2)
  encodes the observation that near the edge every open ray is a one-move
  win for the defenders, and a single attacker can only cover one ray.  It
  was added after the failure case below.
- The castle ring is only scored while the king is away from the castle;
  beside the king those squares are already paid for by the siege term.
- An adjacent attacker only earns the siege bonus when it is not hanging:
  if some axis has an enemy on one side and an empty square on the other
  that a defender slide (or king step) can reach, the attacker can be
  sandwiched next turn and the surround progress is illusory.  This check
  costs at most a few ray walks per adjacent attacker.

## Position Comparison Evidence

`experiments/attack_ablation.py` keeps three curated attacker-to-move
positions, each decided by exactly one idea: block a one-step edge run,
step into the siege, deny the castle ring.  Every evaluator variant gets a
one-ply search with move ordering disabled, so the chosen move is driven by
the evaluator alone.

| Evaluator | Key moves found |
| --- | ---: |
| full | 3/3 |
| no_material | 3/3 |
| no_siege | 2/3 (misses the siege step) |
| no_escape | 3/3 |
| no_castle | 2/3 (misses the ring denial) |
| no_shield | 3/3 |
| none (zero eval) | 0/3 |

The pattern is the intended one: removing a component only loses the
position that component decides, and the zero evaluator loses all three.
`no_material`, `no_escape` and `no_shield` still pass because their ideas
are not the deciding factor on any suite position; their value is measured
in the self-play ablation instead.

A second, exact comparison is the hand-computed opening decomposition,
asserted in `tests/test_attack.py`: material 0 (opening counts), siege 0,
escape 200 (edge distance 4 plus four defender-blocked rays), castle 0
(king in the castle), shield -120 (the opening defender cross).

## Failure Case: The Shallow-Horizon Escape Race

The first self-play runs (0.15 s / depth 3) ended in an identical 14-ply
defender win for every variant, including the zero evaluator.  The game log
shows why: the defenders cleared the west route and the king reached (4,2),
where it held two one-move escapes at once, south along column 2 and west
along row 4.  At depth 3 the attacker sees that every reply loses, so all
moves tie on the mate score and the choice degenerates.  Two lessons came
out of this:

- An ablation setting whose horizon is shorter than the escape race cannot
  distinguish evaluators.  The self-play settings were raised to 0.4 s /
  depth 5 and 0.6 s / depth 6 for the pilot, and later replaced by the
  deterministic depth-pinned grid described below.
- The evaluator needed an explicit term for "king near the edge with
  several uncovered routes", which is the multi-escape penalty above.

## Failure Case: The Siege Lure Into The Defender Cross

The first depth-5 self-play run exposed a second defect: the full evaluator
lost in eight plies while its `no_material` ablation won both games.  The
log shows attackers stepping next to the king into the defender cross
((3,8)-(3,4), then (8,5)-(4,5)); each stepper was sandwich-captured one
ply later, the captured square opened the king's north route, and the king
ran west along row 2 to the edge.  The cause was the siege bonus paying
+140 for an adjacent attacker even when the defender could sandwich that
attacker on the next move: inside the depth-5 window the line "approach,
get captured, approach again" shows a leaf with siege progress and only one
lost piece, so the lure looked profitable.  The fix is the hanging-attacker
discount described above, unit-tested by
`test_hanging_adjacent_attacker_gets_no_siege_bonus`.  Lesson recorded for
the report: in capture-heavy asymmetric games every proximity feature needs
a safety check, otherwise the evaluator rewards the opponent's captures.

## Failure Case: The Perpendicular Siege Plateau

The first midgame ablation start (king on an ordinary square, one supported
attacker adjacent) drew at the 300-ply cap.  The move log shows the attacker
adding a second attacker perpendicular to the first: the old siege term
counted any two adjacent attackers as full progress, so the score plateaued
with the threat bonus gone and no gradient towards the opposite-side pair
that actually captures.  Fix: on ordinary squares progress is the maximum
covered count over the two axes, locked by
`test_ordinary_square_siege_respects_opposite_side_geometry`.  Lesson: a
progress feature must mirror the capture geometry exactly, otherwise the
evaluator pays for configurations that can never finish.

## Self-Play Ablation

Each variant plays the attacker side against a fixed baseline defender
(plain search, no evaluator).  The grid crosses two starts with a
depth-2 setting whose 1.0 s budget carries a wide margin over the measured
0.4 s per-move cost, so the capped depth always completes and games are
reproducible; a `--deep-drill` spot check repeats four key variants on the
drill at depth 3 (12 s budget over an 8 s cost, 80-ply cap):

- Opening: full rules, searched baseline, ordering on both sides.
- Midgame conversion drill: king in the castle behind a full defender
  cross; the baseline plays its first legal non-king move and the
  attacker's ordering is disabled.  Every castle side needs a capture
  against the king before an attacker can stand on it, so the surround
  lies beyond the shallow horizon and only the evaluation gradient
  converts.  The drill restrictions are deliberate: with full rules the
  passive baseline's first king step creates two one-move escapes at once
  (no evaluator can cover both), and with ordering on even the zero
  evaluator converts, because approaching the king is exactly what the
  ordering rewards.  Two earlier drill starts failed and are documented in
  `midgame_board()`.

Reproducibility lesson: a pilot grid used 0.4 s / 0.6 s budgets, which sit
exactly at the depth-2 cost, so whether depth 2 completed depended on
machine load and identical evaluators produced different outcomes across
runs (archived in `experiments/attack_ablation_wallclock_log.txt`).  Budgets
must either match the release clock (and accept noise) or carry a margin
that pins the completed depth; this grid chooses the latter.

Two baselines are used:

- Passive baseline (`--defender-order` off): the defender picks the first
  legal move that does not lose inside its horizon.  Measures how reliably
  and how fast each evaluator converts its advantage.
- March baseline (`--defender-order` on, archived in
  `experiments/attack_ablation_march.csv`): the defender's king-edge move
  ordering accidentally turns it into a coordinated king-march bot, which
  stress-tests escape defence at shallow depth.

Passive baseline, deterministic grid (winner / plies per game):

| Variant | Opening d2 | Drill d2 | Drill d3 |
| --- | --- | --- | --- |
| full | A / 27 | A / 27 | A / 27 |
| no_material | A / 105 | draw / 46 | draw / 33 |
| no_siege | A / 27 | draw / 46 | draw / 33 |
| no_escape | A / 25 | A / 29 | - |
| no_castle | A / 27 | A / 27 | - |
| no_shield | A / 27 | A / 27 | - |
| none | A / 25 | draw / 9 | draw / 9 |

Headline: the two axes tell two different stories.

- Opening (ordering on): every variant, including the zero evaluator,
  converts against the passive baseline, because at depth 2 the
  approach-the-king ordering plus terminal detection is already enough.
  Conversion speed still isolates `material`: without it the win takes
  105 plies instead of 27.
- Drill (ordering off): only evaluators that keep both `siege` and
  `material` convert (full, no_escape, no_castle, no_shield); removing
  either stalls into a draw, and the zero evaluator repeats into a draw
  in 9 plies.  The depth-3 spot check confirms the same split.  So beyond
  the search horizon it is the static evaluation, not the ordering, that
  finishes a siege.

March baseline (wall-clock pilot, archived in
`experiments/attack_ablation_march.csv`; budgets sat at the depth cost, so
treat these as stress evidence rather than reproducible measurements):

| Variant | Game 1 | Game 2 |
| --- | --- | --- |
| full | D / 20 | D / 20 |
| no_material | draw / 57 | D / 62 |
| no_siege | D / 20 | D / 22 |
| no_escape | D / 20 | D / 20 |
| no_castle | draw / 23 | draw / 17 |
| no_shield | D / 20 | draw / 17 |
| none | D / 14 | D / 14 |

No evaluator stops the coordinated march at these shallow settings, but the
evaluators survive longer than the zero baseline (14 plies) and two of them
even draw.  This table is evidence about the search horizon rather than
about single components: member 2's updated benchmark puts three plies
from the opening at about 1.2 s even after the fast transition path, so
with 0.4-0.6 s per move the opening completes only about two plies, a
six-ply king run stays invisible to the search, and only the static
escape penalties oppose it.  Re-running this axis with the real
defender and the release time budget is the top integration follow-up.

Reproduce with:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 experiments/attack_ablation.py --deep-drill --csv experiments/attack_ablation.csv
PYTHONDONTWRITEBYTECODE=1 python3 experiments/attack_ablation.py --defender-order --csv experiments/attack_ablation_march.csv
PYTHONDONTWRITEBYTECODE=1 python3 experiments/attack_tuning.py
```

## Weight Sensitivity

`experiments/attack_tuning.py` scales the three siege weights by 1.0 / 1.4 /
0.7 and re-measures the suite plus one game per start at the deterministic
depth-2 setting (CSV: `experiments/attack_tuning.csv`):

| Siege scale | Suite full | Opening | Drill |
| --- | --- | --- | --- |
| 1.0 (default) | 3/3 | A / 27 | A / 27 |
| 1.4 | 3/3 | draw / 300 | A / 27 |
| 0.7 | 3/3 | A / 25 | A / 27 |

Overpaying the siege (1.4) stalls the opening into a 300-ply draw: the
adjacency bonus outweighs escape coverage and material safety, so the
attacker sieges instead of finishing.  Underpaying (0.7) gains two plies on
the opening axis and nothing on the drill.  The adoption rule (clear win on
both starts, no suite loss) keeps the default weights; the sensitivity
check itself is the evidence that the weights sit in a stable region
rather than on a cliff.

## Integration Check

With `attack.py` in place, `player.py` picks `evaluate_attack` up through its
optional import, so the release entry point now plays with the attacker
evaluator.  An earlier build, where the defender side still had no evaluator,
finished one complete official-referee game with "Attackers won" after 12
rounds in 33 wall-clock seconds for both sides together.  That result predates
member 4's defender, so it must not be quoted as the final integration result.
On the current merged code, official self-play with both evaluators finishes
with the defender winning in 4 rounds on this machine; see member 4's
`defense-notes.md` for the latest controlled results.

## Pending Follow-ups

- Re-run the self-play ablation against member 4's `evaluate_defense` instead
  of the no-evaluator baseline; member 4's current controlled results are in
  `experiments/defense_*.csv` and member 5 should combine both datasets.
- Measure the achieved search depth and node count with the real evaluator
  together with member 2: measured per-move cost from the opening is about
  0.4 s at depth 2, 8.2 s at depth 3 and over 60 s at depth 4, so the
  release 1.5 s allowance only completes depth 2 in the opening.  Leaf cost
  and ordering are the joint optimisation targets with member 2.
- Tune the all-or-nothing hanging discount (currently a binary check)
  against member 4's real defender; the discount itself is implemented and
  locked by `test_hanging_adjacent_attacker_gets_no_siege_bonus`, but its
  strictness has not been measured against a defending evaluator.
- Hand the experiment harness to member 5 so it can share `match.py` and the
  shared experiment log.

## Draft Report Paragraph (attacker theory, about 180 words)

The attacker evaluator is a hand-crafted static function that compresses the
asymmetric goals of Tablut into five weighted features.  A siege feature
measures progress towards the surround the king's current square requires
(four attackers in the castle, three beside it, two elsewhere) and adds a
threat bonus one move before completion.  An escape feature treats the four
orthogonal rays from the king to the board edge as escape routes: rays
blocked by attackers score positively, open rays are penalised in proportion
to how short the remaining run is, and every open ray is penalised again
once the king is within two steps of the edge, because near the edge each
open ray is a one-move win.  A castle feature rewards denying the four
squares around the empty castle, a shield feature punishes defenders parked
next to the king that enable counter-captures, and a material feature tracks
piece counts relative to the opening.  Component weights were validated by
position tests and by ablation self-play.
