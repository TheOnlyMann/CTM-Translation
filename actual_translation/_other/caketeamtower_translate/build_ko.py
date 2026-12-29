"""Split Cake Team Towers into editable files and build a Korean resource pack."""
import argparse
import csv
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
LANG = ROOT / "assets/ctt_lang/lang"
MOD = LANG / "modular"
PACK = ROOT / "resources.zip"
REVIEWED = ("trigger", "song")
PLAYERS = (
    "Ane Cylf", "Bluefunny", "CaptainFoxNewo", "Crescendon't", "dantui_people",
    "F-leef", "Fishvi", "Knuth", "Lily", "Liveny", "McHolyLord", "soul_fire_reaper",
    "Mineaster", "Nikko", "Shenmi1324", "Spamton", "Sunset_XY", "Traz", "Tsumuoi",
    "Xing Chenxc", "YuSheng", "TestBody_1", "Abas", "Coolburg", "U", "ELYunSaAT",
)
# Preserve spelling as it appears in each original line, including NPC display names.
ALIASES = ("Ane_Cylf", "Blue Funny", "Dantui People", "Dantui", "Fleef", "Shenmi",
           "Sunset XY", "Tsumugu", "Xing_Chenxc", "Xing_chen", "Xing")
PLAYER = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(
    re.escape(s) for s in sorted(PLAYERS + ALIASES, key=len, reverse=True)
) + r")(?=(?:['’]?s)?(?:[^A-Za-z0-9]|$)|[1-4]\b|Disk\b)", re.I)


def player_names(raw):
    raw = re.sub(r"\b(?:Frost Lily|Lily Pad)\b", "", raw, flags=re.I)
    return Counter(name for name in PLAYER.findall(raw)
                   if name.lower() != "u" or raw == "U" or "by U" in raw or "I'm U," in raw)


def check_players(key, raw, value):
    # Match complete display names. U in UUID and Lily in LilyPad do not count.
    found = Counter(PLAYER.findall(value))
    for name, count in player_names(raw).items():
        if found[name] < count:
            raise ValueError(f"player name changed: {key}: {name}")


CATEGORIES = ("deaths", "sign", "book", "item", "characters", "c_other")
SECTIONS = {"lobby", "floors", "misc", "advancements", "dialog", "gamemodes", "enemies", "token", "crafting"}


def parse(text):
    def unique(pairs):
        data = dict(pairs)
        if len(data) != len(pairs):
            raise ValueError("duplicate JSON key")
        return data

    data = json.loads(text, object_pairs_hook=unique)
    if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
        raise ValueError("expected a language file")
    return data


def load(path):
    return parse(path.read_text(encoding="utf-8-sig"))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=4) + "\n", encoding="utf8")


def check_keys(expected, actual, label):
    diff = expected.keys() ^ actual.keys()
    if diff:
        raise ValueError(f"{label}: {len(diff)} unmatched keys: {sorted(diff)[:5]}")


def check_text(key, raw, value):
    check_players(key, raw, value)
    if raw.strip() and not value.strip():
        raise ValueError(f"empty translation: {key}")
    for pattern in (r"%(?:\d+\$)?[sd]|%%|§.|[\ue000-\uf8ff]", r"\\n|\r|\n"):
        if re.findall(pattern, raw) != re.findall(pattern, value):
            raise ValueError(f"format changed: {key}")


def split(out, source, base):
    modules = out / "modules"
    if modules.exists():
        raise FileExistsError(f"{modules} already exists. Use build or a new output folder.")
    groups = defaultdict(dict)
    owner, reason, ko = {}, {}, {}
    for group in (*REVIEWED, *CATEGORIES):
        folder = MOD / group
        english = folder / ("en_us.json" if group in ("trigger", "deaths") else "en_us_auto.json")
        original = load(english)
        draft = {}
        if group != "c_other":
            file = "ko_kr_mt.json" if group in ("item", "sign", "book") else "ko_kr.json"
            draft = load(folder / file)
            check_keys(original, draft, group)
        for key, value in original.items():
            if source.get(key) != value and group in REVIEWED:
                raise ValueError(f"{group}: reviewed source changed: {key}")
            if key not in source:
                continue
            owner.setdefault(key, group)
            if key in draft and source[key] == value and key not in ko:
                ko[key], reason[key] = draft[key], group

    # A machine draft only fills gaps in the user's consolidated translation.
    for key in source:
        if key in base and reason.get(key) not in (*REVIEWED, "deaths", "characters"):
            ko[key], reason[key] = base[key], "ko_kr.json"
    terms = load(MOD / "characters/tr_key.json")
    for key, value in source.items():
        if value in terms:
            ko[key], reason[key] = terms[value], "tr_key.json"

    def overlay(values, label):
        for key, value in values.items():
            if key not in source:
                raise ValueError(f"{label}: unknown key {key}")
            ko[key], reason[key] = value, label

    overlay(load(ROOT / "assets/ctt_dialog/lang/ko_kr.json"), "ctt_dialog")
    overlay(load(MOD / "review.json"), "review.json")
    for group in REVIEWED:
        overlay(load(MOD / group / "ko_kr.json"), group)
    check_keys(source, ko, "split")
    for key, raw in source.items():
        prefix = key.partition("_")[0].lower()
        group = owner.get(key, prefix if prefix in SECTIONS else "other")
        groups[group][key] = raw
    for group, values in groups.items():
        save(modules / group / "en_us.json", values)
        save(modules / group / "ko_kr.json", {k: ko[k] for k in values})
    save(out / "origin.json", reason)
    print("Split:", {name: len(keys) for name, keys in groups.items()})


def merge(out, source):
    ko = {}
    for folder in sorted((out / "modules").iterdir()):
        if not folder.is_dir():
            continue
        raw, edited = load(folder / "en_us.json"), load(folder / "ko_kr.json")
        check_keys(raw, edited, folder.name)
        for key, value in raw.items():
            if key in ko or source.get(key) != value:
                raise ValueError(f"{folder.name}: duplicate or stale key {key}")
            ko[key] = edited[key]
    check_keys(source, ko, "build")
    for group in REVIEWED:
        for key, value in load(MOD / group / "ko_kr.json").items():
            if ko.get(key) != value:
                raise ValueError(f"{group}: reviewed translation changed: {key}")
    crafting = load(ROOT / "assets/custom_crafting_table/lang/ko_kr.json")
    commands = r"/[Tt]rigger\s+([a-zA-Z0-9_]+)"
    signs = defaultdict(list)
    for key, raw in source.items():
        if raw in crafting:
            ko[key] = crafting[raw]
        elif raw.startswith(("ctt_Lobby_Sign_", "ctt_Lobby_Book_")) and raw in source:
            ko[key] = ko[raw]
            raw = source[raw]
        check_text(key, raw, ko[key])
        if "_Sign_" in key:
            # A command may span two sign lines in only one language.
            signs[key.rpartition("_")[0]].append((raw, ko[key]))
        elif re.findall(commands, raw) != re.findall(commands, ko[key]):
            raise ValueError(f"command changed: {key}")
    for prefix, lines in signs.items():
        raw, value = (" ".join(column) for column in zip(*lines))
        if re.findall(commands, raw) != re.findall(commands, value):
            raise ValueError(f"sign command changed: {prefix}")
    return {k: ko[k] for k in source}


def build(out, source, base):
    ko = merge(out, source)
    origin = load(out / "origin.json")
    dialog = load(ROOT / "assets/ctt_dialog/lang/en_us.json")
    languages = {
        "ctt_lang": ko,
        "ctt_dialog": {k: ko[k] for k in dialog},
        "custom_crafting_table": load(ROOT / "assets/custom_crafting_table/lang/ko_kr.json"),
        "ctt_extra": load(ROOT / "assets/ctt_extra/lang/ko_kr.json"),
        "worldtranslation": load(ROOT / "assets/worldtranslation/lang/ko_kr.json"),
    }
    world = load(ROOT / "assets/worldtranslation/lang/en_us.json")
    check_keys(world, languages["worldtranslation"], "worldtranslation")
    for key, raw in world.items():
        check_text(key, raw, languages["worldtranslation"][key])
    check_keys(load(ROOT / "assets/custom_crafting_table/lang/en_us.json"), languages["custom_crafting_table"], "crafting")
    if languages["ctt_extra"].keys() & (ko.keys() | languages["custom_crafting_table"].keys()):
        raise ValueError("supplemental keys overlap the original languages")
    additions = {}
    for name, data in languages.items():
        member = f"assets/{name}/lang/ko_kr.json"
        save(out / member, data)
        additions[member] = (out / member).read_bytes()
    temp = out / "resources.tmp.zip"
    shutil.copyfile(PACK, temp)
    with ZipFile(temp, "a", ZIP_DEFLATED) as pack:
        if set(pack.namelist()) & additions.keys():
            raise ValueError("expected the original pack without Korean files")
        for member, data in additions.items():
            pack.writestr(member, data)
    with ZipFile(PACK) as old, ZipFile(temp) as new:
        if new.namelist() != old.namelist() + list(additions) or new.testzip():
            raise ValueError("invalid ZIP")
        for member in new.namelist():
            expected = additions[member] if member in additions else old.read(member)
            if new.read(member) != expected:
                raise ValueError(f"ZIP mismatch: {member}")
    temp.replace(out / "resources.zip")
    with (out / "changes.csv").open("w", newline="", encoding="utf-8-sig") as f:
        rows = csv.writer(f)
        rows.writerow(("line", "key", "english", "before", "after", "initial_source"))
        for line, (key, value) in enumerate(ko.items(), 2):
            if base.get(key) != value:
                rows.writerow((line, key, source[key], base.get(key), value, origin[key]))
        for key in base.keys() - ko.keys():
            rows.writerow(("", key, "", base[key], "", "obsolete"))
    print(f"Verified {len(ko)} keys and {len(additions)} Korean files: {out / 'resources.zip'}")


def output_dir(path):
    out = path.resolve()
    if ROOT not in out.parents or out.is_relative_to(ROOT / "assets"):
        raise ValueError("use a separate output folder under this project, outside assets")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("split", "build"))
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    out = output_dir(args.out)
    source = load(LANG / "en_us.json")
    with ZipFile(PACK) as pack:
        for name in ("ctt_lang", "ctt_dialog", "custom_crafting_table"):
            path = f"assets/{name}/lang/en_us.json"
            if list(parse(pack.read(path).decode("utf-8-sig")).items()) != list(load(ROOT / path).items()):
                raise ValueError(f"source differs from pack: {name}")
    (split if args.action == "split" else build)(out, source, load(LANG / "ko_kr.json"))


if __name__ == "__main__":
    main()
