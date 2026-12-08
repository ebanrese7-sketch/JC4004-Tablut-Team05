# Attacker Section — Draft For The Team Report (Member 3)

Status: draft, pending reconciliation with the merged defender.  Member 5 merges this into the shared
report.  Working evidence lives in `report/attack-notes.md`; raw data in
`experiments/attack_ablation.csv` and `experiments/attack_tuning.csv`.

## 1. Theoretical Basis (about 180 words)

The attacker evaluator is a hand-crafted static function that compresses the
asymmetric goals of Tablut into five weighted features.  A siege feature
measures progress towards the surround the king's current square requires
(four attackers in the castle, three beside it, two on opposite sides
elsewhere, so perpendicular adjacency earns no progress) and adds a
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

## 2. Implementation And Interface

`tablut_bot/attack.py` exposes `evaluate_attack(board) -> float`, written
from the attacker's viewpoint and consumed by member 2's
`choose_move(..., evaluate=...)` at leaf nodes only.  The function is pure
static analysis (one board scan plus a few ray walks, no move generation);
2000 opening evaluations cost about 0.03 s, so leaf cost is negligible
against move generation.  Scores stay far below the search's mate constant,
so forced wins and losses always outrank the heuristic.  Terminal boards
return +/-900000 with the correct sign even if a caller mis-wires the
callback.  `attack_components()` and `make_evaluator(enabled)` expose the
five terms individually so tests and ablations can switch single ideas off.
`player.py` imports the evaluator through an optional import, so the module
plugs into the release entry point without touching member 2's code.

## 3. Experimental Method

Three layers of evidence, all reproducible from
`experiments/attack_ablation.py`:

1. Position suite: three curated attacker-to-move positions, each decided
   by exactly one idea (block a one-step edge run, step into the siege,
   deny the castle ring).  One-ply search with move ordering disabled
   isolates the evaluator.
2. Self-play ablation: seven evaluator variants (full, five
   leave-one-out, zero) play the attacker against a fixed no-evaluator
   defender baseline.  Two baselines: passive (ordering off) measures
   conversion speed; march (ordering on, whose king-edge ordering
   accidentally builds a king-march bot) stress-tests escape defence.
   The grid pins the completed depth with a budget margin (a wall-clock
   pilot whose budget sat at the depth cost flipped outcomes with machine
   load), and adds a midgame conversion drill (king in the castle behind a
   defender cross; the baseline plays first legal non-king moves and the
   attacker's ordering is disabled, so only the evaluation gradient can
   finish the four-side surround) plus a depth-3 drill spot check:
   18 games per baseline.
3. Integration check: one full game under the official referee with the
   release `Player` on both sides.

## 4. Results

Position suite: full 3/3; each leave-one-out variant misses exactly the
position its removed component decides (`no_siege` 2/3, `no_castle` 2/3);
zero evaluator 0/3.  The opening decomposition is hand-computed and locked
by unit tests (material 0, siege 0, escape 200, castle 0, shield -120).

Passive baseline, deterministic grid (winner / plies):

| Variant | Opening d2 | Drill d2 | Drill d3 |
| --- | --- | --- | --- |
| full | A / 27 | A / 27 | A / 27 |
| no_material | A / 105 | draw / 46 | draw / 33 |
| no_siege | A / 27 | draw / 46 | draw / 33 |
| no_escape | A / 25 | A / 29 | - |
| no_castle | A / 27 | A / 27 | - |
| no_shield | A / 27 | A / 27 | - |
| none | A / 25 | draw / 9 | draw / 9 |

The two axes separate two effects.  With ordering on (opening) even the
zero evaluator converts at depth 2, because the approach-the-king ordering
plus terminal detection suffices against a passive opponent; conversion
speed still isolates `material` (105 plies without it versus 27).  With
ordering off (drill) only evaluators keeping both `siege` and `material`
finish the surround; removing either, or using no evaluator, draws.  The
depth-3 spot check confirms the split, so beyond the search horizon the
static evaluation is what converts.

Weight sensitivity: scaling the siege weights by 1.4 stalls the opening
into a 300-ply draw (siege overpaid against escape coverage and material
safety); 0.7 gains two plies on one axis only.  The default weights are
kept under a "clear win on both starts" adoption rule.

Integration: an earlier build in which the defender side still used no
evaluator finished "Attackers won" after 12 rounds in 33 s total. After member
4's defender was merged, the current official self-play with both evaluators
finishes with the defender winning in 4 rounds on this machine. The final
report must use the latest joint run rather than the earlier attacker-only
result; member 4's `defense-notes.md` records the current controlled evidence.

## 5. Testing Experience (failure cases that changed the design)

- Shallow-horizon escape race.  At 0.15 s / depth 3 every variant, including
  the zero evaluator, lost the identical 14-ply game: the king reached a
  square with two one-move escapes and all attacker replies tied on the
  mate score.  Lesson: an ablation whose horizon is shorter than the escape
  race cannot distinguish evaluators; settings were raised, and the
  evaluator gained an explicit multi-escape penalty for kings near the edge
  with several uncovered routes.
- Siege lure into the defender cross.  The first depth-5 run lost in eight
  plies while its `no_material` ablation won: the +140 adjacency bonus paid
  attackers for stepping into sandwich captures, and inside the search
  window "approach, get captured, approach again" looked profitable.  Fix:
  an adjacent attacker earns no siege credit when a defender slide can
  reach the empty square behind it (hanging check), unit-tested.  Lesson:
  in capture-heavy asymmetric games every proximity feature needs a safety
  check, otherwise the evaluator rewards the opponent's captures.
- A ray-walk bug in the hanging check (returning on the first non-defender
  blocker instead of continuing the other rays) made the discount almost
  inert; it was found by printing per-move score deltas, not by the win/loss
  record alone.  Lesson: component-level assertions catch defects that
  game outcomes hide.
- Perpendicular siege plateau.  A midgame start drew at the ply cap because
  the siege term paid full progress for two perpendicular adjacent
  attackers, although an ordinary square captures only between opposite
  sides; the score plateaued one move before a capture that never comes.
  Fix: progress on ordinary squares is the better-covered axis.  Lesson: a
  progress feature must mirror the capture geometry exactly.  The same
  investigation showed that ablation drills must disable move ordering,
  because the ordering heuristic (approach the king) otherwise substitutes
  for the evaluator and even the zero scorer converts.

## 6. Limitations And Integration Plan

The tables measure the attacker against a weak fixed opponent, not against
member 4's defender.  Member 4's current controlled results are in
`experiments/defense_*.csv`; member 5 should combine both datasets for the
final report.
Measured per-move cost with the real evaluator is about 0.4 s at depth 2,
8.2 s at depth 3 and over 60 s at depth 4 from the opening, so the release
1.5 s allowance completes only depth 2 there; a six-ply king march stays
invisible to search and only static escape penalties oppose it.  Leaf cost
and opening move ordering are joint follow-ups with member 2.  Weights are
hand-tuned on the scale "one attacker = 100" and were checked for
sensitivity, not optimised against a strong defender.
