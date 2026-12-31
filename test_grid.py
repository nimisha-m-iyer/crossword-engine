from grid import build, SIZE
from demo_phase1 import WORDS

def runs(rows):
    """Every run of 2+ letters, across and down."""
    lines = rows + ["".join(col) for col in zip(*rows)]
    return [s for line in lines for s in line.split("#") if len(s) > 1]

for seed in range(3):
    g = build([{"answer": w} for w in WORDS], seed=seed)
    assert g, "no grid"
    assert sorted(runs(g.rows())) == sorted(w["answer"] for w in g.words), "junk word"
    cells = set(g.cells)
    seen, stack = set(), [next(iter(cells))]
    while stack:
        r, c = stack.pop()
        if (r, c) in cells and (r, c) not in seen:
            seen.add((r, c))
            stack += [(r+1, c), (r-1, c), (r, c+1), (r, c-1)]
    assert seen == cells, "not connected"
print("3 grids passed")
