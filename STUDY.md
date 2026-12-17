# Study notes — Fastest Python 3.13 Maze Shortest-Path Solver

Competition: `u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447`
(blind rounds, 64 hidden mazes in 10 tests, ~320k cells per test,
1.9 s cap per test, score = least total CPU time).

## What the brief / hidden-test mix implies

The 10 hidden tests are not one kind of maze; they are deliberately
different regimes, and each regime punishes a different naive solver:

| Hidden test kind | Structure | What it punishes |
|---|---|---|
| edges & traps | no border, S/E at row/column ends, cup around S | wrap-around bugs, assumed wall border |
| long corridors | serpentines, one path of many thousands | bitset BFS (cost = path length × grid size), plain BFS visits ~every cell |
| looped mazes | perfect maze + opened walls, S/E far | plain BFS visits most of the maze |
| many equal shortest paths | rooms with doors, pillar lattice, no walls | BFS/A* variants that expand the whole equal-cost diamond |
| many small | ≤15×15 mazes + 1–2 large ~37% random | per-maze overhead; near-percolation twisting paths |
| mixed | random, perfect, looped, 2-wide thin, dense | any single-strategy solver |
| no path / nearly none | wall line, staircase, diagonal walls, dense >50%, one-gap variants | heuristic search that explores the whole reachable region; diagonal-move bugs |
| open grids | no walls, 1–2% random, pillars | cell-by-cell BFS over 300k cells for a Manhattan answer |
| perfect mazes | 1-wide corridors, largest >300k cells, S/E far along maze | bitset BFS (path ~23k steps on my synthetic), A* (heuristic misleads in dead ends) |
| random walls | 12–35% walls, S/E far | at 35% the heuristic starts misleading; at ≤30% BFS wastes most of its work |

Reference points from the brief (grader machine, totals over 10 tests):
plain deque BFS 1.75 s, bidirectional level BFS on padded byte grid
1.62 s, heap A* 3.07 s, bitset BFS 0.97 s on 9 tests but over the cap
on the long-corridor test. So the winning shape is a **portfolio**:
route each maze to the strategy its structure favours, with bounded
wasted work when the routing guess is wrong. No single algorithm in
the brief's list is best everywhere; each is best somewhere.

## Candidates considered

1. **Bidirectional level BFS, padded grid, smaller frontier first.**
   Robust everywhere, best on perfect/dense mazes. Neighbour indices
   `u±1, u±W` with newline-as-wall plus wall rows top/bottom removes
   all bounds checks and wrap-around traps. First-touch meeting rule
   `da + db + 1` is exact (a shorter path would have made the two
   visited balls intersect earlier). Measured ~0.26 µs/visited cell;
   converting the grid to a list of ints is ~15% faster in the inner
   loop when many cells will be visited (conversion ~0.9 ms/300k
   cells, so only when the search is expected to be large).
2. **Bitset BFS over Python big ints** (one bit per cell, frontier
   dilation by shifts). Very fast per level in C, but cost is
   O(path length × grid words): on my synthetic 550×550 mazes it beat
   bibfs only ~1.5× on open/random (55–59 ms vs 65–90 ms) and lost
   catastrophically on perfect (884 ms) and serpentine (3.4 s) —
   exactly the brief's warning. Once bucket A* and run-graph exist,
   bitset is not the best tool for any remaining regime, so it was
   dropped rather than kept as a risky fallback.
3. **Heap A* (Manhattan).** Excellent when the optimal path is near
   Manhattan *and* ties break towards depth, terrible otherwise
   (random 35%: 170 ms; wall line: 156 ms; perfect: 64 ms). The heap
   itself is the bottleneck when many cells expand.
4. **Bucket A* (Dial's algorithm).** Key observation: with unit costs
   and Manhattan h, a step towards E keeps `f = g + h` unchanged and
   a step away raises it by exactly 2. So f only takes values
   `h0, h0+2, h0+4, …` and a list of LIFO buckets is an exact O(1)
   priority queue — no heap at all. LIFO within a bucket dives along
   one optimal-f contour, which is what collapses the
   many-equal-shortest-paths cases (pillars: 1.1 ms vs bibfs 70 ms;
   open: ~1 ms, and the no-wall case is short-circuited to Manhattan
   anyway). Generating E from a minimum-f node is already optimal,
   so the search stops there. Weakness: when the heuristic misleads
   (random ≥33%, barriers), expansions explode — handled by an abort
   rule (bucket index + expansion count + density band) that falls
   back to bibfs after only a few ms of wasted work.
5. **Run-graph Dijkstra.** Nodes are maximal horizontal open runs; an
   entry event (run, column, cost) propagates to overlapping runs in
   adjacent rows at the closest overlap column. Dominated entry
   events (`c2 + |x − x2| ≤ c`) are dropped. Serpentines and
   wall-line/staircase/diagonal barriers have only a few hundred
   runs, so they collapse to ~2–3 ms (vs bibfs 55–90 ms). But when
   runs are short it is far worse than BFS (pillars: 516 ms), so it
   is gated on sampled run lengths with a hard run-count abort.
   Transposing for vertical serpentines costs a few ms, so it is
   only done when vertical runs are >2.5× longer.
6. **JPS (jump point search).** Rejected: designed for uniform-cost
   grids with sparse obstacles; in 1-wide corridors and dense random
   mazes jump points degenerate to ordinary cells while the
   correctness proof gets delicate around the edge/trap cases.
   Bucket A* already captures the open-grid win with a trivial proof.
7. **Corridor/junction compression for perfect mazes.** Rejected
   after estimating node counts: a 551×551 perfect maze still has
   tens of thousands of junction/dead-end nodes, so a Python heap
   Dijkstra over them costs about as much as bibfs visiting cells
   directly (~29 ms), with much higher bug risk. Bibfs with a
   list-grid is the perfect-maze answer.
8. **Special cases.** No walls → Manhattan. Manhattan distance 1 →
   answer 1. One row/column → scan for a wall between S and E.
   These are exact and remove whole hidden-test categories.

## Synthetic benchmark

Generators mimicking the hidden kinds (perfect, looped at several
opening rates, serpentine corridor widths 1/2/3 horizontal+vertical,
open, sparse 1–2%, random 12/25/30/32/35/37%, pillars, rooms with
doors, wall line with/without gap, dense 55%), each ~300k cells,
best of 3 runs, local CPython 3.12 (grader is 3.13; relative order
should hold). Selected results (ms):

| Maze | bibfs | bitset | heap A* | bucket A* | run-graph | portfolio |
|---|---:|---:|---:|---:|---:|---:|
| open 550×550 | 90 | 59 | 1.8 | 1.0 | 2.0 | **0.3** |
| sparse 2% | 88 | 57 | 8.1 | 5.9 | 41 | **6.0** |
| random 12% | 81 | 57 | 32 | 11 | 213 | **11.0** |
| random 25% | 65 | 53 | 36 | 12 | 326 | **12.5** |
| random 32% | 52 | — | — | 34 | — | **35.2** |
| random 35% | 47 | 55 | 170 | 78 | — | **43.3** (abort→bibfs) |
| random 37% | 39 | 58 | 202 | — | — | **37.3** (abort→bibfs) |
| pillars | 70 | 58 | 1.9 | 1.1 | 516 | **1.3** |
| rooms | 80 | — | — | 28 | 48 | **29.0** |
| perfect 551×551 | 32 | 884 | 64 | 60 | 257 | **29.7** (bibfs, list grid) |
| looped 30% opened | 52 | 52 | 10 | 8.9 | 405 | **9.4** |
| serpentine c2 | 78 | 3475 | 182 | 150 | 3.0 | **1.8** |
| serpentine vertical | 81 | — | — | 141 | 6.1 (transposed) | **4.9** |
| wall line, gap | 90 | 66 | 156 | 99 | 3.5 | **3.3** |
| wall line, no gap | 56 | 34 | 154 | 98 | 3.1 | **2.8** |
| dense 55% | 0.0 | 0.9 | 0.3 | — | — | **1.6** |

Totals over the 22-maze suite: **portfolio 326 ms vs bibfs 1380 ms
(4.24×)**. The portfolio is never much worse than the best single
strategy on any row; its only losses vs plain bibfs are bounded
routing/abort overheads of a few ms.

Routing details that came out of the benchmark:

- Density and run lengths are estimated from 24 sampled adjacent
  row/column pairs (~0.1–0.3 ms). Counting every wall in a dense
  300k maze costs ~2.1 ms, so exact counting is only used to confirm
  the no-wall case. Adjacent-pair sampling avoids the parity bias
  that single-stride sampling shows on perfect/looped mazes
  (density estimate 0.533 vs true 0.502 before the fix).
- Run-graph gate: sampled average run ≥ 40 and estimated runs
  ≤ 1500, with a hard abort if the real run count exceeds the limit.
- Bucket A* gate: sampled density ≤ 0.44 (looped mazes up to ~0.42
  still win; perfect 0.50 and dense go straight to bibfs). Abort:
  expansions > 4000 with bucket index > 8 in the 0.33–0.38 density
  band (random-wall regime where the heuristic misleads), or
  expansions > 18000 with bucket index > 28, or expansions > 35% of
  cells. Denser A* candidates are usually looped mazes, where A*
  keeps winning, so they get the longer leash.
- `import re` costs ~6.6 ms per run — more than many whole mazes —
  so runs are extracted with `bytes.translate` + `find`, and `_heapq`
  is imported lazily only for the run-graph. `main.py` imports only
  `os` at top level.

## Correctness

`tests/test_solver.py` checks the portfolio against a plain reference
BFS on 4,131 mazes: brief-style examples (answers 2, −1, 6), edge
traps (1×N, N×1, S/E at row ends, enclosed E), 4,000 random mazes at
densities 0–70% and shapes down to 1×2, perfect/looped mazes,
serpentines both orientations, pillars, large random mazes that
exercise the A*/abort/fallback paths, and wall-line/diagonal
barriers with and without gaps. All match. End-to-end I/O was also
verified exactly as the grader runs it (`python3 -P -s main.py`,
`/input/<id>.in` → `/output/<id>.out`).

## Why this final choice

Every hidden-test kind has a designated fast path, every fast path
has a bounded-waste fallback to bidirectional BFS, and the fallback
itself is the brief's second-fastest reference with a list-grid
inner loop. Worst case per maze is therefore roughly bibfs plus a
few ms of routing/abort overhead — far inside the 1.9 s cap — while
the expected case is several times faster than bibfs on most kinds.
