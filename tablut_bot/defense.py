"""Static defender evaluation of a position after all captures have resolved."""
from .rules import Board, DIRECTIONS


WIN_SCORE = 100_000
CAPTURE_PENALTY = 16_000
EXPOSED_GUARD_PENALTY = 20


def _ray(board: Board, row: int, col: int, dr: int, dc: int):
    """Yield empty landing squares, passing through the vacant castle."""
    row, col = row + dr, col + dc
    while 0 <= row < 9 and 0 <= col < 9:
        square = board[row][col]
        if square not in (".", "X"):
            break
        if square == ".":
            yield row, col
        row, col = row + dr, col + dc


def _attacker_can_land(board: Board, row: int, col: int) -> bool:
    for dr, dc in DIRECTIONS:
        r, c = row + dr, col + dc
        while 0 <= r < 9 and 0 <= c < 9:
            piece = board[r][c]
            if piece == "A":
                return True
            if piece not in (".", "X"):
                break
            r, c = r + dr, c + dc
    return False


def _guard_in_danger(board: Board, row: int, col: int) -> bool:
    """Can one legal attacker slide sandwich this ordinary defender?"""
    for dr, dc in DIRECTIONS:
        r, c = row + dr, col + dc
        sr, sc = row - dr, col - dc
        if not (0 <= r < 9 and 0 <= c < 9 and 0 <= sr < 9 and 0 <= sc < 9):
            continue
        if board[r][c] != ".":
            continue
        support = board[sr][sc]
        if support == "K" and (sr, sc) == (4, 4):
            # A king on the throne acts as an anvil only in this special siege.
            hostile = sum(board[sr + vr][sc + vc] == "A" for vr, vc in DIRECTIONS) == 3
        else:
            hostile = support in ("A", "X")
        if hostile and _attacker_can_land(board, r, c):
            return True
    return False


def _king_in_danger(board: Board, row: int, col: int) -> bool:
    """Can an attacker legally complete a capture in one move? King is interior."""
    near_castle = abs(row - 4) + abs(col - 4) <= 1
    if near_castle:
        gaps = [(row + dr, col + dc) for dr, dc in DIRECTIONS
                if board[row + dr][col + dc] not in ("A", "X")]
        if len(gaps) != 1:
            return False
        r, c = gaps[0]
        return board[r][c] == "." and _attacker_can_land(board, r, c)
    for dr, dc in DIRECTIONS:
        r, c = row + dr, col + dc
        if board[r][c] == "." and board[row - dr][col - dc] == "A":
            if _attacker_can_land(board, r, c):
                return True
    return False


def _route_score(board: Board, row: int, col: int) -> int:
    exits = mobility = turning_squares = 0
    for dr, dc in DIRECTIONS:
        for r, c in _ray(board, row, col, dr, dc):
            mobility += 1
            if r in (0, 8) or c in (0, 8):
                exits += 1
            else:
                # After this slide, an unobstructed perpendicular ray gives a
                # two-move route if the opponent does not intervene.
                for pr, pc in ((dc, dr), (-dc, -dr)):
                    if any(er in (0, 8) or ec in (0, 8)
                           for er, ec in _ray(board, r, c, pr, pc)):
                        turning_squares += 1
                        break
    return 1200 * exits + 30 * turning_squares + 5 * mobility


def evaluate_defense(board: Board) -> float:
    king = None
    attackers = 0
    guards = []
    for r, line in enumerate(board):
        attackers += line.count("A")
        guards.extend((r, c) for c, piece in enumerate(line) if piece == "D")
        if "K" in line:
            king = r, line.index("K")
    if king is None:
        return float(-WIN_SCORE)
    row, col = king
    distance = min(row, col, 8 - row, 8 - col)
    if distance == 0 or attackers < 2:
        return float(WIN_SCORE)

    exposed = sum(_guard_in_danger(board, gr, gc) for gr, gc in guards)
    score = (_route_score(board, row, col) - 4 * distance + 14 * len(guards)
             - 20 * attackers - EXPOSED_GUARD_PENALTY * exposed)
    if _king_in_danger(board, row, col):
        score -= CAPTURE_PENALTY
    return float(score)
