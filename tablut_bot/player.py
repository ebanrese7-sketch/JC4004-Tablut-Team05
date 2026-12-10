"""Tournament ``Player`` backed by the search module."""

from time import perf_counter

from .rules import Board, Move, apply_legal_move, legal_moves, state_key
from .search import choose_move

try:
    from .attack import evaluate_attack
except ImportError:
    evaluate_attack = None

try:
    from .defense import evaluate_defense
except ImportError:
    evaluate_defense = None


# The defender first sees the board after the opening attacker move.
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


def _follows_official_opening(key):
    return any(
        state_key(apply_legal_move(OPENING, move), False) == key
        for move in legal_moves(OPENING, True)
    )


class Player:
    """Select moves within the official whole-game time budget."""

    TOTAL_SECONDS = 60.0
    RESERVE_SECONDS = 2.0
    MAX_MOVE_SECONDS = 1.5
    PLANNED_MOVES = 20

    def __init__(self):
        self.remaining_seconds = self.TOTAL_SECONDS
        self.seen_positions = set()

    def play_attacker(self, board: Board) -> Move:
        return self._play(board, True, evaluate_attack)

    def play_defender(self, board: Board) -> Move:
        return self._play(board, False, evaluate_defense)

    @staticmethod
    def _fallback_move(board: Board, is_attacker: bool) -> Move:
        moves = legal_moves(board, is_attacker)
        if not moves:
            raise RuntimeError("No legal move is available")
        return [
            [moves[0][0][0], moves[0][0][1]],
            [moves[0][1][0], moves[0][1][1]],
        ]

    def _allowance(self) -> float:
        remaining = max(0.0, self.remaining_seconds - self.RESERVE_SECONDS)
        if remaining <= 0.0:
            return 0.0
        return min(self.MAX_MOVE_SECONDS, remaining / self.PLANNED_MOVES)

    def _play(self, board: Board, is_attacker: bool, evaluate) -> Move:
        start = perf_counter()
        try:
            key = state_key(board, is_attacker)
            if not is_attacker and not self.seen_positions and _follows_official_opening(key):
                self.seen_positions.add(state_key(OPENING, True))
            self.seen_positions.add(key)

            if self.remaining_seconds <= 0.0:
                move = self._fallback_move(board, is_attacker)
            else:
                deadline = start + self._allowance()
                try:
                    move = choose_move(
                        board, is_attacker, deadline, evaluate,
                        initial_seen=self.seen_positions,
                    )
                except Exception:
                    move = self._fallback_move(board, is_attacker)

            child = apply_legal_move(board, move)
            self.seen_positions.add(state_key(child, not is_attacker))
            return move
        finally:
            self.remaining_seconds -= perf_counter() - start
