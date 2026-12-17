# Portfolio Maze Solver — bucket A* + run-graph Dijkstra + bidirectional BFS

[![make.fun · u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)
[![rank](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/azkamahvin88/maze-fastest-8cffe447-entry/rank.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)
[![reward](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/azkamahvin88/maze-fastest-8cffe447-entry/reward.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)

Entry for the make.fun bounty
[Fastest Python 3.13 Maze Shortest-Path Solver](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447):
read the mazes in `/input/<id>.in`, write one shortest-path length
(or `-1`) per maze to `/output/<id>.out`, as fast as possible.

## How it works

No single algorithm is fastest on every maze kind in the hidden set,
so `main.py` is a small portfolio. Each maze is routed by cheap
sampled features (wall density, average open-run length per
orientation, from 24 sampled adjacent row/column pairs):

- **No walls** → Manhattan distance. Adjacent S/E and 1×N / N×1
  mazes are answered directly.
- **Very long open runs** (serpentines, wall-line / staircase /
  diagonal barriers) → **run-graph Dijkstra**: nodes are maximal
  horizontal open runs, entry events propagate to overlapping runs
  in adjacent rows. A few hundred runs replace ~300k cells.
- **Low/mid wall density** (open, sparse, random ≤~32%, pillars,
  rooms, looped mazes) → **bucket A\***: with unit costs and a
  Manhattan heuristic, `f = g + h` only stays equal or grows by 2,
  so a list of LIFO buckets is an exact O(1) priority queue — no
  heap. LIFO dives along one optimal-f contour, collapsing the
  many-equal-shortest-paths cases. If expansions explode (the
  heuristic is being misled), it aborts to the fallback after a
  bounded amount of wasted work.
- **Everything else** (perfect mazes, dense walls, A* aborts) →
  **bidirectional level BFS** on a wall-padded grid (newlines become
  walls, wall rows top/bottom, so no bounds checks and no
  wrap-around), expanding the smaller frontier, with a list-of-ints
  grid for the inner loop on large mazes.

On a synthetic suite of 22 mazes (~300k cells each) mimicking the
hidden-test kinds, the portfolio totals **326 ms vs 1380 ms** for
plain bidirectional BFS (4.24×), and is never much worse than the
best single strategy on any maze kind. See [STUDY.md](STUDY.md) for
the full study, candidate comparison (including why bitset BFS,
heap A*, JPS and junction compression were rejected), and routing
thresholds.

## Usage

```sh
python3 -P -s main.py   # reads /input/<id>.in, writes /output/<id>.out
python3 tests/test_solver.py   # correctness vs reference BFS (4,131 mazes)
```

Python 3.13, standard library only. `main.py` imports only `os` at
top level (`import re` alone would cost ~6.6 ms per run); `_heapq`
is imported lazily for the run-graph path.

## License

MIT — see [LICENSE](LICENSE).

---

Built for [make.fun](https://make.fun) · referral `d7ry1fct`
