"""Correctness tests: portfolio solver vs a plain reference BFS.

Run: python3 tests/test_solver.py
"""
import os
import random
import sys
from collections import deque

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from main import solve_maze, solve_bytes


def reference(chunk):
    rows = chunk.split(b'\n')
    R, C = len(rows), len(rows[0])
    s = e = None
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == 83:
                s = (r, c)
            elif ch == 69:
                e = (r, c)
    dist = {s: 0}
    q = deque([s])
    while q:
        r, c = q.popleft()
        if (r, c) == e:
            return dist[(r, c)]
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < R and 0 <= nc < C and rows[nr][nc] != 35 \
                    and (nr, nc) not in dist:
                dist[(nr, nc)] = dist[(r, c)] + 1
                q.append((nr, nc))
    return -1


def make(rows):
    return b'\n'.join(bytes(r) for r in rows)


def random_maze(rng, R, C, p):
    g = [bytearray(35 if rng.random() < p else 46 for _ in range(C))
         for _ in range(R)]
    cells = [(r, c) for r in range(R) for c in range(C)]
    (sr, sc), (er, ec) = rng.sample(cells, 2)
    g[sr][sc] = 83
    g[er][ec] = 69
    return make(g)


def perfect_maze(rng, R, C, loop=0.0):
    g = [bytearray(b'#' * C) for _ in range(R)]
    stack = [(1, 1)]
    g[1][1] = 46
    while stack:
        r, c = stack[-1]
        nbrs = [(r + dr, c + dc) for dr, dc in ((-2, 0), (2, 0), (0, -2), (0, 2))
                if 0 < r + dr < R and 0 < c + dc < C and g[r + dr][c + dc] == 35]
        if not nbrs:
            stack.pop()
            continue
        nr, nc = rng.choice(nbrs)
        g[(r + nr) // 2][(c + nc) // 2] = 46
        g[nr][nc] = 46
        stack.append((nr, nc))
    for r in range(1, R - 1):
        for c in range(1, C - 1):
            if g[r][c] == 35 and rng.random() < loop and (
                    (g[r - 1][c] != 35 and g[r + 1][c] != 35) or
                    (g[r][c - 1] != 35 and g[r][c + 1] != 35)):
                g[r][c] = 46
    g[1][1] = 83
    g[R - 2][C - 2] = 69
    return make(g)


def serpentine(R, C, corridor, vertical=False):
    g = [bytearray(b'.' * C) for _ in range(R)]
    k = 0
    for r in range(corridor, R, corridor + 1):
        g[r] = bytearray(b'#' * C)
        g[r][C - 1 if k % 2 == 0 else 0] = 46
        k += 1
    g[0][0] = 83
    g[R - 1][0 if k % 2 else C - 1] = 69
    chunk = make(g)
    if vertical:
        rows = chunk.split(b'\n')
        chunk = b'\n'.join(bytes(col) for col in zip(*rows))
    return chunk


def pillars(R, C):
    g = [bytearray(b'.' * C) for _ in range(R)]
    for r in range(1, R, 2):
        for c in range(1, C, 2):
            g[r][c] = 35
    g[0][0] = 83
    g[R - 1][C - 1] = 69
    return make(g)


def check(chunk, label):
    want = reference(chunk)
    got = solve_maze(chunk)
    assert got == want, f'{label}: got {got}, want {want}\n{chunk.decode()}'


def main():
    rng = random.Random(20261218)
    n = 0
    # hand cases: brief-style answers 2, -1, 6 and edge traps
    brief = (b'#####\n#S.E#\n#####\n\n'
             b'#####\n#S#E#\n#####\n\n'
             b'#######\n#S....#\n#.###.#\n#....E#\n#######\n')
    assert solve_bytes(brief) == b'2\n-1\n6\n', solve_bytes(brief)
    n += 3
    for chunk in [b'SE', b'S\nE', b'S#E', b'S\n#\nE', b'SE\n##', b'S#\n#E',
                  b'..S\nE..', b'S..\n..E', b'S' + b'.' * 29 + b'E',
                  b'S' + b'#' * 5 + b'E', b'E' + b'.' * 10 + b'S']:
        check(chunk, 'edge')
        n += 1
    # thousands of random mazes, all densities and shapes (incl. 1xN, Nx1)
    for i in range(4000):
        R = rng.choice([1, 2, 3, 5, 8, 13, 21, 34])
        C = rng.choice([1, 2, 3, 5, 8, 13, 21, 34])
        if R * C < 2:
            continue
        p = rng.choice([0.0, 0.05, 0.12, 0.25, 0.35, 0.45, 0.55, 0.7])
        check(random_maze(rng, R, C, p), f'random{i}')
        n += 1
    # structured types at sizes that trigger every portfolio branch
    for i in range(60):
        R = rng.choice([21, 41, 81, 121])
        C = rng.choice([21, 41, 81, 121])
        check(perfect_maze(rng, R, C), 'perfect')
        check(perfect_maze(rng, R, C, loop=rng.choice([0.1, 0.3, 0.6])), 'looped')
        n += 2
    for corridor in (1, 2, 3, 5):
        for vertical in (False, True):
            check(serpentine(90, 140, corridor, vertical), 'serpentine')
            n += 1
    check(pillars(101, 99), 'pillars')
    # larger random mazes (A* / fallback paths)
    for p in (0.02, 0.12, 0.25, 0.32, 0.37, 0.45):
        for seed in range(6):
            check(random_maze(random.Random(seed), 160, 190, p), f'big-random{p}')
            n += 1
    # wall line / diagonal / staircase barriers, with and without a gap
    for gap in (True, False):
        g = [bytearray(b'.' * 120) for _ in range(110)]
        for r in range(110):
            g[r][60] = 35
        if gap:
            g[109][60] = 46
        g[0][0] = 83
        g[0][119] = 69
        check(make(g), 'wallline')
        g = [bytearray(b'.' * 120) for _ in range(110)]
        for i in range(110):
            g[i][i] = 35
        g[0][119] = 83
        g[109][0] = 69
        check(make(g), 'diagonal')
        n += 2
    print(f'OK: {n} mazes match reference BFS')


if __name__ == '__main__':
    main()
