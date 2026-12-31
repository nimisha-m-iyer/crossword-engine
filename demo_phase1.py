from grid import build

WORDS = """TRAILER ALBUM ACTOR SINGER WICKET MEDAL BUDGET MARKET ELECTION
STADIUM CINEMA POLICY CAPTAIN TARIFF CONCERT""".split()

if __name__ == "__main__":
    grid = build([{"answer": w} for w in WORDS])
    if grid is None:
        raise SystemExit("Could not fit 8 words")
    print("\n".join(grid.rows()))
    for w in grid.numbered_words():
        print(w["id"], w["answer"], "row", w["row"], "col", w["col"])