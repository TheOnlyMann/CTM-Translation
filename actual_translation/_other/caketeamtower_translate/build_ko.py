"""Analyze a CTT world, apply reviewed sources, or build the Korean resource pack."""
import argparse
import csv
import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from analyze_map import BOOK, COMMAND, SIGN, scan

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
NEXT = WORK / "next"
LANG = ROOT / "assets/ctt_lang/lang"
MAIN = "ctt_lang"
EXTRA = "ctt_extra"
WORLD = "worldtranslation"
CRAFT = "custom_crafting_table"
MENU = "ctt_dialog"
SCAN_VERSION = 2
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


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def table(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([header, *rows])


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def state(root):
    # Protect both current translations and the analyzed candidate against concurrent edits.
    return {p.relative_to(root).as_posix(): digest(p) for name in ("assets", "analysis")
            for p in sorted((root / name).rglob("*")) if p.is_file()}


def lang(root, name=MAIN):
    return root / "assets" / name / "lang"


def modules(root):
    return lang(root) / "modular"


def source_hash(values):
    # Git may convert newlines. Only the ordered language entries matter.
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()


def source_files(root):
    return {p.parent.parent.name: load(p) for p in sorted((root / "assets").glob("*/lang/en_us.json"))}


def packed_source(pack, target):
    sources = {}
    if len(pack.namelist()) != len(set(pack.namelist())):
        raise ValueError("duplicate ZIP entry")
    for path in pack.namelist():
        m = re.fullmatch(r"assets/([a-z0-9_.-]+)/lang/([a-z]{2,3}_[a-z0-9_]+)\.json", path)
        if not m:
            continue
        name, locale = m.groups()
        if name in (".", "..", EXTRA, WORLD):
            raise ValueError(f"invalid or reserved namespace: {name}")
        if locale == "ko_kr":
            raise ValueError(f"already localized, supply original pack: {path}")
        data = pack.read(path)
        if locale == "en_us":
            sources[name] = parse(data.decode("utf-8-sig"))
        if target:
            out = target / path
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
    if MAIN not in sources:
        raise ValueError("missing assets/ctt_lang/lang/en_us.json")
    return sources


def extract(world, candidate):
    fingerprint = digest(world)
    with ZipFile(world) as archive:
        packs = []
        for name in archive.namelist():
            if not name.endswith("resources.zip"):
                continue
            prefix = name.removesuffix("resources.zip").removesuffix("resourcepacks/")
            if prefix + "level.dat" in archive.namelist() and name in (
                    prefix + "resources.zip", prefix + "resourcepacks/resources.zip"):
                packs.append((name, prefix))
        if len(packs) != 1:
            raise ValueError(f"expected one embedded resources.zip beside level.dat: {packs}")
        member, prefix = packs[0]
        packfile = candidate / "resources.zip"
        with archive.open(member) as src, packfile.open("wb") as dest:
            shutil.copyfileobj(src, dest)
        with ZipFile(packfile) as pack:
            sources = packed_source(pack, candidate)
        en = sources[MAIN]
        cache = WORK / "cache" / f"{fingerprint}-{SCAN_VERSION}.json"
        if not cache.exists():
            result = scan(archive, prefix, en)
            write(cache.with_suffix(".tmp"), result)
            cache.with_suffix(".tmp").replace(cache)
        result = read(cache)
        for path in archive.namelist():
            if path.startswith(prefix + "datapacks/") and path.endswith("/ctt_lang/lang/en_us.json"):
                copy = parse(archive.read(path).decode("utf-8-sig"))
                if copy != en:
                    result["warnings"].append(
                        f"{path}: {len(en.keys() ^ copy.keys())} key differences, "
                        f"{sum(copy[k] != en[k] for k in copy.keys() & en.keys())} text differences")
    meta = dict(world=world.relative_to(ROOT).as_posix(), world_sha256=fingerprint,
                pack_sha256=digest(packfile), member=member, stats=result["stats"], scan=SCAN_VERSION)
    return sources, meta, result


def materialize(lines, values):
    return ["".join(values.get(x[1:], x[1:]) if x.startswith("@") else x for x in row) for row in lines]


def role_map(en, result, previous):
    roles = {}
    for key in en:
        prefix = key.partition("_")[0].lower()
        group = {"items": "item", "gamemodes": "gamemodes"}.get(prefix, prefix)
        if group not in SECTIONS | {"item"}:
            group = "other"
        if previous.get(key) in ('item', 'deaths', 'song', 'trigger'):
            group = previous[key]
        if re.match(r"^Misc_(?:Song_|.*_Function_Misc_Song_)", key, re.I):
            group = "song"
        if SIGN.match(key):
            group = "sign"
        if BOOK.match(key):
            group = "book"
        roles[key] = group
    for group in ("book", "sign", "deaths", "song", "trigger"):
        for key in result["groups"].get(group, []):
            if key in en:
                roles[key] = group
    return roles


def protection(en, result):
    locked, faces = set(), []
    targets = set(result["objectives"])
    warnings = result["warnings"]
    for row in result["help"]:
        key = row[0]
        name = en.get(key, "").strip()
        if not re.fullmatch(r"[a-zA-Z0-9_.+-]+", name):
            warnings.append(f"check Help structure: {row}")
            continue
        locked.add(key)
        if name not in targets:
            matches = [n for n in targets if n.lower() == name.lower()]
            warnings.append(f"Help {key}: {name!r} not registered exactly, candidates {matches}")
    if not locked:
        warnings.append("No Help command names detected. Check the Help function.")
    for kind, place, lines in result["pages"]:
        if kind != "sign":
            continue
        raw = materialize(lines, en)
        if "/trigger" not in " ".join(raw).lower():
            continue
        faces.append([place, lines])
        for i, row in enumerate(lines):
            if i and re.fullmatch(r"\s*/trigger\s*", raw[i - 1], re.I) and len(row) == 1:
                # A stand-alone command name is not a natural-language word.
                if row[0].startswith("@") and re.fullmatch(r"[\w.+-]+", raw[i].strip(), re.ASCII):
                    if row[0][1:] in en:
                        locked.add(row[0][1:])
    for key, value in en.items():
        for token in commands(value):
            if token.split()[1] not in targets:
                warnings.append(f"source command {key}: {token}")
    return sorted(locked), faces


def resolve(root, sources, mapping):
    """Each main key has exactly one owner. Resolve links before format checks."""
    md = modules(root)
    langs = {n: load(lang(root, n) / "ko_kr.json") for n in sources if n != MAIN}
    for n, values in langs.items():
        check_keys(sources[n], values, n)
    extra = lang(root, EXTRA) / "ko_kr.json"
    if extra.exists():
        langs[EXTRA] = load(extra)
    en = sources[MAIN]
    terms = load(md / "characters/tr_key.json")
    composers = load(md / "song/composers.json")
    ko = {}
    owners = {}

    def assign(k, value, owner):
        if k in ko or k not in en:
            raise ValueError(f"duplicate or unknown {owner} key: {k}")
        ko[k], owners[k] = value, owner

    for path in sorted(md.glob("*/ko_kr.json")):
        group = path.parent.name
        english = load(path.with_name("en_us.json"))
        translated = load(path)
        check_keys(english, translated, group)
        for k, raw in english.items():
            if en.get(k) != raw:
                raise ValueError(f"stale {group} source: {k}")
            assign(k, translated[k], group)
    for k in mapping["locked"]:
        assign(k, en[k], "locked")
    for k in mapping["terms"]:
        assign(k, terms[en[k]], "characters/tr_key")
    if any(not v.strip() for v in composers.values()):
        raise ValueError("empty composer name")
    for k, parts in mapping["credits"].items():
        assign(k, "".join(composers[v[0]] if isinstance(v, list) else v for v in parts), "song/composers")
    for k, (ns, ref) in mapping["links"].items():
        if ns != MAIN:
            assign(k, langs[ns][ref], ns)
    for k, (ns, ref) in mapping["links"].items():
        if ns == MAIN:
            if ref not in ko:
                raise ValueError(f"unresolved or circular reference: {k} -> {ref}")
            assign(k, ko[ref], f"ref:{ref}")
    check_keys(en, ko, MAIN)
    langs[MAIN] = {k: ko[k] for k in en}
    return langs, owners


def credit_names(text):
    if " (Arranged by " in text or " (편곡: " in text:
        text = text.removesuffix(")")
    return re.split(r",? (?:and |및 |& )|, | \(Arranged by | \(편곡: ", text)


def seed_composers(en, ko):
    # Infer individual names only where the reviewed credit has parallel components.
    pairs = defaultdict(Counter)
    for k, raw in en.items():
        if not raw.startswith(" By ") or not ko.get(k, "").startswith(" - "):
            continue
        names, names_ko = credit_names(raw[4:]), credit_names(ko[k][3:])
        if len(names) == len(names_ko):
            for name, local in zip(names, names_ko):
                if name and local:
                    pairs[name][local] += 1
    return {name: counts.most_common(1)[0][0] for name, counts in sorted(pairs.items())}


def credit(raw, value, composers):
    names = credit_names(raw[4:])
    if not names or not all(n in composers for n in names):
        return None
    if not value:
        value = " - " + raw[4:].replace(" and ", " 및 ").replace(" (Arranged by ", " (편곡: ")
        for name in names:
            value = value.replace(name, composers[name], 1)
    result = []
    for name in names:
        before, sep, value = value.partition(composers[name])
        if not sep:
            return None
        result.extend([before, [name]])
    return result + [value]

def previous_data():
    """Bootstrap once from the archived consolidated translation."""
    if (ROOT / "analysis/source.json").is_file():
        sources, values, _, mapping = active()
        roles = {k: group for group, keys in mapping["groups"].items() for k in keys}
        return ROOT, sources, values, roles, mapping
    old = ROOT / "_old"
    if (ROOT / "assets").exists():
        raise ValueError("active assets are missing analysis metadata")
    sources = source_files(old)
    values = {n: load(lang(old, n) / "ko_kr.json") for n in sources}
    if lang(old, EXTRA).exists():
        values[EXTRA] = load(lang(old, EXTRA) / "ko_kr.json")
    roles = {}
    for group in ("item", "deaths", "song", "trigger"):
        path = modules(old) / group / ("en_us.json" if group in ("deaths", "trigger") else "en_us_auto.json")
        if path.exists():
            roles.update(dict.fromkeys(load(path), group))
    return old, sources, values, roles, {}


def generate(candidate, sources, meta, result):
    prev, old, before, roles, mapping = previous_data()
    en = sources[MAIN]
    old_en, old_ko = old.get(MAIN, {}), before.get(MAIN, {})
    terms_path = modules(prev) / "characters/tr_key.json"
    composer_path = modules(prev) / "song/composers.json"
    terms = load(terms_path) if terms_path.exists() else {}
    composers = load(composer_path) if composer_path.exists() else seed_composers(old_en, old_ko)
    terms = {word: value for word, value in terms.items() if not word.startswith(" By ")}
    locked, faces = protection(en, result)
    groups = role_map(en, result, roles)
    for k in sorted(set(mapping.get("locked", [])) - set(locked)):
        if k in en:
            result["warnings"].append(f"previous command no longer identified: {k}")
            if groups[k] == "trigger" and re.fullmatch(r"[a-zA-Z0-9_.+-]+", en[k].strip()):
                locked.append(k)
    warnings = result["warnings"]
    changes = []
    md = modules(candidate)
    write(md / "characters/tr_key.json", terms)
    write(md / "song/composers.json", composers)
    all_keys = set().union(*(d.keys() for d in sources.values()))
    old_extra = before.get(EXTRA, {})
    extra = {k: v for k, v in old_extra.items() if k not in all_keys}
    write(lang(candidate, EXTRA) / "ko_kr.json", extra)
    if WORLD in old:
        sources[WORLD] = old[WORLD]
        write(lang(candidate, WORLD) / "en_us.json", old[WORLD])
    aliases = defaultdict(list)
    for k, raw in old_en.items():
        if k in old_ko:
            aliases[raw].append(k)
    for ns, values in old.items():
        for k in sorted(values.keys() - sources.get(ns, {}).keys()):
            changes.append(["removed", ns, k, values[k], "", before[ns].get(k, ""), ""])
    links, credits, linked_terms = {}, {}, set()
    grouped = defaultdict(dict)
    for ns, source in sources.items():
        target = {}
        for k, raw in source.items():
            previous = old.get(ns, {}).get(k)
            value = before.get(ns, {}).get(k, "")
            status = ""
            suggestion = value
            if previous != raw:
                status = "added" if previous is None else "text changed"
                value = ""
                if k in old_extra:
                    suggestion = old_extra[k]
                    status = "now defined in pack"
                elif previous is None and ns == MAIN and len(aliases[raw]) == 1:
                    suggestion = old_ko[aliases[raw][0]]
            elif ns == MAIN and mapping:
                if roles.get(k) != groups[k] or mapping["contexts"].get(k) != result["contexts"].get(k):
                    status = "context changed"
            if ns == MAIN:
                group = groups[k]
                if k in locked:
                    if value != raw:
                        status = "protected name"
                    value = raw
                elif k in sources.get(MENU, {}):
                    if sources[MENU][k] != raw:
                        raise ValueError(f"conflicting language definitions: {k}")
                    links[k] = [MENU, k]
                elif raw in sources.get(CRAFT, {}):
                    links[k] = [CRAFT, raw]
                elif raw in en and (SIGN.match(raw) or BOOK.match(raw)) and k != raw:
                    links[k] = [MAIN, raw]
                elif group == "song" and raw.startswith(" By "):
                    parts = credit(raw, value, composers)
                    if parts:
                        credits[k] = parts
                    elif status:
                        warnings.append(f"check composer spelling: {k} {raw}")
                elif group not in ("sign", "book", "trigger", "song", "deaths") and raw in terms:
                    if value == terms[raw] or (previous is None and group == "other" and not value):
                        linked_terms.add(k)
                        value = terms[raw]
                    elif not value:
                        suggestion = terms[raw]
                if k not in locked and k not in links and k not in credits and k not in linked_terms:
                    grouped[group][k] = value
            else:
                target[k] = value
            if status:
                changes.append([status, ns, k, previous, raw, suggestion, value])
        if ns != MAIN:
            write(lang(candidate, ns) / "ko_kr.json", target)
    # Preserve visual reading order for editable page and sign keys, including shared lines.
    for kind, values in grouped.items():
        if kind in ("sign", "book"):
            ordered = {}
            for role, _, lines in result["pages"]:
                if kind == role:
                    for row in lines:
                        for p in row:
                            if p.startswith("@") and p[1:] in values:
                                ordered[p[1:]] = values[p[1:]]
            grouped[kind] = ordered | values
    for group, values in grouped.items():
        write(md / group / "en_us.json", {k: en[k] for k in values})
        write(md / group / "ko_kr.json", values)
    groups_by_name = defaultdict(list)
    for k, group in groups.items():
        groups_by_name[group].append(k)
    new_map = dict(locked=locked, faces=faces, terms=sorted(linked_terms), credits=credits, links=links,
                   groups=groups_by_name, contexts=result["contexts"])
    analysis = candidate / "analysis"
    write(analysis / "source.json", meta)
    languages, owners = resolve(candidate, sources, new_map)
    missing = result["extra"]
    prior_missing = set(mapping.get("missing", []))
    unclassified = sorted(missing.keys() - all_keys - extra.keys())
    new_map["missing"] = unclassified
    new_map["sources"] = {n: source_hash(values) for n, values in sources.items()}
    write(analysis / "mapping.json", new_map)
    review = candidate / "review"
    table(review / "changes.csv", ["status", "namespace", "key", "old English", "English", "prior or suggested", "candidate"],
          ([s, n, k, old_raw, raw, hint, languages.get(n, {}).get(k, "")] for s, n, k, old_raw, raw, hint, _ in changes))
    table(review / "references.csv", ["status", "key", "first use"],
          (["known" if k in prior_missing else "check", k, missing[k][0]] for k in unclassified))
    for k in sorted(extra.keys() - missing.keys()):
        warnings.append(f"ctt_extra no longer referenced by scan: {k}")
    write(review / "warnings.json", warnings)
    reports(review, result, en, languages[MAIN], owners, extra)
    print("Analysis:", meta["stats"], "changes:", dict(Counter(r[0] for r in changes)))
    print("Checked Help rows:", len(result["help"]), "warnings:", len(warnings),
          "unclassified references:", len(unclassified))


def reports(folder, result, en, ko, owners, extra):
    ko = ko | extra
    owners = owners | dict.fromkeys(extra, EXTRA)
    def pages(kind):
        for role, location, rows in result["pages"]:
            if role != kind:
                continue
            for i, (line, raw, value) in enumerate(zip(rows, materialize(rows, en), materialize(rows, ko)), 1):
                refs = [v[1:] for v in line if v.startswith("@")]
                yield [location, i, " | ".join(refs), raw, value, " | ".join(owners.get(k, "external") for k in refs)]
    for kind in ("sign", "book"):
        table(folder / f"{kind}.csv", ["location", "line", "keys", "English", "Korean", "edit in"], pages(kind))
    table(folder / "deaths.csv", ["source", "components", "English", "Korean"],
          ([loc, " | ".join(parts), materialize([parts], en)[0], materialize([parts], ko)[0]]
           for loc, parts in result["deaths"]))
    table(folder / "help.csv", ["name key", "command", "condition", "description key", "English", "Korean"],
          ([row[0], "/trigger " + en.get(row[0], row[0]).strip(),
            "".join(ko.get(k, k) for k in row[1:-1]), row[-1], en.get(row[-1]), ko.get(row[-1])]
           for row in result["help"]))
    table(folder / "literal-pages.csv", ["kind", "location", "line", "literal text"],
          ([kind, place, i, part] for kind, place, lines in result["pages"]
           for i, row in enumerate(lines, 1) for part in row
           if not part.startswith("@") and re.search("[a-zA-Z]", part)))
    for kind in ("trigger", "deaths", "song", "sign", "book"):
        table(folder / f"{kind}-functions.csv", ["source", "ordered keys", "English", "Korean"],
              ([place, " | ".join(row), " | ".join(en.get(k, k) for k in row),
                " | ".join(ko.get(k, k) for k in row)]
               for role, place, row in result["events"] if kind == role))
    table(folder / "commands.csv", ["key", "owner", "English", "Korean"],
          ([k, owners[k], raw, ko[k]] for k, raw in en.items()
           if "/trigger" in raw.lower() or owners[k] == "locked"))
    table(folder / "speakers.csv", ["dialogue", "speaker keys", "English", "Korean"],
          ([k, " | ".join(names), en.get(k), ko.get(k)] for k, names in result["speakers"].items()))
    table(folder / "lookup.csv", ["key", "edit in", "English", "Korean"],
          ([k, owners[k], raw, ko[k]] for k, raw in en.items()))


def move(src, dest):
    # On Windows an open directory handle can prevent renaming a whole tree.
    if dest.exists():
        raise FileExistsError(dest)
    try:
        src.rename(dest)
    except PermissionError:
        if not src.is_dir():
            raise
        dest.mkdir()
        done = []
        try:
            for child in list(src.iterdir()):
                move(child, dest / child.name)
                done.append(child.name)
            src.rmdir()
        except OSError:
            for name in reversed(done):
                move(dest / name, src / name)
            dest.rmdir()
            raise


def timestamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def analyze(world):
    world = world.resolve()
    if ROOT not in world.parents or not world.is_file():
        raise ValueError("place the original world ZIP inside the project")
    if NEXT.exists():
        raise FileExistsError("work/next already exists. Apply it or rename the folder first.")
    baseline = state(ROOT)
    with TemporaryDirectory(dir=WORK) as folder:
        candidate = Path(folder)
        sources, meta, result = extract(world, candidate)
        generate(candidate, sources, meta, result)
        snapshot = {"before": baseline, "after": state(candidate)}
        NEXT.mkdir()
        for entry in list(candidate.iterdir()):
            move(entry, NEXT / entry.name)
        # A partial transfer must never be treated as an applicable update.
        write(NEXT / "snapshot.json", snapshot)
    print("Review work/next/review before apply. Active assets unchanged.")


def apply():
    saved = read(NEXT / "snapshot.json")
    if saved["before"] != state(ROOT) or saved["after"] != state(NEXT):
        raise ValueError("assets or candidate changed after analysis. Preserve work/next and analyze again.")
    unexpected = {p.name for p in NEXT.iterdir()} - {"resources.zip", "analysis", "assets", "review", "snapshot.json"}
    if unexpected:
        raise ValueError(f"unexpected files in work/next: {unexpected}")
    if digest(NEXT / "resources.zip") != read(NEXT / "analysis/source.json")["pack_sha256"]:
        raise ValueError("candidate ZIP changed")
    backup = WORK / "history" / timestamp()
    backup.mkdir(parents=True)
    moved = []
    try:
        for path in ("assets", "analysis", "work/resources.zip", "work/review"):
            target = ROOT / path
            if target.exists():
                old = backup / target.name
                move(target, old)
                moved.append((old, target))
            src = NEXT / target.name
            move(src, target)
            moved.append((target, src))
    except OSError:
        for dest, src in reversed(moved):
            move(dest, src)
        raise
    (NEXT / "snapshot.json").rename(backup / "snapshot.json")
    NEXT.rmdir()
    print("Applied assets. Previous state:", backup.relative_to(ROOT))

def commands(text):
    # Nonbreaking spaces are common in the lobby book and command blocks.
    return COMMAND.findall(text.replace("\u00a0", " "))


def validate(sources, languages, mapping):
    en, ko = sources[MAIN], languages[MAIN]
    seen = {}
    covered = set()
    for place, lines in mapping["faces"]:
        raw = " ".join(materialize(lines, en))
        value = " ".join(materialize(lines, ko))
        if commands(raw) != commands(value):
            raise ValueError(f"sign command changed: {place}")
        covered.update(p[1:] for row in lines for p in row if p.startswith("@"))
    for key in mapping["locked"]:
        if ko[key] != en[key]:
            raise ValueError(f"protected name changed: {key}")
    for ns, data in languages.items():
        if ns in sources:
            check_keys(sources[ns], data, ns)
        for key, value in data.items():
            if key in seen and (seen[key] != value or ns == EXTRA or key in languages.get(EXTRA, {})):
                raise ValueError(f"conflicting translation across namespaces: {key}")
            seen[key] = value
            if ns == EXTRA:
                if not value.strip():
                    raise ValueError(f"empty extra: {key}")
                continue
            raw = sources[ns][key]
            if ns == MAIN and key in mapping["links"]:
                origin, target = mapping["links"][key]
                raw = sources[origin][target]
            check_text(key, raw, value)
            if ns == MAIN and key in covered:
                continue
            if commands(raw) != commands(value):
                raise ValueError(f"command changed: {key}")


def active():
    mapping = read(ROOT / "analysis/mapping.json")
    sources = source_files(ROOT)
    if mapping["sources"] != {n: source_hash(values) for n, values in sources.items()}:
        raise ValueError("English sources changed. Run analyze on the original ZIP.")
    languages, owners = resolve(ROOT, sources, mapping)
    return sources, languages, owners, mapping


def package(packfile, target, languages):
    additions = {}
    for ns, data in languages.items():
        path = f"assets/{ns}/lang/ko_kr.json"
        write(target / path, data)
        additions[path] = (target / path).read_bytes()
    output = target / "resources.zip"
    shutil.copyfile(packfile, output)
    with ZipFile(output, "a", ZIP_DEFLATED) as pack:
        if additions.keys() & set(pack.namelist()):
            raise ValueError("original resource pack already contains Korean files")
        for name, data in additions.items():
            pack.writestr(name, data)
    with ZipFile(packfile) as old, ZipFile(output) as new:
        if new.namelist() != old.namelist() + list(additions):
            raise ValueError("invalid ZIP entries")
        for name in new.namelist():
            expected = additions[name] if name in additions else old.read(name)
            if new.read(name) != expected:
                raise ValueError(f"ZIP mismatch: {name}")


def original_world(meta):
    path = (ROOT / meta["world"]).resolve()
    if ROOT not in path.parents or not path.is_file() or digest(path) != meta["world_sha256"]:
        raise ValueError(f"expected original ZIP at {meta['world']}. For another version run analyze and apply.")
    return path


def build(include_world=False):
    sources, languages, owners, mapping = active()
    meta = read(ROOT / "analysis/source.json")
    if not include_world:
        languages.pop(WORLD, None)
    elif WORLD not in languages:
        raise ValueError("no supplemental world translation")
    validate(sources, languages, mapping)
    packfile = WORK / "resources.zip"
    if not packfile.exists():
        with ZipFile(original_world(meta)) as world, world.open(meta["member"]) as src:
            with TemporaryDirectory(dir=WORK) as folder:
                temp = Path(folder) / "resources.zip"
                with temp.open("wb") as dest:
                    shutil.copyfileobj(src, dest)
                if digest(temp) != meta["pack_sha256"]:
                    raise ValueError("embedded pack does not match analysis")
                temp.rename(packfile)
    if digest(packfile) != meta["pack_sha256"]:
        raise ValueError("unexpected pack. Run analyze and apply first.")
    with ZipFile(packfile) as pack:
        for ns, data in packed_source(pack, None).items():
            if list(data.items()) != list(sources[ns].items()):
                raise ValueError(f"pack differs from {ns}")
    with TemporaryDirectory(dir=WORK) as folder:
        out = Path(folder) / "release"
        package(packfile, out, languages)
        release = WORK / "release"
        release.mkdir(exist_ok=True)
        assets = release / "assets"
        previous = WORK / "previous-release-assets"
        if previous.exists():
            raise FileExistsError(f"check interrupted build: {previous}")
        if assets.exists():
            move(assets, previous)
        try:
            move(out / "assets", assets)
            # Replace the verified ZIP last. A locked ZIP leaves the last build usable.
            (out / "resources.zip").replace(release / "resources.zip")
        except OSError:
            if assets.exists():
                move(assets, out / "assets")
            if previous.exists():
                move(previous, assets)
            raise
        if previous.exists():
            shutil.rmtree(previous)
    print("Built work/release/resources.zip", {k: len(v) for k, v in languages.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("analyze").add_argument("world", type=Path)
    sub.add_parser("apply")
    sub.add_parser("review")
    sub.add_parser("build").add_argument("--with-world", action="store_true")
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True)
    if args.action == "analyze":
        analyze(args.world)
    elif args.action == "apply":
        apply()
    elif args.action == "review":
        sources, languages, owners, _ = active()
        meta = read(ROOT / "analysis/source.json")
        cache = WORK / "cache" / f"{meta['world_sha256']}-{meta['scan']}.json"
        if not cache.exists():
            with TemporaryDirectory(dir=WORK) as tmp:
                _, _, result = extract(original_world(meta), Path(tmp))
        else:
            result = read(cache)
        reports(WORK / "review", result, sources[MAIN], languages[MAIN], owners, languages.get(EXTRA, {}))
        print("Updated work/review")
    else:
        build(args.with_world)


if __name__ == "__main__":
    main()
