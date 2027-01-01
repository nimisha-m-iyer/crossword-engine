"""Phase 3: turn one day's news into a crossword. Usage: python creator.py 2026-12-31"""
import json
import random
import re
import sys
from pathlib import Path

import llm
from grid import build

PER_TOPIC, SHOWN_CHARS = 4, 1200

# The playbook is everything the creator is allowed to change about itself.
# It starts naive on purpose: Phase 5 has to discover what works.
PLAYBOOK = {
    "clue_style": "Write a short, fair clue that relies on what the article says.",
    "quota": None,   # later e.g. {"headline": 3, "sports": 2, ...}
}

def words_of(text):
    return re.findall(r"[A-Z]+", text.upper())

def squash(text):
    return " ".join(words_of(text))

def pick_articles(articles, seed=0):
    rng, chosen = random.Random(seed), []
    for topic in ("sports", "entertainment", "current_affairs"):
        group = [a for a in articles if a["topic"] == topic]
        chosen += rng.sample(group, min(PER_TOPIC, len(group)))
    return chosen

def make_prompt(articles, playbook):
    listing = "\n\n".join(
        f"ARTICLE {i} [{a['topic']}]\nHEADLINE: {a['title']}\n{a['text'][:SHOWN_CHARS]}"
        for i, a in enumerate(articles))
    return f"""You set a news crossword. Propose 24 candidates, spread over all topics.
Each answer is ONE English word or surname of 3 to 9 letters that appears in that article.
Clue rule: {playbook['clue_style']}
Never put the answer, or a form of it, in the clue.
"evidence" is one sentence copied exactly from the article that contains the answer.
Return a JSON list: [{{"article": 0, "answer": "WORD", "clue": "...", "evidence": "..."}}]

{listing}"""

def verify(raw, articles):
    """Keep only candidates the code can prove come from the article."""
    good, seen = [], set()
    for c in raw:
        try:
            article = articles[int(c["article"])]
            answer, clue = c["answer"].strip().upper(), c["clue"].strip()
            evidence = squash(c["evidence"])
        except (KeyError, IndexError, ValueError, TypeError, AttributeError):
            continue
        shown = squash(article["title"] + " " + article["text"][:SHOWN_CHARS])
        if not re.fullmatch(r"[A-Z]{3,9}", answer) or answer in seen or not clue:
            continue
        if answer.lower() in re.sub(r"[^a-z]", "", clue.lower()):   # same test as the checker
            continue
        if f" {evidence} " not in f" {shown} " or answer not in evidence.split():
            continue
        seen.add(answer)
        in_headline = answer in words_of(article["title"])
        good.append({
            "answer": answer, "clue": clue, "topic": article["topic"],
            "group": "headline" if in_headline else article["topic"],
            "source": {"title": article["title"], "url": article["url"],
                       "published_date": article["published_date"]}})
    return good

def create(day, playbook=PLAYBOOK):
    path = Path("data", f"{day}.json")
    if not path.exists():
        raise SystemExit(f"No news saved for {day}. Files are in the data folder.")
    articles = pick_articles(json.loads(path.read_text(encoding="utf-8")))
    candidates = verify(llm.ask_json(make_prompt(articles, playbook)), articles)
    print(f"{len(candidates)} candidates passed the checks")
    grid = build(candidates, quota=playbook["quota"])
    if grid is None and playbook["quota"] is not None:
        print("Could not meet the quota with these words; building without it")
        grid = build(candidates)
    if grid is None:
        raise SystemExit("Could not fit 8 words from these candidates")
    words = [{k: v for k, v in w.items() if k != "group"} for w in grid.numbered_words()]
    return {"news_date": day, "grid": grid.rows(), "words": words, "plays": []}

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python creator.py YYYY-MM-DD")
    puzzle = create(sys.argv[1])
    Path("out").mkdir(exist_ok=True)
    Path("out", f"draft-{sys.argv[1]}.json").write_text(
        json.dumps(puzzle, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(puzzle["grid"]))
    for w in puzzle["words"]:
        print(f"{w['id']:4} {w['clue']}  ->  {w['answer']}")
