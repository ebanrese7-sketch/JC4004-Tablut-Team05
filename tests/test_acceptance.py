"""Independent acceptance tests owned by member 5 (role E).

Every fixture and expected value here is re-derived from the public interface
instead of reusing helpers from the rules, search, attack or defense tests, so
this module can serve as a second opinion on A/B/C/D's deliverables.
"""

import unittest
from time import perf_counter

from tablut_bot import (
    Player,
    after_move,
    is_legal_move,
    legal_moves,
    outcome,
    state_key,
)
from tablut_bot.search import choose_move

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


def opening():
    return [list(row) for row in OPENING]


def blank(*pieces):
    board = [["." for _ in range(9)] for _ in range(9)]
    for row, col, piece in pieces:
        board[row][col] = piece
    return board


class MovementAcceptanceTests(unittest.TestCase):
    def test_opening_move_counts(self) -> None:
        board = opening()

        self.assertEqual(len(legal_moves(board, True)), 80)
        self.assertEqual(len(legal_moves(board, False)), 56)

    def test_legal_move_moves_piece_and_clears_source(self) -> None:
        board = opening()

        result = after_move(board, True, [[0, 3], [0, 2]])

        self.assertEqual(result[0][2], "A")
        self.assertEqual(result[0][3], ".")

    def test_castle_is_passable_but_not_occupiable(self) -> None:
        board = blank((4, 2, "A"), (4, 4, "X"))

        self.assertTrue(is_legal_move(board, True, [[4, 2], [4, 6]]))
        self.assertFalse(is_legal_move(board, True, [[4, 2], [4, 4]]))

    def test_input_board_is_not_modified(self) -> None:
        board = opening()
        snapshot = [list(row) for row in board]

        legal_moves(board, True)
        legal_moves(board, False)
        after_move(board, True, [[0, 3], [0, 2]])

        self.assertEqual(board, snapshot)


class CaptureAcceptanceTests(unittest.TestCase):
    def test_normal_capture(self) -> None:
        board = blank((2, 2, "A"), (2, 4, "D"), (2, 5, "A"), (4, 4, "K"))

        result = after_move(board, True, [[2, 2], [2, 3]])

        self.assertEqual(result[2][3], "A")
        self.assertEqual(result[2][4], ".")

    def test_simultaneous_capture(self) -> None:
        board = blank(
            (0, 4, "A"),
            (2, 2, "A"),
            (2, 3, "D"),
            (2, 5, "D"),
            (2, 6, "A"),
            (4, 4, "K"),
        )

        result = after_move(board, True, [[0, 4], [2, 4]])

        self.assertEqual(result[2][3], ".")
        self.assertEqual(result[2][5], ".")
        self.assertEqual(result[2][4], "A")

    def test_king_capture_away_from_castle(self) -> None:
        board = blank((2, 2, "A"), (2, 3, "K"), (2, 5, "A"))

        result = after_move(board, True, [[2, 5], [2, 4]])

        self.assertEqual(result[2][3], ".")

    def test_king_capture_inside_castle(self) -> None:
        board = blank(
            (3, 4, "A"),
            (4, 2, "A"),
            (4, 4, "K"),
            (4, 5, "A"),
            (5, 4, "A"),
        )

        result = after_move(board, True, [[4, 2], [4, 3]])

        self.assertEqual(result[4][4], ".")

    def test_king_capture_next_to_castle(self) -> None:
        board = blank(
            (2, 6, "A"),
            (3, 5, "A"),
            (4, 4, "X"),
            (4, 5, "K"),
            (5, 5, "A"),
        )

        result = after_move(board, True, [[2, 6], [4, 6]])

        self.assertEqual(result[4][5], ".")

    def test_special_defender_next_to_surrounded_king(self) -> None:
        board = blank(
            (3, 4, "A"),
            (4, 1, "A"),
            (4, 3, "D"),
            (4, 4, "K"),
            (4, 5, "A"),
            (5, 4, "A"),
        )

        result = after_move(board, True, [[4, 1], [4, 2]])

        self.assertEqual(result[4][3], ".")

    def test_special_defender_survives_without_three_attackers(self) -> None:
        board = blank(
            (4, 1, "A"),
            (4, 3, "D"),
            (4, 4, "K"),
            (4, 5, "A"),
            (5, 4, "A"),
        )

        result = after_move(board, True, [[4, 1], [4, 2]])

        self.assertEqual(result[4][3], "D")


class OutcomeAcceptanceTests(unittest.TestCase):
    def test_king_reaching_edge_wins_for_defender(self) -> None:
        board = blank((1, 1, "K"), (8, 0, "A"), (8, 1, "A"))

        result = after_move(board, False, [[1, 1], [0, 1]])

        self.assertEqual(outcome(result, True, set()), "D")

    def test_one_remaining_attacker_wins_for_defender(self) -> None:
        board = blank((0, 0, "A"), (4, 4, "K"))

        self.assertEqual(outcome(board, True, set()), "D")

    def test_repeated_position_is_a_draw(self) -> None:
        board = opening()

        self.assertEqual(outcome(board, True, {state_key(board, True)}), "draw")

    def test_side_without_legal_moves_is_a_draw(self) -> None:
        board = blank(
            (0, 0, "A"),
            (0, 1, "D"),
            (1, 0, "D"),
            (0, 8, "A"),
            (0, 7, "D"),
            (1, 8, "D"),
            (4, 4, "K"),
        )

        self.assertEqual(legal_moves(board, True), [])
        self.assertEqual(outcome(board, True, set()), "draw")


class InterfaceAcceptanceTests(unittest.TestCase):
    def test_choose_move_returns_a_legal_pair(self) -> None:
        board = opening()

        move = choose_move(board, True, perf_counter() + 0.05)

        self.assertEqual(len(move), 2)
        self.assertEqual(len(move[0]), 2)
        self.assertEqual(len(move[1]), 2)
        self.assertTrue(all(isinstance(value, int) for value in move[0] + move[1]))
        self.assertTrue(is_legal_move(board, True, move))

    def test_malformed_and_out_of_bounds_moves_are_rejected(self) -> None:
        board = opening()
        bad_moves = (
            None,
            "bad",
            [],
            [[0, 0]],
            [[0, 0], [9, 0]],
            [[-1, 0], [0, 0]],
            [[0, 0], [0, 0]],
        )

        for move in bad_moves:
            with self.subTest(move=move):
                self.assertFalse(is_legal_move(board, True, move))

    def test_after_move_rejects_an_illegal_move(self) -> None:
        with self.assertRaises(ValueError):
            after_move(opening(), True, [[0, 0], [0, 1]])

    def test_expired_deadline_still_returns_a_legal_move_quickly(self) -> None:
        board = opening()
        start = perf_counter()

        move = choose_move(board, True, start - 1.0)

        self.assertTrue(is_legal_move(board, True, move))
        self.assertLess(perf_counter() - start, 0.5)

    def test_public_player_returns_a_legal_move(self) -> None:
        board = opening()
        player = Player()

        move = player.play_defender([list(row) for row in board])

        self.assertTrue(is_legal_move(board, False, move))
