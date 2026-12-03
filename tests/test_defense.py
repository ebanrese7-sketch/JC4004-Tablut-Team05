"""Member 4 checks on completed board positions and on the public Player."""
from copy import deepcopy
from math import isfinite
import unittest

from probe_support import official_board
from Team05 import Player
from tablut_bot.defense import _guard_in_danger, _king_in_danger, evaluate_defense
from tablut_bot.rules import after_move, legal_moves


def position(king, attackers, defenders=()):
    board = [["."] * 9 for _ in range(9)]
    board[4][4] = "X"
    board[king[0]][king[1]] = "K"
    for pieces, symbol in ((attackers, "A"), (defenders, "D")):
        for row, col in pieces:
            board[row][col] = symbol
    return board


def escape_board():
    return position((2, 2), [(1, 6), (7, 7)], [(2, 1), (2, 3), (3, 2)])


def referee_after(board, side, move):
    game = official_board()
    game.board = deepcopy(board)
    if not game.make_move(side, move):
        raise AssertionError(f"Official referee rejected {move}")
    return game


class DefenseTests(unittest.TestCase):
    def test_opening_does_not_leave_guard_exposed_for_small_mobility_gain(self):
        board = after_move(official_board().board, True, [[0, 3], [1, 3]])
        expose = after_move(board, False, [[3, 4], [3, 3]])
        protect = after_move(board, False, [[2, 4], [2, 2]])
        self.assertTrue(_guard_in_danger(expose, 2, 4))
        self.assertGreater(evaluate_defense(protect), evaluate_defense(expose))

    def test_guard_risk_matches_every_legal_reply_on_special_squares(self):
        cases = [
            # Empty castle may act as the opposite support.
            (position((6, 6), [(2, 6), (7, 7)], [(4, 5)]), (4, 5), True),
            # A full siege makes the occupied throne hostile to its guard.
            (position((4, 4), [(4, 3), (3, 4), (5, 4), (4, 8)], [(4, 5)]), (4, 5), True),
            (position((4, 4), [(4, 3), (3, 4), (4, 8)], [(4, 5)]), (4, 5), False),
            # Landing on the empty castle is illegal.
            (position((6, 6), [(4, 6), (3, 4)], [(4, 5)]), (4, 5), False),
            # Captures along an edge still work.
            (position((6, 6), [(0, 1), (4, 3)], [(0, 2)]), (0, 2), True),
        ]
        for board, (r, c), expected in cases:
            with self.subTest(board=board):
                captured = any(referee_after(board, True, move).board[r][c] == "."
                               for move in legal_moves(board, True))
                self.assertEqual(captured, expected)
                self.assertEqual(_guard_in_danger(board, r, c), captured)

    def test_public_player_escapes_to_any_of_the_four_edges(self):
        board = escape_board()
        for _ in range(4):
            original = deepcopy(board)
            game = referee_after(board, False, Player().play_defender(board))
            self.assertEqual(board, original)
            self.assertTrue(game.check_if_game_over(True))
            self.assertEqual(game.winner, "D")
            board = [list(row) for row in zip(*board[::-1])]

    def test_only_king_escape_wins_and_terminal_precedence(self):
        board = escape_board()
        won = after_move(board, False, [[2, 2], [0, 2]])
        other = after_move(board, False, [[2, 1], [0, 1]])
        self.assertGreater(evaluate_defense(won), evaluate_defense(other))
        other[7][7] = "."
        self.assertEqual(evaluate_defense(other), evaluate_defense(won))
        other[2][2] = "."
        self.assertLess(evaluate_defense(other), evaluate_defense(board))

    def test_clear_lane_beats_blocked_lane_at_same_edge_distance(self):
        open_board = escape_board()
        closed = after_move(open_board, True, [[1, 6], [1, 2]])
        escape = [[2, 2], [0, 2]]
        self.assertIn(escape, legal_moves(open_board, False))
        self.assertNotIn(escape, legal_moves(closed, False))
        self.assertGreater(evaluate_defense(open_board), evaluate_defense(closed))

    def test_guard_can_open_escape_through_vacant_castle(self):
        board = position((4, 2), [(0, 0), (8, 8)], [(3, 2), (5, 2), (4, 1), (4, 5)])
        opened = after_move(board, False, [[4, 5], [5, 5]])
        self.assertIn([[4, 2], [4, 8]], legal_moves(opened, False))
        self.assertNotIn([[4, 2], [4, 4]], legal_moves(opened, False))
        self.assertGreater(evaluate_defense(opened), evaluate_defense(board))

    def test_open_turning_route_with_no_immediate_exit(self):
        board = position((4, 4), [(0, 5), (7, 6)], [(3, 4), (4, 3), (5, 4), (4, 6)])
        closed = after_move(board, True, [[7, 6], [7, 5]])
        opened = after_move(board, True, [[7, 6], [7, 7]])
        turn = [[4, 4], [4, 5]]
        for layout in (opened, closed):
            king_moves = [m for m in legal_moves(layout, False) if m[0] == [4, 4]]
            self.assertEqual(king_moves, [turn])
        escape = [[4, 5], [8, 5]]
        self.assertIn(escape, legal_moves(after_move(opened, False, turn), False))
        self.assertNotIn(escape, legal_moves(after_move(closed, False, turn), False))
        self.assertGreater(evaluate_defense(opened), evaluate_defense(closed))

    def test_threat_matches_official_attacker_replies(self):
        fixtures = [
            ((4, 4), [(3, 4), (4, 3), (5, 4), (4, 8)], [], True),
            ((4, 4), [(3, 4), (4, 3), (4, 8)], [], False),
            ((4, 5), [(3, 5), (5, 5), (4, 8)], [], True),
            ((4, 5), [(3, 5), (5, 5), (4, 8)], [(4, 7)], False),
            ((2, 2), [(2, 1), (6, 3)], [], True),
            ((2, 2), [(2, 1), (6, 3)], [(4, 3)], False),
            # Attacker slides through X to reach the capture landing square.
            ((3, 5), [(2, 5), (4, 2)], [], True),
            # Two attackers on the same side cannot act as opposite supports.
            ((3, 3), [(3, 1), (3, 2)], [], False),
        ]
        for king, attackers, defenders, expected in fixtures:
            with self.subTest(king=king, attackers=attackers, defenders=defenders):
                board = position(king, attackers, defenders)
                captured = any(referee_after(board, True, m).board[king[0]][king[1]] != "K"
                               for m in legal_moves(board, True))
                self.assertEqual(captured, expected)
                self.assertEqual(_king_in_danger(board, *king), captured)

    def test_survival_outweighs_open_lanes_and_is_read_only(self):
        board = position((3, 3), [(3, 1), (6, 3)])
        exposed = after_move(board, False, [[3, 3], [3, 2]])
        safe = after_move(board, False, [[3, 3], [2, 3]])
        self.assertTrue(referee_after(exposed, True, [[6, 3], [3, 3]]).check_if_game_over(False))
        before = deepcopy(safe)
        self.assertGreater(evaluate_defense(safe), evaluate_defense(exposed))
        self.assertTrue(isfinite(evaluate_defense(safe)))
        self.assertEqual(evaluate_defense(safe), evaluate_defense([list(r) for r in zip(*safe)]))
        self.assertEqual(safe, before)
