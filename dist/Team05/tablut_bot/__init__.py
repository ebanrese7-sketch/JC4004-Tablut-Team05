"""Team 05 Tablut rules package."""

from .player import Player
from .rules import (
    after_move,
    apply_legal_move,
    is_legal_move,
    legal_moves,
    outcome,
    state_key,
)

__all__ = [
    "Player",
    "legal_moves",
    "is_legal_move",
    "after_move",
    "apply_legal_move",
    "outcome",
    "state_key",
]
