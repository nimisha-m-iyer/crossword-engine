"""Phase 4: three personas solve a puzzle. Usage: python player.py 2026-12-31"""
import json
import math
import re
import sys
from pathlib import Path

import llm

# topic read in full, misses in a row before giving up (fixed by the assignment)
PERSONAS = {
    "sports_fan": ("sports", 3),
    "entertainment_fan": ("entertainment", 4),
    "current_affairs_fan": ("current_affairs", 6),
}

def tokens(text):
    return set(re.findall(r"[a-z]{3,}", text.lower()))

def memory(articles, topic):
    """What the persona has read: its own topic in full, headlines for the rest."""
    notes = []
    for a in articles:
        if a["topic"] != topic:
            notes.append(a["title"])
            continue
        text = a["text"]
        notes += [f"{a['title']}: {text[i:i + 600]}" for i in range(0, len(text), 600)]
    return notes

def recall(clue, notes, k=4):
    """Find the notes sharing the most words with the clue. Rare words count more."""
    sets = [tokens(n) for n in notes]
    weight = {t: math.log(1 + len(notes) / (1 + sum(t in s for s in sets)))
              for t in tokens(clue)}
    scored = sorted(((sum(weight[t] for t in weight if t in s), n)
                     for s, n in zip(sets, notes)), reverse=True)
    return scored[:k]

def guess(clue, pattern, found):
    notes = "\n".join(f"- {n}" for _, n in found)
    prompt = f"""Solve one crossword clue about today's news.
Notes from what you read:
{notes}

Clue: {clue}
The answer is one word of {len(pattern)} letters. Known letters: {" ".join(pattern)}
Reply with only JSON: {{"answer": "WORD"}}. Use "" if you do not know."""
    try:
        reply = llm.ask_json(prompt)
    except SystemExit as error:
        if "usable JSON" not in str(error):
            raise
        return ""
    answer = reply.get("answer", "") if isinstance(reply, dict) else ""
    return re.sub(r"[^A-Z]", "", str(answer).upper())

def cells(word):
    dr, dc = (0, 1) if word["direction"] == "across" else (1, 0)
    return [(word["row"] + dr * i, word["col"] + dc * i)
            for i in range(len(word["answer"]))]

def play(puzzle, articles, persona):
    topic, limit = PERSONAS[persona]
    notes = memory(articles, topic)
    left = list(puzzle["words"])
    filled, attempts, streak, solved = {}, [], 0, 0
    while left and streak < limit:
        # Like a person: try the clue that feels most familiar or has most letters.
        def ease(w):
            known = sum(c in filled for c in cells(w)) / len(w["answer"])
            return recall(w["clue"], notes, 1)[0][0] + 10 * known
        word = max(left, key=ease)
        left.remove(word)
        # The player sees only the clue, the length and letters it has already solved.
        pattern = "".join(filled.get(c, "_") for c in cells(word))
        answer = guess(word["clue"], pattern, recall(word["clue"], notes))
        attempts.append({"word": word["id"], "guess": answer})
        # Only this referee part looks at the real answer.
        if answer == word["answer"]:
            filled.update(zip(cells(word), answer))
            solved, streak = solved + 1, 0
        else:
            streak += 1
        print(f"  {persona}: {word['id']} {answer or '(no idea)'}")
    return {"persona": persona, "attempts": attempts,
            "gave_up": streak >= limit, "words_solved": solved}

def play_all(puzzle, articles):
    return [play(puzzle, articles, p) for p in PERSONAS]

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python player.py YYYY-MM-DD")
    day = sys.argv[1]
    puzzle = json.loads(Path("out", f"draft-{day}.json").read_text(encoding="utf-8"))
    articles = json.loads(Path("data", f"{day}.json").read_text(encoding="utf-8"))
    puzzle = {"puzzle_id": "draft", **puzzle, "plays": play_all(puzzle, articles)}
    Path("out", f"played-{day}.json").write_text(
        json.dumps(puzzle, indent=1, ensure_ascii=False), encoding="utf-8")
    for p in puzzle["plays"]:
        print(f"{p['persona']}: solved {p['words_solved']} of 8")