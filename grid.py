"""Phase 1: place exactly 8 connected words in a 9x9 grid. No AI, only rules."""
import random

SIZE, EMPTY = 9, "#"
STEP = {"across": (0, 1), "down": (1, 0)}

class Grid:
    def __init__(self):
        self.cells = {}   # (row, col) -> letter
        self.used = {}    # (row, col) -> directions of the words using that cell
        self.words = []

    def letter(self, r, c):
        return self.cells.get((r, c))

    def crossings(self, word, r, c, d):
        """Return how many letters the word would share, or None if illegal."""
        dr, dc = STEP[d]
        end_r, end_c = r + dr * (len(word) - 1), c + dc * (len(word) - 1)
        if r < 0 or c < 0 or end_r >= SIZE or end_c >= SIZE:
            return None
        # The cells just before and after the word must be empty.
        if self.letter(r - dr, c - dc) or self.letter(end_r + dr, end_c + dc):
            return None
        shared = 0
        for i, ch in enumerate(word):
            rr, cc = r + dr * i, c + dc * i
            old = self.letter(rr, cc)
            if old:
                # Must be the same letter, crossed at right angles.
                if old != ch or d in self.used[(rr, cc)]:
                    return None
                shared += 1
            # A new letter must not touch side neighbours (that makes junk words).
            elif self.letter(rr + dc, cc + dr) or self.letter(rr - dc, cc - dr):
                return None
        return shared

    def add(self, item, r, c, d):
        dr, dc = STEP[d]
        for i, ch in enumerate(item["answer"]):
            cell = (r + dr * i, c + dc * i)
            self.cells[cell] = ch
            self.used.setdefault(cell, set()).add(d)
        self.words.append({**item, "row": r, "col": c, "direction": d})

    def options(self, word):
        for d in STEP:
            for r in range(SIZE):
                for c in range(SIZE):
                    n = self.crossings(word, r, c, d)
                    # Every word after the first must cross one: keeps all connected.
                    if n is not None and (n > 0 or not self.words):
                        yield n, r, c, d

    def rows(self):
        return ["".join(self.cells.get((r, c), EMPTY) for c in range(SIZE))
                for r in range(SIZE)]

    def numbered_words(self):
        starts = sorted({(w["row"], w["col"]) for w in self.words})
        number = {s: i + 1 for i, s in enumerate(starts)}
        out = []
        for w in sorted(self.words, key=lambda w: (w["row"], w["col"], w["direction"])):
            key = (w["row"], w["col"])
            out.append({**w, "id": f"{number[key]}{w['direction'][0].upper()}",
                        "row": w["row"] + 1, "col": w["col"] + 1})
        return out

def build(candidates, n_words=8, tries=3000, seed=0, quota=None):
    """Try many random orders; keep the full grid with the most crossings."""
    rng = random.Random(seed)
    pool = [c for c in candidates
            if 3 <= len(c["answer"]) <= SIZE and c["answer"].isascii()
            and c["answer"].isalpha() and c["answer"].isupper()]
    best, best_score = None, -1
    for _ in range(tries):
        rng.shuffle(pool)
        grid, total, seen = Grid(), 0, set()
        # Longer words first is easier to fit; the random part adds variety.
        for item in sorted(pool, key=lambda x: -len(x["answer"]) + rng.random() * 4):
            if len(grid.words) == n_words:
                break
            if item["answer"] in seen:
                continue
            # quota = how many words of each group the creator wants.
            if quota is not None:
                used = sum(w["group"] == item["group"] for w in grid.words)
                if used >= quota.get(item["group"], 0):
                    continue
            opts = list(grid.options(item["answer"]))
            if not opts:
                continue
            most = max(o[0] for o in opts)
            n, r, c, d = rng.choice([o for o in opts if o[0] == most])
            grid.add(item, r, c, d)
            seen.add(item["answer"])
            total += n
        if len(grid.words) == n_words and total > best_score:
            best, best_score = grid, total
    return best