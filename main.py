"""Fastest maze shortest-path solver (make.fun bounty entry).

Portfolio solver: each maze is routed to the strategy that fits its
structure, with a plain bidirectional BFS as the always-correct fallback.

  * no walls            -> Manhattan distance
  * very long open runs -> run-graph Dijkstra (serpentines, wall lines)
  * low/mid wall density-> bucket A* (Dial's algorithm, f = g + Manhattan)
  * everything else     -> bidirectional level BFS on a padded grid

Input : the only file in /input  (<id>.in), mazes separated by a blank line
Output: /output/<id>.out, one integer answer per maze
"""

import os

WALL = 35       # '#'
OPEN = 46       # '.'
START = 83      # 'S'
EXIT = 69       # 'E'
MARK_A = 97     # 'a' visited from S
MARK_B = 98     # 'b' visited from E

# translate table: '#' -> '0', everything else -> '1'  (for run sampling)
_TO_BIT = bytes(48 if i == WALL else 49 for i in range(256))


# --------------------------------------------------------------------------
# Bidirectional level BFS on a wall-padded grid.
#
# The grid is the maze bytes with newlines turned into walls, plus one wall
# row above and below, so neighbour indices u-1, u+1, u-W, u+W never wrap
# and never need bounds checks.  Visited cells are marked in place.
#
# Correctness of the meeting rule: both visited sets are balls around S and
# E.  The first time an expansion touches the other ball, da + db + 1 is the
# shortest path length (any shorter path would have made the balls intersect
# earlier, which the same touch check would have caught).
# --------------------------------------------------------------------------
def bibfs(chunk, width, use_list=False):
    grid = bytearray(b'#' * width)
    grid += chunk.replace(b'\n', b'#')
    grid += b'#' * width
    s = grid.find(START)
    e = grid.find(EXIT)
    # A list of ints indexes faster than a bytearray in the inner loop
    # (measured ~15% on large mazes); the conversion is only worth it when
    # the search is expected to visit many cells, hence use_list.
    if use_list:
        grid = list(grid)
    grid[s] = MARK_A
    grid[e] = MARK_B
    front_a = [s]
    front_b = [e]
    dist_a = 0
    dist_b = 0
    g = grid
    w = width
    while front_a and front_b:
        if len(front_a) <= len(front_b):
            nxt = []
            append = nxt.append
            for u in front_a:
                v = u - 1
                ch = g[v]
                if ch == OPEN:
                    g[v] = MARK_A
                    append(v)
                elif ch == MARK_B:
                    return dist_a + dist_b + 1
                v = u + 1
                ch = g[v]
                if ch == OPEN:
                    g[v] = MARK_A
                    append(v)
                elif ch == MARK_B:
                    return dist_a + dist_b + 1
                v = u - w
                ch = g[v]
                if ch == OPEN:
                    g[v] = MARK_A
                    append(v)
                elif ch == MARK_B:
                    return dist_a + dist_b + 1
                v = u + w
                ch = g[v]
                if ch == OPEN:
                    g[v] = MARK_A
                    append(v)
                elif ch == MARK_B:
                    return dist_a + dist_b + 1
            front_a = nxt
            dist_a += 1
        else:
            nxt = []
            append = nxt.append
            for u in front_b:
                v = u - 1
                ch = g[v]
                if ch == OPEN:
                    g[v] = MARK_B
                    append(v)
                elif ch == MARK_A:
                    return dist_a + dist_b + 1
                v = u + 1
                ch = g[v]
                if ch == OPEN:
                    g[v] = MARK_B
                    append(v)
                elif ch == MARK_A:
                    return dist_a + dist_b + 1
                v = u - w
                ch = g[v]
                if ch == OPEN:
                    g[v] = MARK_B
                    append(v)
                elif ch == MARK_A:
                    return dist_a + dist_b + 1
                v = u + w
                ch = g[v]
                if ch == OPEN:
                    g[v] = MARK_B
                    append(v)
                elif ch == MARK_A:
                    return dist_a + dist_b + 1
            front_b = nxt
            dist_b += 1
    return -1


# --------------------------------------------------------------------------
# Bucket A* with Manhattan heuristic.
#
# f = g + h only ever stays the same (step towards E) or grows by 2 (step
# away), so f values are h0, h0+2, h0+4, ... and a list of buckets indexed
# by (f - h0) // 2 is an exact priority queue with O(1) push/pop -- no heap.
# Buckets are stacks (LIFO), which dives along one optimal-f contour first;
# that is what makes open grids, pillar lattices and low-density random
# mazes finish after expanding little more than the path itself.
#
# Returns None if the search looks like it is exploding (bucket index and
# expansion count both large), so the caller can fall back to bibfs with
# only a bounded amount of wasted work.
# --------------------------------------------------------------------------
def bucket_astar(chunk, width, s, e, density, cells):
    grid = bytearray(b'#' * width)
    grid += chunk.replace(b'\n', b'#')
    grid += b'#' * width
    s += width
    e += width
    er, ec = divmod(e, width)
    dist = [-1] * len(grid)
    dist[s] = 0
    buckets = [[(s, 0)]]
    bi = 0
    expansions = 0
    g = grid
    w = width
    while bi < len(buckets):
        # Abort heuristics (benchmark-tuned): in the random-wall density
        # band, a growing bucket index with thousands of expansions means
        # the heuristic is being misled and bibfs will finish sooner.
        # Denser mazes that reach A* are usually looped perfect mazes,
        # where A* keeps winning, so they get a much longer leash.
        bucket = buckets[bi]
        if bucket and bi + 1 == len(buckets):
            buckets.append([])
        same_append = bucket.append
        next_append = buckets[bi + 1].append if bi + 1 < len(buckets) \
            else bucket.append
        while bucket:
            u, gu = bucket.pop()
            if gu != dist[u]:
                continue
            expansions += 1
            if expansions & 2047 == 0:
                if expansions > 4000 and bi > 8 and 0.33 < density <= 0.38:
                    return None
                if expansions > 18000 and bi > 28:
                    return None
                if expansions > cells * 0.35:
                    return None
            r, c = divmod(u, w)
            ng = gu + 1
            # Generating E from a minimum-f node is already optimal:
            # any other route costs at least its f, which is >= ng here.
            v = u - 1
            if g[v] != WALL and (dist[v] < 0 or ng < dist[v]):
                if v == e:
                    return ng
                dist[v] = ng
                (same_append if c > ec else next_append)((v, ng))
            v = u + 1
            if g[v] != WALL and (dist[v] < 0 or ng < dist[v]):
                if v == e:
                    return ng
                dist[v] = ng
                (same_append if c < ec else next_append)((v, ng))
            v = u - w
            if g[v] != WALL and (dist[v] < 0 or ng < dist[v]):
                if v == e:
                    return ng
                dist[v] = ng
                (same_append if r > er else next_append)((v, ng))
            v = u + w
            if g[v] != WALL and (dist[v] < 0 or ng < dist[v]):
                if v == e:
                    return ng
                dist[v] = ng
                (same_append if r < er else next_append)((v, ng))
        bi += 1
    return -1


# --------------------------------------------------------------------------
# Run-graph Dijkstra.
#
# A node is a maximal horizontal run of open cells.  An "entry event"
# (run, column x, cost c) means the run is entered at column x with total
# cost c; inside the run, column y then costs c + |y - x|.  From an entry
# event, each run above/below that overlaps in columns [lo, hi] is entered
# at the column of [lo, hi] closest to x, with cost c + |that - x| + 1.
# Entry events are processed in cost order (Dijkstra); an event dominated
# by another entry of the same run (c2 + |x - x2| <= c) can never improve
# anything and is dropped.  The answer is the best c + |e_col - x| over
# entry events of E's run, final once the heap minimum reaches it.
#
# This collapses serpentines and wall-line mazes (a few hundred runs) to
# almost nothing, but is only used when sampled run lengths say the run
# count is tiny.  Returns None if the run count turns out larger than the
# sample suggested, so the caller can fall back to bibfs.
# --------------------------------------------------------------------------
def run_graph(chunk, transpose, run_limit):
    from _heapq import heappush, heappop

    rows = chunk.split(b'\n')
    if transpose:
        rows = [bytes(col) for col in zip(*rows)]
    row_runs = []
    runs = []            # (row, start, end) per run id
    s_run = s_col = e_run = e_col = -1
    for r, row in enumerate(rows):
        bits = row.translate(_TO_BIT)
        rr = []
        pos = bits.find(49)
        while pos >= 0:
            end = bits.find(48, pos)
            if end < 0:
                end = len(row)
            rid = len(runs)
            runs.append((r, pos, end - 1))
            rr.append((pos, end - 1, rid))
            if len(runs) > run_limit:
                return None
            pos = bits.find(49, end)
        si = row.find(START)
        if si >= 0:
            s_col = si
            for a, b, rid in rr:
                if a <= si <= b:
                    s_run = rid
                    break
        ei = row.find(EXIT)
        if ei >= 0:
            e_col = ei
            for a, b, rid in rr:
                if a <= ei <= b:
                    e_run = rid
                    break
        row_runs.append(rr)

    adj = [[] for _ in runs]
    for r in range(len(rows) - 1):
        upper = row_runs[r]
        lower = row_runs[r + 1]
        i = j = 0
        while i < len(upper) and j < len(lower):
            a1, b1, id1 = upper[i]
            a2, b2, id2 = lower[j]
            lo = a1 if a1 > a2 else a2
            hi = b1 if b1 < b2 else b2
            if lo <= hi:
                adj[id1].append((id2, lo, hi))
                adj[id2].append((id1, lo, hi))
            if b1 < b2:
                i += 1
            else:
                j += 1

    entries = [[] for _ in runs]
    entries[s_run].append((s_col, 0))
    heap = [(0, s_run, s_col)]
    best = None
    while heap:
        cost, rid, x = heappop(heap)
        if best is not None and cost >= best:
            break
        dominated = False
        for x2, c2 in entries[rid]:
            if (x2 != x or c2 != cost) and c2 + abs(x - x2) <= cost:
                dominated = True
                break
        if dominated:
            continue
        if rid == e_run:
            cand = cost + abs(e_col - x)
            if best is None or cand < best:
                best = cand
        for nid, lo, hi in adj[rid]:
            nx = x if lo <= x <= hi else (lo if x < lo else hi)
            nc = cost + abs(nx - x) + 1
            if best is not None and nc >= best:
                continue
            skip = False
            for x2, c2 in entries[nid]:
                if c2 + abs(nx - x2) <= nc:
                    skip = True
                    break
            if skip:
                continue
            entries[nid].append((nx, nc))
            heappush(heap, (nc, nid, nx))
    return best if best is not None else -1


# --------------------------------------------------------------------------
# Routing: sample a few rows/columns to estimate average open-run length in
# each orientation (all C-level bytes operations on a handful of lines).
# --------------------------------------------------------------------------
def sampled_run_lengths(chunk, rows_n, cols_n, width):
    """Average open-run length per orientation + sampled wall density.

    Density comes from the same sample: counting every wall in a dense
    300k-cell maze costs ~2 ms, while the sample (~26k cells) estimates
    density closely enough for routing decisions.
    """
    def stats(lines):
        runs = 0
        open_cells = 0
        total = 0
        for line in lines:
            bits = line.translate(_TO_BIT)
            open_cells += bits.count(49)
            total += len(line)
            runs += bits.count(b'01') + (1 if bits[:1] == b'1' else 0)
        return (open_cells / runs if runs else 0.0), open_cells, total

    # Sample adjacent line pairs spread over the grid: perfect/looped
    # mazes alternate wall-heavy and corridor rows, so sampling single
    # lines at a fixed stride biases the density estimate by parity.
    sample_rows = []
    for i in range(12):
        r = i * rows_n // 12
        sample_rows.append(chunk[r * width:r * width + cols_n])
        if r + 1 < rows_n:
            sample_rows.append(chunk[(r + 1) * width:(r + 1) * width + cols_n])
    sample_cols = []
    for i in range(12):
        c = i * cols_n // 12
        sample_cols.append(chunk[c::width])
        if c + 1 < cols_n:
            sample_cols.append(chunk[c + 1::width])
    h_run, h_open, h_total = stats(sample_rows)
    v_run, v_open, v_total = stats(sample_cols)
    density = 1.0 - (h_open + v_open) / (h_total + v_total)
    return h_run, v_run, density


def solve_maze(chunk):
    """chunk: maze rows joined by b'\\n', no trailing newline."""
    nl = chunk.find(b'\n')
    cols = nl if nl >= 0 else len(chunk)
    width = cols + 1
    rows = (len(chunk) + 1) // width
    s = chunk.find(START)
    e = chunk.find(EXIT)

    if rows == 1 or cols == 1:
        lo, hi = (s, e) if s < e else (e, s)
        if chunk.find(WALL, lo, hi) >= 0:
            return -1
        return (hi - lo) // width if cols == 1 else hi - lo

    sr, sc = divmod(s, width)
    er, ec = divmod(e, width)
    manhattan = abs(er - sr) + abs(ec - sc)
    if manhattan == 1:
        return 1

    cells = rows * cols
    if cells <= 6000:
        if chunk.count(WALL) == 0:
            return manhattan
        return bibfs(chunk, width)

    h_run, v_run, density = sampled_run_lengths(chunk, rows, cols, width)
    if density == 0.0:
        walls = chunk.count(WALL)
        if walls == 0:
            return manhattan
        density = walls / cells
    best_run = h_run if h_run >= v_run else v_run
    est_runs = cells * (1.0 - density) / best_run if best_run else cells
    if best_run >= 40 and est_runs <= 1500:
        # Transposing costs a few ms on a large grid, so only do it
        # when vertical runs are overwhelmingly longer (vertical
        # serpentine), not merely somewhat longer (wall line).
        ans = run_graph(chunk, v_run > 2.5 * h_run,
                        max(3000, cells // 40))
        if ans is not None:
            return ans
    if density <= 0.44:
        ans = bucket_astar(chunk, width, s, e, density, cells)
        if ans is not None:
            return ans
    return bibfs(chunk, width, use_list=density < 0.56)


def solve_bytes(data):
    answers = []
    for chunk in data.split(b'\n\n'):
        if chunk.endswith(b'\n'):
            chunk = chunk[:-1]
        if chunk:
            answers.append(str(solve_maze(chunk)))
    return ('\n'.join(answers) + '\n').encode()


def main():
    name = os.listdir('/input')[0]
    with open('/input/' + name, 'rb') as fh:
        data = fh.read()
    stem = name[:-3] if name.endswith('.in') else name
    os.makedirs('/output', exist_ok=True)
    with open('/output/' + stem + '.out', 'wb') as fh:
        fh.write(solve_bytes(data))


if __name__ == '__main__':
    main()
