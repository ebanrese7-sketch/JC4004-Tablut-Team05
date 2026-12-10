"""Pure Tablut rules and state-transition functions.

Develop this file in the following order:
1. legal_moves
2. is_legal_move
3. after_move and captures
4. outcome and repetition
"""

from typing import Collection, List, Optional, Sequence, Tuple


Board = Sequence[Sequence[str]]
Move = Tuple[Tuple[int, int], Tuple[int, int]]
StateKey = Tuple[Tuple[str, ...], bool]

DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def legal_moves(board: Board, is_attacker: bool) -> List[List[List[int]]]:
    """Return every legal move for the specified side."""
    own_pieces = {"A"} if is_attacker else {"D", "K"}
    moves: List[List[List[int]]] = []

    height = len(board)
    width = len(board[0]) if board else 0

    for row in range(height):
        for col in range(width):
            if board[row][col] not in own_pieces:
                continue

            for dr, dc in DIRECTIONS:
                next_row = row + dr
                next_col = col + dc

                while 0 <= next_row < height and 0 <= next_col < width:
                    target = board[next_row][next_col]

                    if target == ".":
                        moves.append([
                            [row, col],
                            [next_row, next_col],
                        ])
                    elif target != "X":
                        break

                    next_row += dr
                    next_col += dc

    return moves


def is_legal_move(
    board: Board,
    is_attacker: bool,
    move: Move,
) -> bool:
    """Return whether one move is legal."""
    try:
        if len(move) != 2:
            return False
        if len(move[0]) != 2 or len(move[1]) != 2:
            return False

        normalized_move = [
            [move[0][0], move[0][1]],
            [move[1][0], move[1][1]],
        ]
    except (TypeError, IndexError):
        return False

    return normalized_move in legal_moves(board, is_attacker)


def _move_without_captures(
    board: Board,
    move: Move,
) -> List[List[str]]:
    """Apply a validated move without resolving captures."""
    new_board = [list(row) for row in board]

    start_row, start_col = move[0]
    end_row, end_col = move[1]
    piece = new_board[start_row][start_col]

    if start_row == 4 and start_col == 4:
        new_board[start_row][start_col] = "X"
    else:
        new_board[start_row][start_col] = "."

    new_board[end_row][end_col] = piece
    return new_board


def _in_bounds(board: Board, row: int, col: int) -> bool:
    return 0 <= row < len(board) and 0 <= col < len(board[row])


def _king_requires_full_surround(row: int, col: int) -> bool:
    """Return whether the king is in or orthogonally beside the castle."""
    return (
        (row == 4 and col in (3, 4, 5))
        or (col == 4 and row in (3, 5))
    )


def _count_attackers_or_castle_around(
    board: Board,
    row: int,
    col: int,
) -> int:
    count = 0
    for dr, dc in DIRECTIONS:
        next_row = row + dr
        next_col = col + dc
        if _in_bounds(board, next_row, next_col):
            if board[next_row][next_col] in {"A", "X"}:
                count += 1
    return count


def _count_attackers_around_center(board: Board) -> int:
    return sum(
        board[4 + dr][4 + dc] == "A"
        for dr, dc in DIRECTIONS
    )


def _apply_captures(
    board: List[List[str]],
    landing_row: int,
    landing_col: int,
) -> List[List[str]]:
    """Remove every piece captured by the piece at the landing square."""
    mover = board[landing_row][landing_col]
    captured = set()

    for dr, dc in DIRECTIONS:
        victim_row = landing_row + dr
        victim_col = landing_col + dc
        far_row = landing_row + dr * 2
        far_col = landing_col + dc * 2

        if not _in_bounds(board, far_row, far_col):
            continue

        victim = board[victim_row][victim_col]
        far_piece = board[far_row][far_col]

        if mover in {"D", "K"}:
            if victim == "A" and far_piece in {"D", "K", "X"}:
                captured.add((victim_row, victim_col))

        elif mover == "A":
            if victim == "D":
                if far_piece in {"A", "X"}:
                    captured.add((victim_row, victim_col))
                elif (
                    far_piece == "K"
                    and far_row == 4
                    and far_col == 4
                    and _count_attackers_around_center(board) >= 3
                ):
                    captured.add((victim_row, victim_col))

            elif victim == "K":
                if not _king_requires_full_surround(victim_row, victim_col):
                    if far_piece == "A":
                        captured.add((victim_row, victim_col))
                elif _count_attackers_or_castle_around(
                    board,
                    victim_row,
                    victim_col,
                ) == 4:
                    captured.add((victim_row, victim_col))

    for row, col in captured:
        board[row][col] = "."

    return board


def after_move(
    board: Board,
    is_attacker: bool,
    move: Move,
) -> List[List[str]]:
    """Return an independent board after movement and captures."""
    if not is_legal_move(board, is_attacker, move):
        raise ValueError(f"Illegal move: {move}")

    return apply_legal_move(board, move)


def apply_legal_move(
    board: Board,
    move: Move,
) -> List[List[str]]:
    """Apply a move that the caller already obtained from legal_moves()."""
    new_board = _move_without_captures(board, move)
    return _apply_captures(new_board, move[1][0], move[1][1])


def state_key(board: Board, is_attacker_next: bool) -> StateKey:
    """Return the board-and-turn key used for repetition detection."""
    return (tuple(tuple(row) for row in board), is_attacker_next)


def outcome(
    board: Board,
    is_attacker_next: bool,
    seen: Collection[StateKey],
    available_moves: Optional[Collection] = None,
) -> Optional[str]:
    """Return 'A', 'D', 'draw', or None for an unfinished game.

    available_moves may be supplied by a search that has already generated the
    legal moves for is_attacker_next.
    """
    king_found = False
    attacker_count = 0

    for row, board_row in enumerate(board):
        for col, piece in enumerate(board_row):
            if piece == "K":
                king_found = True
                if row in {0, len(board) - 1} or col in {
                    0,
                    len(board_row) - 1,
                }:
                    return "D"
            elif piece == "A":
                attacker_count += 1

    if not king_found:
        return "A"
    if attacker_count < 2:
        return "D"
    moves = (
        legal_moves(board, is_attacker_next)
        if available_moves is None
        else available_moves
    )
    if not moves:
        return "draw"
    if state_key(board, is_attacker_next) in seen:
        return "draw"
    return None
