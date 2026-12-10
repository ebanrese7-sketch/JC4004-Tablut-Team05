"""Iterative deepening alpha-beta search for member 2.

The public entry point is :func:`choose_move`.  Search is written from the
viewpoint of the side that owns the current ``Player`` instance: the root
position is always maximised, and terminal scores are therefore converted to
the root player's perspective before being propagated.
"""

from __future__ import annotations

import math
from time import perf_counter
from typing import Callable, Optional

from .rules import Board, Move, apply_legal_move, legal_moves, outcome, state_key


Evaluator = Callable[[Board], float]

# Terminal scores dominate every heuristic score produced by member 3/4.
MATE_SCORE = 1_000_000_000
MAX_EVAL_SCORE = 1_000_000
MAX_DEPTH = 6
DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))


class _SearchTimeout(Exception):
    """Raised internally when the absolute deadline has been reached."""


def _bounded_eval(board: Board, evaluate: Optional[Evaluator]) -> float:
    """Evaluate a board, returning zero when no evaluator exists or it fails."""
    if evaluate is None:
        return 0.0
    try:
        value = float(evaluate(board))
    except Exception:
        return 0.0
    if not math.isfinite(value):
        return 0.0
    return max(-MAX_EVAL_SCORE, min(MAX_EVAL_SCORE, value))


def _find_king(board: Board) -> tuple[int, int]:
    for row, line in enumerate(board):
        for col, piece in enumerate(line):
            if piece == "K":
                return row, col
    return 4, 4


def _edge_distance(row: int, col: int) -> int:
    return min(row, 8 - row, col, 8 - col)


def _captures_near_landing(
    board: Board,
    child: Board,
    move: Move,
    side: bool,
) -> int:
    """Count enemies removed by one move, checking only the landing square."""

    enemies = ("D", "K") if side else ("A",)
    landing_row, landing_col = move[1]
    captured = 0
    for dr, dc in DIRECTIONS:
        victim_row = landing_row + dr
        victim_col = landing_col + dc
        if 0 <= victim_row < len(board) and 0 <= victim_col < len(board[0]):
            if (
                board[victim_row][victim_col] in enemies
                and child[victim_row][victim_col] == "."
            ):
                captured += 1
    return captured


def _move_order_key(
    board: Board,
    is_attacker: bool,
    move: Move,
    child: Board,
) -> int:
    """Assign a coarse priority used only for move ordering.

    The score does not have to be an accurate evaluation.  It only needs to
    put promising moves early so that alpha-beta pruning is more effective.
    """

    start = move[0]
    end = move[1]
    piece = board[start[0]][start[1]]
    king_row, king_col = _find_king(board)
    priority = 0

    if piece == "K":
        priority = 100_000 - 1_000 * _edge_distance(end[0], end[1])
    elif is_attacker and piece == "A":
        distance = abs(end[0] - king_row) + abs(end[1] - king_col)
        priority = 80_000 - 1_000 * distance
    elif not is_attacker and piece == "D":
        distance = abs(end[0] - king_row) + abs(end[1] - king_col)
        priority = 50_000 - 1_000 * distance

    captured = _captures_near_landing(board, child, move, is_attacker)
    priority += 20_000 * captured
    return priority


def _terminal_score(
    winner: str,
    root_is_attacker: bool,
    depth: int,
) -> float:
    """Return a terminal score from the root player's viewpoint."""

    if winner == "draw":
        return 0.0
    root_wins = (winner == "A" and root_is_attacker) or (
        winner == "D" and not root_is_attacker
    )
    if root_wins:
        return MATE_SCORE + depth
    return -MATE_SCORE - depth


def _minimax(
    board: Board,
    is_attacker: bool,
    depth: int,
    alpha: float,
    beta: float,
    root_is_attacker: bool,
    seen: set,
    deadline: float,
    evaluate: Optional[Evaluator],
    order_moves: bool,
    pruning: bool,
) -> float:
    """Search one node and return its value from the root player's view."""

    if perf_counter() >= deadline:
        raise _SearchTimeout

    moves = legal_moves(board, is_attacker)
    result = outcome(board, is_attacker, seen, moves)
    if result is not None:
        return _terminal_score(result, root_is_attacker, depth)

    if depth <= 0:
        return _bounded_eval(board, evaluate)

    key = state_key(board, is_attacker)
    seen.add(key)

    successors: list[tuple[int, Move, Board]] = []
    for move in moves:
        if perf_counter() >= deadline:
            raise _SearchTimeout
        child = apply_legal_move(board, move)
        order_key = (
            _move_order_key(board, is_attacker, move, child)
            if order_moves
            else 0
        )
        successors.append(
            (order_key, move, child)
        )
    successors.sort(key=lambda item: item[0], reverse=True)

    maximizing = is_attacker == root_is_attacker
    best = float("-inf") if maximizing else float("inf")

    try:
        for _, _move, child in successors:
            score = _minimax(
                child,
                not is_attacker,
                depth - 1,
                alpha,
                beta,
                root_is_attacker,
                seen,
                deadline,
                evaluate,
                order_moves,
                pruning,
            )
            if maximizing:
                best = max(best, score)
                if pruning:
                    alpha = max(alpha, best)
            else:
                best = min(best, score)
                if pruning:
                    beta = min(beta, best)
            if pruning and beta <= alpha:
                break
    finally:
        seen.remove(key)

    return best


def _root_search(
    board: Board,
    is_attacker: bool,
    depth: int,
    deadline: float,
    evaluate: Optional[Evaluator],
    order_moves: bool,
    pruning: bool,
    initial_seen: Optional[set],
) -> tuple[Move, float]:
    """Complete one full-depth search from the root and return the best move."""

    seen = set(initial_seen) if initial_seen is not None else set()
    seen.add(state_key(board, is_attacker))
    moves = legal_moves(board, is_attacker)
    successors: list[tuple[int, Move, Board]] = []

    for move in moves:
        if perf_counter() >= deadline:
            raise _SearchTimeout
        child = apply_legal_move(board, move)
        order_key = (
            _move_order_key(board, is_attacker, move, child)
            if order_moves
            else 0
        )
        successors.append(
            (order_key, move, child)
        )
    successors.sort(key=lambda item: item[0], reverse=True)

    best_move = successors[0][1]
    best_score = float("-inf")

    for _, move, child in successors:
        if perf_counter() >= deadline:
            raise _SearchTimeout
        score = _minimax(
            child,
            not is_attacker,
            depth - 1,
            best_score if pruning else float("-inf"),
            float("inf"),
            is_attacker,
            seen,
            deadline,
            evaluate,
            order_moves,
            pruning,
        )
        if score > best_score:
            best_score = score
            best_move = move

    return best_move, best_score


def choose_move(
    board: Board,
    is_attacker: bool,
    deadline: float,
    evaluate: Optional[Evaluator] = None,
    order_moves: bool = True,
    pruning: bool = True,
    max_depth: int = MAX_DEPTH,
    initial_seen: Optional[set] = None,
) -> Move:
    """Choose a move for the current side.

    Iterative deepening always keeps the best move from the deepest completed
    search.  If the deadline expires before even depth one finishes, the first
    legal move is returned as a safe fallback.
    """

    moves = legal_moves(board, is_attacker)
    if not moves:
        raise ValueError("The referee should adjudicate a position without legal moves.")

    fallback = moves[0]
    best_move = fallback

    for depth in range(1, max(1, max_depth) + 1):
        if perf_counter() >= deadline:
            break
        try:
            move, score = _root_search(
                board,
                is_attacker,
                depth,
                deadline,
                evaluate,
                order_moves,
                pruning,
                initial_seen,
            )
        except _SearchTimeout:
            break
        best_move = move
        if score >= MATE_SCORE:
            break

    return [
        [best_move[0][0], best_move[0][1]],
        [best_move[1][0], best_move[1][1]],
    ]
