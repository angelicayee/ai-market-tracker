"""Record every AI model and price on OpenRouter once a day."""
import csv
import json
import os
import urllib.request
from datetime import datetime, timezone

URL = "https://openrouter.ai/api/v1/models"


def per_million(value):
    """Turn a price per token into dollars per million tokens."""
    price = float(value or 0)
    return None if price < 0 else round(price * 1_000_000, 4)


def fetch():
    request = urllib.request.Request(URL, headers={"User-Agent": "ai-market-tracker"})
    with urllib.request.urlopen(request, timeout=60) as response:
        rows = json.load(response)["data"]
    return {
        m["id"]: {
            "name": m.get("name") or m["id"],
            "input": per_million(m.get("pricing", {}).get("prompt")),
            "output": per_million(m.get("pricing", {}).get("completion")),
        }
        for m in rows
    }


def compare(old, new):
    changes = []
    for key in sorted(new.keys() - old.keys()):
        changes.append(["added", key, "", ""])
    for key in sorted(old.keys() - new.keys()):
        changes.append(["removed", key, "", ""])
    for key in sorted(new.keys() & old.keys()):
        for side in ("input", "output"):
            if old[key][side] != new[key][side]:
                changes.append([f"{side} price", key, old[key][side], new[key][side]])
    return changes


def cell(text):
    return str(text).replace("|", "/").replace("\n", " ")


def money(value):
    return "varies" if value is None else f"${value:g}"


def readme(day, models, changes, first):
    priced = [(k, m) for k, m in models.items() if m["input"] is not None and m["output"] is not None]
    free = sum(1 for _, m in priced if m["input"] == 0 and m["output"] == 0)
    top = sorted(priced, key=lambda x: -x[1]["output"])[:10]
    out = [
        "# AI market tracker", "",
        "Every day, a robot records which AI models are on OpenRouter and what they cost.", "",
        f"**Last update:** {day}  ", f"**Models listed:** {len(models)}  ", f"**Free models:** {free}", "",
        "## Changes in the last update", "",
    ]
    if first:
        out.append("First recording. Changes will show from the next one.")
    elif not changes:
        out.append("Nothing changed.")
    else:
        out += ["| Change | Model | Before | After |", "|---|---|---|---|"]
        for kind, key, before, after in changes[:50]:
            is_price = "price" in kind
            out.append(f"| {kind} | {cell(key)} | {money(before) if is_price else ''} | {money(after) if is_price else ''} |")
    out += ["", "## Most expensive models", "", "Dollars per million tokens.", "",
            "| Model | Input | Output |", "|---|---|---|"]
    out += [f"| {cell(m['name'])} | {money(m['input'])} | {money(m['output'])} |" for _, m in top]
    out += ["", "## Files", "", "- `data/latest.json`: the newest list",
            "- `data/history/`: one list per day", "- `data/changes.csv`: every change found", "",
            "Source: OpenRouter's public model list. Not affiliated with OpenRouter.", ""]
    return "\n".join(out)


def main():
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    models = fetch()
    if len(models) < 20:
        raise SystemExit("The list looks incomplete, so nothing was saved.")
    os.makedirs("data/history", exist_ok=True)
    first = not os.path.exists("data/latest.json")
    old = {}
    if not first:
        with open("data/latest.json", encoding="utf-8") as f:
            old = json.load(f)
    changes = [] if first else compare(old, models)

    with open("data/latest.json", "w", encoding="utf-8") as f:
        json.dump(models, f, indent=1, sort_keys=True, ensure_ascii=False)
    with open(f"data/history/{day}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "input_per_million", "output_per_million"])
        w.writerows([k, m["input"], m["output"]] for k, m in sorted(models.items()))
    is_new = not os.path.exists("data/changes.csv")
    with open("data/changes.csv", "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if is_new:
            w.writerow(["date", "change", "model", "before", "after"])
        w.writerows([day, *c] for c in changes)
    with open("README.md", "w", encoding="utf-8") as f:
        f.write(readme(day, models, changes, first))
    print(f"{len(models)} models, {len(changes)} changes")


if __name__ == "__main__":
    main()
