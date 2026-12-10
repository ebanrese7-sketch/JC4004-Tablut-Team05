"""Tests for the member 5 match harness."""

import csv
from pathlib import Path
import tempfile
import unittest

import match

from probe_support import official_initial_board


def empty_board():
    return [["." for _ in range(9)] for _ in range(9)]


class ReasonTests(unittest.TestCase):
    def test_king_on_edge_is_reported_as_escape(self) -> None:
        board = empty_board()
        board[0][4] = "K"
        board[0][0] = "A"
        board[8][8] = "A"

        self.assertEqual(match.classify_reason(board, "D", ""), "king_escaped")

    def test_missing_king_is_reported_as_capture(self) -> None:
        board = empty_board()
        board[0][0] = "A"
        board[8][8] = "A"

        self.assertEqual(match.classify_reason(board, "A", ""), "king_captured")

    def test_fewer_than_two_attackers_is_reported(self) -> None:
        board = empty_board()
        board[4][4] = "K"
        board[0][0] = "A"

        self.assertEqual(match.classify_reason(board, "D", ""), "attackers_reduced")

    def test_referee_log_has_priority(self) -> None:
        board = official_initial_board()

        self.assertEqual(
            match.classify_reason(board, "D", "Attackers exceeded time limit!"),
            "timeout",
        )
        self.assertEqual(
            match.classify_reason(board, "A", "Illegal move by Defenders!"),
            "illegal_move",
        )
        self.assertEqual(
            match.classify_reason(board, "A", "Exception caught for Defenders!"),
            "crash",
        )
        self.assertEqual(
            match.classify_reason(board, None, "Repeated position found"),
            "repetition",
        )
        self.assertEqual(
            match.classify_reason(board, None, "Player cannot move"),
            "no_legal_move",
        )


class RecordingPlayerTests(unittest.TestCase):
    def test_illegal_move_is_counted_and_returned(self) -> None:
        class BadPlayer:
            def play_attacker(self, board):
                return [[0, 0], [8, 8]]

        recorder = match.RecordingPlayer(BadPlayer())

        move = recorder.play_attacker(official_initial_board())

        self.assertEqual(move, [[0, 0], [8, 8]])
        self.assertEqual(recorder.moves, 1)
        self.assertEqual(recorder.illegal, 1)

    def test_crash_is_counted_and_reraised(self) -> None:
        class CrashingPlayer:
            def play_attacker(self, board):
                raise RuntimeError("boom")

        recorder = match.RecordingPlayer(CrashingPlayer())

        with self.assertRaises(RuntimeError):
            recorder.play_attacker(official_initial_board())
        self.assertEqual(recorder.crashes, 1)


class DepthTests(unittest.TestCase):
    def test_completed_search_depth_is_recorded(self) -> None:
        recorder = match.RecordingPlayer(match.VariantPlayer(10.0, False))

        recorder.play_attacker(official_initial_board())

        self.assertGreaterEqual(recorder.max_depth, 1)


class BatchTests(unittest.TestCase):
    def test_short_batch_writes_one_csv_row(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "matches.csv"

            rows = match.run_batch(
                ["plain-vs-plain"], games=1, seconds=0.2, csv_path=path
            )

            self.assertEqual(len(rows), 1)
            self.assertIn(rows[0]["winner"], ("A", "D", "draw"))
            self.assertEqual(
                rows[0]["attacker_points"] + rows[0]["defender_points"], 1.0
            )
            with path.open(newline="", encoding="utf-8") as handle:
                written = list(csv.DictReader(handle))
            self.assertEqual(list(written[0].keys()), list(match.FIELD_ORDER))
            self.assertEqual(len(written), 1)


if __name__ == "__main__":
    unittest.main()
