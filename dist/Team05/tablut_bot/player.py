"""Tournament ``Player`` backed by the search module."""

from time import perf_counter

from .rules import Board, Move, legal_moves, state_key
from .search import choose_move

try:
    from .attack import evaluate_attack
except ImportError:
    evaluate_attack = None

try:
    from .defense import evaluate_defense
except ImportError:
    evaluate_defense = None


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
            self.seen_positions.add(state_key(board, is_attacker))
            if self.remaining_seconds <= 0.0:
                return self._fallback_move(board, is_attacker)
            deadline = start + max(0.0, self._allowance())
            try:
                return choose_move(
                    board,
                    is_attacker,
                    deadline,
                    evaluate,
                    initial_seen=self.seen_positions,
                )
            except Exception:
                return self._fallback_move(board, is_attacker)
        finally:
            self.remaining_seconds -= perf_counter() - start
