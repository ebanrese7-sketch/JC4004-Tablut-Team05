"""Attacker-side static evaluation for member 3.

The search module calls :func:`evaluate_attack` on leaf positions that are
not yet terminal.  Scores are written from the attacker's viewpoint: a
positive value means the position favours the attackers.  The function is
pure static analysis -- it never generates moves -- so it stays cheap
enough to be called on every leaf of the alpha-beta tree.

The score is a sum of five named components so that ablation experiments
can switch single ideas off:

- ``material``: piece counts relative to the official opening.
- ``siege``: progress towards the surround the king currently requires.
- ``escape``: king distance to the edge and blocked escape rays.
- ``castle``: control of the four squares around the empty castle.
- ``shield``: defenders parked next to the king that enable counter-captures.
"""

from __future__ import annotations

from typing import Callable, Dict, Optional, Sequence, Tuple

Board = Sequence[Sequence[str]]

DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))
CASTLE = (4, 4)
CASTLE_RING = ((3, 4), (5, 4), (4, 3), (4, 5))

START_ATTACKERS = 16
START_DEFENDERS = 8

WEIGHT_ATTACKER = 100.0
WEIGHT_DEFENDER = 120.0
WEIGHT_SIEGE_ADJACENT = 140.0
WEIGHT_SIEGE_THREAT = 250.0
WEIGHT_SIEGE_NEAR = 25.0
NEAR_DISTANCE = 2
NEAR_CAP = 6
WEIGHT_KING_EDGE_DISTANCE = 30.0
WEIGHT_RAY_BLOCK_ATTACKER = 60.0
WEIGHT_RAY_BLOCK_DEFENDER = 20.0
WEIGHT_RAY_OPEN = 90.0
WEIGHT_MULTI_ESCAPE = 120.0
MULTI_ESCAPE_EDGE = 2
WEIGHT_CASTLE_RING_ATTACKER = 45.0
WEIGHT_CASTLE_RING_DEFENDER = 30.0
WEIGHT_KING_SHIELD = 30.0

# Terminal bounds stay inside search.MAX_EVAL_SCORE and far below the
# search mate score, so a real win always outranks a heuristic score.
TERMINAL_ATTACKER_WIN = 900_000.0
TERMINAL_DEFENDER_WIN = -900_000.0

COMPONENTS = ("material", "siege", "escape", "castle", "shield")


def king_surround_requirement(row: int, col: int) -> int:
    """Return how many attackers the king capture needs on this square."""
    if (row, col) == CASTLE:
        return 4
    if abs(row - CASTLE[0]) + abs(col - CASTLE[1]) == 1:
        return 3
    return 2


def _material_term(attackers: Sequence[Tuple[int, int]], defenders: Sequence[Tuple[int, int]]) -> float:
    """Value piece counts relative to the opening, attacker viewpoint."""
    return (
        WEIGHT_ATTACKER * (len(attackers) - START_ATTACKERS)
        - WEIGHT_DEFENDER * (len(defenders) - START_DEFENDERS)
    )


def _defender_can_reach(
    board: Board,
    king: Tuple[int, int],
    row: int,
    col: int,
) -> bool:
    """Return whether a defender or the king can slide to the empty square."""
    king_row, king_col = king
    if abs(row - king_row) + abs(col - king_col) == 1:
        return True
    for dr, dc in DIRECTIONS:
        next_row = row + dr
        next_col = col + dc
        while 0 <= next_row < len(board) and 0 <= next_col < len(board[next_row]):
            piece = board[next_row][next_col]
            if piece == "X":
                # Defenders travel through the empty castle.
                next_row += dr
                next_col += dc
                continue
            if piece != ".":
                if piece in ("D", "K"):
                    return True
                break
            next_row += dr
            next_col += dc
    return False


def _is_hanging_attacker(
    board: Board,
    king: Tuple[int, int],
    row: int,
    col: int,
) -> bool:
    """Return whether an enemy can sandwich this attacker next turn.

    The pattern is one enemy piece on one axis side and an empty, reachable
    square on the other: the enemy completes the sandwich by sliding there.
    """
    for dr, dc in DIRECTIONS:
        near_row, near_col = row + dr, col + dc
        far_row, far_col = row - dr, col - dc
        if not 0 <= near_row < len(board) or not 0 <= near_col < len(board[near_row]):
            continue
        if not 0 <= far_row < len(board) or not 0 <= far_col < len(board[far_row]):
            continue
        if board[near_row][near_col] == "." and board[far_row][far_col] in {"D", "K", "X"}:
            if _defender_can_reach(board, king, near_row, near_col):
                return True
    return False


def _siege_term(
    board: Board,
    king: Tuple[int, int],
    attackers: Sequence[Tuple[int, int]],
) -> float:
    """Reward surrounding progress against the requirement of the square."""
    king_row, king_col = king
    covered = set()
    near = 0

    for row, col in attackers:
        distance = abs(row - king_row) + abs(col - king_col)
        if distance == 1:
            # An overextended attacker that can be sandwiched next turn is
            # not siege progress; paying for it lures pieces into the
            # defender cross.
            if not _is_hanging_attacker(board, king, row, col):
                covered.add((row - king_row, col - king_col))
        elif distance <= NEAR_DISTANCE:
            # A hanging approach piece is temporary, so it is not support.
            if not _is_hanging_attacker(board, king, row, col):
                near += 1

    requirement = king_surround_requirement(king_row, king_col)
    if requirement == 2:
        # An ordinary square captures the king only between two opposite
        # attackers, so perpendicular adjacency is not progress: counting
        # it plateaus the score one move before a capture that never comes.
        progress = max(
            len(covered & {(-1, 0), (1, 0)}),
            len(covered & {(0, -1), (0, 1)}),
        )
    else:
        # Beside the castle the castle square itself can never hold an
        # attacker, so covered sides are exactly the required three or four.
        progress = len(covered)
    term = WEIGHT_SIEGE_ADJACENT * progress
    if progress == requirement - 1:
        # One attacker move away from a capture the search can finish.
        term += WEIGHT_SIEGE_THREAT
    term += WEIGHT_SIEGE_NEAR * min(near, NEAR_CAP)
    return term


def _escape_term(board: Board, king: Tuple[int, int]) -> float:
    """Keep the king away from the edge and cover its escape rays."""
    king_row, king_col = king
    height = len(board)
    width = len(board[0]) if board else 0
    edge = min(king_row, height - 1 - king_row, king_col, width - 1 - king_col)
    term = WEIGHT_KING_EDGE_DISTANCE * edge
    open_rays = 0

    for dr, dc in DIRECTIONS:
        row = king_row + dr
        col = king_col + dc
        free = 0
        blocker = None
        while 0 <= row < height and 0 <= col < width:
            piece = board[row][col]
            if piece in ("A", "D"):
                blocker = piece
                break
            # The castle and the king square never block an escape ray:
            # the king may travel through the castle.
            free += 1
            row += dr
            col += dc

        # Every empty square in front of the king along a ray is a step of
        # the escape run, whether or not the ray is blocked further out.
        term -= WEIGHT_RAY_OPEN * min(free, 4)
        if blocker == "A":
            if _is_hanging_attacker(board, king, row, col):
                # A blocker that dies next turn only blocks for one move.
                term += WEIGHT_RAY_BLOCK_DEFENDER
            else:
                term += WEIGHT_RAY_BLOCK_ATTACKER
        elif blocker == "D":
            term += WEIGHT_RAY_BLOCK_DEFENDER
        else:
            open_rays += 1

    if edge <= MULTI_ESCAPE_EDGE:
        # Near the edge every open ray is a one-move win threat, and one
        # attacker can only cover one of them.
        term -= WEIGHT_MULTI_ESCAPE * open_rays
    return term


def _castle_term(
    king: Tuple[int, int],
    attackers: set,
    defenders: set,
) -> float:
    """Reward denying the castle ring while the king is away from it."""
    if king == CASTLE or king in CASTLE_RING:
        # Beside the king the ring squares are already scored by the siege.
        return 0.0

    term = 0.0
    for square in CASTLE_RING:
        if square in attackers:
            term += WEIGHT_CASTLE_RING_ATTACKER
        elif square in defenders:
            term -= WEIGHT_CASTLE_RING_DEFENDER
    return term


def _shield_term(king: Tuple[int, int], defenders: Sequence[Tuple[int, int]]) -> float:
    """Punish defenders next to the king that enable counter-captures."""
    king_row, king_col = king
    return -WEIGHT_KING_SHIELD * sum(
        1
        for row, col in defenders
        if abs(row - king_row) + abs(col - king_col) == 1
    )


def attack_components(board: Board) -> Dict[str, float]:
    """Return the named score components for one board."""
    king = None
    attackers = []
    defenders = []

    for row_index, line in enumerate(board):
        for col_index, piece in enumerate(line):
            if piece == "K":
                king = (row_index, col_index)
            elif piece == "A":
                attackers.append((row_index, col_index))
            elif piece == "D":
                defenders.append((row_index, col_index))

    if king is None:
        return {
            name: (TERMINAL_ATTACKER_WIN if name == "material" else 0.0)
            for name in COMPONENTS
        }
    if len(attackers) < 2:
        return {
            name: (TERMINAL_DEFENDER_WIN if name == "material" else 0.0)
            for name in COMPONENTS
        }

    return {
        "material": _material_term(attackers, defenders),
        "siege": _siege_term(board, king, attackers),
        "escape": _escape_term(board, king),
        "castle": _castle_term(king, set(attackers), set(defenders)),
        "shield": _shield_term(king, defenders),
    }


def evaluate_attack(board: Board) -> float:
    """Score one non-terminal or terminal board from the attacker view."""
    return sum(attack_components(board).values())


def make_evaluator(enabled: Optional[Sequence[str]] = None) -> Callable[[Board], float]:
    """Build an evaluator that sums only the selected components.

    Used by the ablation experiments; ``enabled=None`` keeps every component.
    """
    names = COMPONENTS if enabled is None else tuple(enabled)
    unknown = [name for name in names if name not in COMPONENTS]
    if unknown:
        raise ValueError(f"Unknown components: {unknown}")

    def evaluate(board: Board) -> float:
        components = attack_components(board)
        return sum(components[name] for name in names)

    return evaluate
