"""Check translated chat and subtitles in the original Premium 4.5.6 ZIP, read-only."""
import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from build_ko import LANG, ROOT, load, output_dir

WORLD = ROOT / "Cake Team Towers Chapter 3 Update #4.5.6 (Quartz Trials) (Premium).zip"
PREFIX = "/datapacks/CakeTeamPack/data/cake_team_tower/function/"
COMMAND = re.compile(r'(?:^| run )(tellraw|title) (@\w(?:\[.*?\])?|\S+) (?:(title|subtitle) )?([\[{"].+)$')
LABEL = re.compile(r'^\[((?:‹[^›]*›|[^\[\]‹\n])+)\]')


def components(node):
    # A hover tooltip is not part of the spoken line.
    if isinstance(node, list):
        for child in node:
            yield from components(child)
    elif isinstance(node, dict):
        yield node
        yield from components(node.get("extra"))
        yield from components(node.get("with"))


def render(nodes, lang):
    result = []
    for node in nodes:
        if "translate" in node:
            result.append(lang[node["translate"]])
        elif "text" in node:
            result.append(node["text"])
        elif "selector" in node:
            result.append("‹" + node["selector"] + "›")
        elif "score" in node:
            result.append("‹#›")
    return "".join(result)


def messages(archive):
    for member in archive.namelist():
        if PREFIX not in member or not member.endswith(".mcfunction"):
            continue
        path = member.partition(PREFIX)[2]
        for line, text in enumerate(archive.read(member).decode("utf-8-sig").splitlines(), 1):
            if text.lstrip().startswith("#"):
                continue
            # The lobby embeds a tellraw command in a command block.
            if "Command:'tellraw " in text:
                text = text.partition("Command:'")[2].partition("',")[0].replace("\\\\", "\\")
            match = COMMAND.search(text)
            if not match:
                continue
            command, target, kind, body = match.groups()
            if command == "title" and not kind:
                continue
            try:
                tree = json.loads(body)
            except ValueError:
                # These functions also use unquoted SNBT field names.
                tree = json.loads(re.sub(r'([{,])\s*(\w+)\s*:', r'\1"\2":', body))
            nodes = list(components(tree))
            if kind == "title" or any("translate" in node for node in nodes):
                yield path, line, text[:match.start()], target, kind or command, nodes


def audit(archive, english, korean):
    counts = Counter()
    speakers = {}
    titles, groups = {}, defaultdict(list)
    issues, pending = [], []
    for path, line, condition, target, kind, nodes in messages(archive):
        location = f"{path}:{line}"
        group = (path, condition, target)
        raw, value = render(nodes, english), render(nodes, korean)
        if [bool(s.strip()) for s in raw.split("\n")] != [bool(s.strip()) for s in value.split("\n")]:
            raise ValueError(f"line layout changed at {location}")
        labels = tuple(m[1] if (m := LABEL.match(s)) else "" for s in (raw, value))
        if kind == "title":
            titles[group] = labels
            continue
        counts[kind] += 1
        if kind == "subtitle":
            labels = titles.get(group, ("", ""))
            groups[group].append((line, raw, labels[0]))
            if not labels[0]:
                pending.append((path, line, condition, target))
        elif raw.startswith("[") and "]" not in re.sub("‹[^›]*›", "", raw):
            issues.append((location, "missing ]", "closed in Korean" if labels[1] else "open"))
            if labels[1] == "Dantui People" and "shop12_petal_park_6" in [n.get("translate") for n in nodes]:
                continue
        source, translated = labels
        if bool(source) != bool(translated):
            raise ValueError(f"speaker label changed at {location}")
        if not source:
            continue
        counts[kind + "_labels"] += 1
        name, local = (s.partition(" (‹")[0].strip() for s in labels)
        if "‹" in name or "?" in name:
            counts["anonymous"] += 1
            continue
        if speakers.setdefault(name, local) != local:
            raise ValueError(f"inconsistent speaker {name} at {location}")
        tags = re.findall(r"\btag=([A-Za-z0-9_]+)", source)
        if tags and name in {"Quartz", "Swan", "Moose", "Lazy", "Super", "Joey"}:
            if not set(tags).intersection((name, name + "Player", name + "BossDialogueSpeaker")):
                issues.append((location, name, "selector " + ", ".join(tags)))
    repeated = []
    for (path, condition, target), rows in sorted(groups.items()):
        names = sorted({name for _, _, name in rows if name})
        if len(rows) > 1 and names:
            repeated.append((path, condition, target, len(rows), len({text for _, text, _ in rows}),
                             " / ".join(names), ", ".join(str(n) for n, _, _ in rows)))
    counts.update(speakers=len(speakers), pending=len(pending), repeated=len(repeated))
    return counts, issues, repeated, pending, sorted(speakers.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    out = output_dir(parser.parse_args().out)
    extra = load(ROOT / "assets/ctt_extra/lang/ko_kr.json")
    english = load(LANG / "en_us.json") | {key: key for key in extra}
    korean = load(LANG / "ko_kr.json") | extra
    with ZipFile(WORLD) as archive:
        counts, issues, repeated, pending, speakers = audit(archive, english, korean)
    print(dict(counts))
    for issue in issues:
        print(*issue)
    if (counts["tellraw"], counts["subtitle"]) != (9077, 7663):
        raise ValueError("unexpected dialogue coverage for 4.5.6")
    out.mkdir(parents=True, exist_ok=True)
    for name, header, rows in (
        ("Subtitle-Index", ("Function", "Condition", "Audience", "Commands", "Distinct texts", "Labels", "Lines"), repeated),
        ("Unassigned", ("Function", "Line", "Condition", "Audience"), pending),
        ("Speakers", ("English", "Korean"), speakers),
    ):
        with (out / (name + ".csv")).open("w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f).writerows([header, *rows])


if __name__ == "__main__":
    main()
