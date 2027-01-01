"""Phase 5: 5 rounds of create, play, learn. Usage: python loop.py [day1 ... day5]"""
import json
import sys
from pathlib import Path

import creator
import llm
from grid import build
from player import PERSONAS, play_all

LEVELS = [
    "Write a very direct clue naming the people, place or event involved. "
    "Prefer common words and famous names as answers.",
    "Write a short, fair clue that relies on what the article says.",
    "Write an indirect clue that needs a detail from deep in the article.",
]
GROUPS = ("headline", "sports", "entertainment", "current_affairs")

def group_of(word):
    in_title = word["answer"] in creator.words_of(word["source"]["title"])
    return "headline" if in_title else word["topic"]

def make_puzzle(day, state):
    """Build one puzzle using what the creator has learned so far."""
    articles = json.loads(Path("data", f"{day}.json").read_text(encoding="utf-8"))
    rules = [LEVELS[state["level"]]] + state["lessons"]
    quota = state["quota"]
    if quota:
        rules.append(f"About {quota['headline']} in every 8 answers must be "
                     "words that appear in a headline.")
    for seed in range(3):   # another set of articles if the words do not fit
        chosen = creator.pick_articles(articles, seed)
        prompt = creator.make_prompt(chosen, {"clue_style": " ".join(rules)})
        words = creator.verify(llm.ask_json(prompt), chosen)
        grid = None
        # Try the exact mix first, then allow 1 or 2 extra per group, then any mix.
        for slack in (0, 1, 2):
            if quota and not grid:
                grid = build(words, tries=1000,
                             quota={g: quota[g] + slack for g in GROUPS})
        grid = grid or build(words)
        if grid:
            final = [{k: v for k, v in w.items() if k != "group"}
                     for w in grid.numbered_words()]
            return {"news_date": day, "grid": grid.rows(), "words": final}, articles
    raise SystemExit(f"Could not make a puzzle for {day}")

def loss(scores):
    """0 means every persona solved 5 or 6."""
    return sum(max(0, 5 - s) + max(0, s - 6) for s in scores.values())

def adjust(mix, level, scores):
    """Decide the next word mix and clue level from the scores alone."""
    quota, changes = dict(mix), []

    def move(src, dst):
        if src != dst and quota[src] > 0:
            quota[src] -= 1
            quota[dst] += 1
            changes.append(f"one word from {src} to {dst}")

    topic = {p: PERSONAS[p][0] for p in PERSONAS}
    low = [p for p in scores if scores[p] < 5]
    high = [p for p in scores if scores[p] > 6]
    worst, best = min(scores, key=scores.get), max(scores, key=scores.get)
    if len(low) >= 2 and not high:
        donor = max(topic.values(), key=quota.get)
        move(donor, "headline")
        if level > 0:
            level -= 1
            changes.append("more direct clues")
    elif len(high) >= 2 and not low:
        move("headline", topic[worst])
        if level < 2:
            level += 1
            changes.append("less direct clues")
    elif low:
        donor = topic[best] if quota[topic[best]] else "headline"
        move(donor, topic[worst])
    elif high:
        move(topic[best], topic[worst])
    return quota, level, changes

def lesson_from(puzzle, plays):
    """Ask the model why nobody solved some clues, as one rule for next time."""
    solved = {a["word"] for p in plays for a in p["attempts"]
              for w in puzzle["words"]
              if a["word"] == w["id"] and a["guess"] == w["answer"]}
    missed = [w for w in puzzle["words"] if w["id"] not in solved]
    if not missed:
        return None
    listing = "\n".join(f"- {w['clue']} (answer {w['answer']})" for w in missed)
    reply = llm.ask_json(
        f"No player could solve these crossword clues:\n{listing}\n"
        "Give one short general rule for writing better clues or picking better "
        'answers. Do not mention these answers. Reply as JSON: {"lesson": "..."}')
    return reply.get("lesson") if isinstance(reply, dict) else None

def main(days):
    state = {"quota": None, "level": 1, "lessons": []}
    best = None
    log = ["# Improvement log", ""]
    Path("out").mkdir(exist_ok=True)
    for number, day in enumerate(days, 1):
        print(f"\nRound {number}: {day}")
        puzzle, articles = make_puzzle(day, state)
        puzzle = {"puzzle_id": f"round-{number}", **puzzle,
                  "plays": play_all(puzzle, articles)}
        Path("out", f"round-{number}.json").write_text(
            json.dumps(puzzle, indent=1, ensure_ascii=False), encoding="utf-8")

        scores = {p["persona"]: p["words_solved"] for p in puzzle["plays"]}
        mix = {g: sum(group_of(w) == g for w in puzzle["words"]) for g in GROUPS}
        score = loss(scores)
        if best is None or score <= best["loss"]:
            best = {"loss": score, "mix": mix, "scores": scores,
                    "state": dict(state, quota=mix)}
        # A clearly worse round means the last change hurt: go back to the best.
        went_back = score > best["loss"] + 1
        base = (best["mix"], best["state"]["level"], best["scores"]) if went_back \
            else (mix, state["level"], scores)
        quota, level, changes = adjust(*base)
        lesson = lesson_from(puzzle, puzzle["plays"])
        lessons = (state["lessons"] + ([str(lesson)] if lesson else []))[-2:]

        log += [f"## Round {number} ({day})",
                f"- Solved: {scores}",
                f"- Distance from target: {score}",
                f"- Word mix used: {mix}, clue level {state['level']}",
                f"- Returned to best earlier settings first: {'yes' if went_back else 'no'}",
                f"- Change: {', '.join(changes) or 'none to mix or clue level'}",
                f"- New lesson: {lesson or 'none'}", ""]
        state = {"quota": quota, "level": level, "lessons": lessons}
        Path("improvement_log.md").write_text("\n".join(log), encoding="utf-8")
        Path("out", "playbook.json").write_text(json.dumps(state, indent=1), encoding="utf-8")
        Path("out", "best_playbook.json").write_text(
            json.dumps(best["state"], indent=1), encoding="utf-8")
    print("\nDone. Read improvement_log.md")

if __name__ == "__main__":
    days = sys.argv[1:] or sorted(p.stem for p in Path("data").glob("*.json"))[:5]
    if len(days) != 5:
        raise SystemExit(f"Need 5 days of news, got {len(days)}: {days}")
    main(days)