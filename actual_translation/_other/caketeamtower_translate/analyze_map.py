"""Read Cake Team Towers functions and world components without extracting the save."""
import gzip
import hashlib
import json
import re
import struct
import zlib
from collections import Counter, defaultdict
from pathlib import PurePosixPath

REF = re.compile(r"""["']?\btranslate["']?\s*:\s*\\*["']([^"\n]+?)\\*["']\s*(?=[,}])""")
NBT_REF = re.compile(b"\x08\x00\x09translate(..)", re.S)
COMMAND = re.compile(r"/trigger[ \t]+[A-Za-z0-9_]+(?:[ \t]+(?:set|add)[ \t]+-?\d+)?", re.I)
SIGN = re.compile(r"ctt_.*_Sign_\d+$", re.I)
BOOK = re.compile(r"ctt_.*_Book_\d+$", re.I)


def keys(text):
    return [re.sub(r'\\+n', '\n', k).replace("\\'", "'") for k in REF.findall(text)]


def chunks(data, path, warnings):
    for i in range(0, 4096, 4):
        offset = int.from_bytes(data[i:i + 3], "big") * 4096
        if not offset:
            continue
        try:
            size, kind = struct.unpack_from(">IB", data, offset)
            payload = data[offset + 5:offset + 4 + size]
            if len(payload) != size - 1 or kind not in (1, 2, 3):
                raise ValueError(f"length or compression {kind}")
            yield (gzip.decompress, zlib.decompress, bytes)[kind - 1](payload)
        except (ValueError, struct.error, zlib.error, OSError, EOFError) as exc:
            warnings.append(f"{path} chunk {i // 4}: {exc}")


def nbt_keys(data):
    # Java's modified UTF-8 stores supplementary code points as surrogate pairs.
    for match in NBT_REF.finditer(data):
        start = match.end()
        raw = data[start:start + int.from_bytes(match[1], "big")]
        yield raw.decode("utf8", "surrogatepass").encode("utf-16", "surrogatepass").decode("utf-16")


def component(node):
    if hasattr(node, "get"):
        if "translate" in node:
            return ["@" + str(node["translate"])]
        return [str(node.get("text", node.get("", "")))] + component(node.get("extra", []))
    if isinstance(node, (list, tuple)) or type(node).__name__ == "ListTag":
        return [item for child in node for item in component(child)]
    text = str(node)
    if text.startswith(("{", "[", '"')):
        try:
            return component(json.loads(text))
        except ValueError:
            pass
    return [text]


def world_pages(chunk, dimension):
    def books(node, path):
        if hasattr(node, "items"):
            if "pages" in node:
                for i, page in enumerate(node["pages"], 1):
                    value = page.get("raw", page) if hasattr(page, "get") else page
                    yield ["book", f"{path} p{i}", [component(value)]]
            for key, value in node.items():
                if key != "pages":
                    yield from books(value, path + "/" + key)
        elif type(node).__name__ == "ListTag":
            for idx, item in enumerate(node):
                yield from books(item, f"{path}/{idx}")

    for entity in (*chunk.get("block_entities", []), *chunk.get("Entities", [])):
        coords = entity.get("Pos", [entity.get(c, 0) for c in "xyz"])
        loc = dimension + " " + " ".join(str(int(float(v))) for v in coords)
        for face in ("front_text", "back_text"):
            if face in entity:
                lines = [component(v) or [""] for v in entity[face].get("messages", [])]
                if any(any(row) for row in lines):
                    yield ["sign", loc + " " + face, lines]
        yield from books(entity, loc)


def scan(archive, prefix, en):
    import amulet_nbt as nbt

    refs, uses = defaultdict(set), defaultdict(set)
    objectives, groups = set(), defaultdict(set)
    pages, events, warnings, help_rows, speakers = [], [], [], [], defaultdict(set)
    stats = Counter()
    deaths = []
    for name in sorted(archive.namelist()):
        if not name.startswith(prefix):
            continue
        path = name[len(prefix):]
        if path.endswith("scoreboard.dat") and path.startswith("data/"):
            data = nbt.load(archive.read(name)).compound["data"]
            objectives.update(str(o["Name"]) for o in data["Objectives"] if str(o.get("CriteriaName")) == "trigger")
        elif path.startswith("datapacks/") and path.endswith((".mcfunction", ".json")) and "/lang/" not in path:
            stats["functions" if path.endswith(".mcfunction") else "json"] += 1
            text = archive.read(name).decode("utf-8-sig", "replace")
            if "translate" not in text and " trigger" not in text:
                continue
            titles = {}
            for line_no, line in enumerate(text.splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                objectives.update(re.findall(r"\bscoreboard objectives add (\S+) trigger\b", line))
                row = keys(line)
                if not row:
                    continue
                loc = f"{path}:{line_no}"
                for key in row:
                    refs[key].add(path)
                role = ""
                if "tellraw" in line and re.search(r"\bHelp\s*=\s*1\.\.", line):
                    role = "trigger"
                    if len(row) > 1:
                        help_rows.append(row)
                elif "DeathMSGRNG" in line and "tellraw" in line:
                    role = "deaths"
                    parts = []
                    for m in re.finditer(r'"(selector|translate|text)"\s*:\s*"([^"]*)"', line):
                        field, text = m.groups()
                        if field == "selector":
                            text = "‹" + text + "›"
                        elif field == "translate":
                            text = "@" + text
                        parts.append(text)
                    if any(part.startswith("@") for part in parts):
                        deaths.append([loc, parts])
                elif path.endswith("/song.mcfunction") and any(k.startswith("Misc_Song_") for k in row):
                    role = "song"
                elif "written_book_content" in line or "written_book" in line and "pages" in line:
                    role = "book"
                elif "front_text" in line or "back_text" in line:
                    role = "sign"
                if role:
                    events.append([role, loc, row])
                    groups[role].update(row)
                # Ignore line number drift. Detect changed component order, actor or function.
                signature = [path, row, re.findall(r'(?:tag=|selector":")([a-zA-Z_0-9@!]+)', line)]
                sig = hashlib.sha256(json.dumps(signature).encode()).hexdigest()[:16]
                for key in row:
                    if key in en:
                        uses[key].add(sig)
                if "tellraw" in line and len(row) > 1 and '"["' in line:
                    for key in row[1:]:
                        speakers[key].add(row[0])
                if " title " in line:
                    subtitle = re.search(r"\btitle (\S+) (title|subtitle) ", line)
                    if subtitle:
                        group = (line[:subtitle.start()], subtitle[1])
                        if subtitle[2] == "title":
                            titles[group] = row[0] if '"["' in line else None
                        elif titles.get(group):
                            for key in row:
                                speakers[key].add(titles[group])
                                if key in en:
                                    uses[key].add("speaker:" + titles[group])
        elif path.endswith(".mca") and PurePosixPath(path).parent.name in ("region", "entities"):
            stats["regions"] += 1
            for data in chunks(archive.read(name), path, warnings):
                stats["chunks"] += 1
                if b"translate" not in data and b"front_text" not in data and b"written_book" not in data:
                    continue
                try:
                    for key in set(nbt_keys(data)):
                        refs[key].add(path)
                    if b'"translate"' in data or b"translate:" in data:
                        for key in set(keys(data.decode("utf-8", "ignore"))):
                            refs[key].add(path)
                    if b"front_text" not in data and b"written_book" not in data:
                        continue
                    root = nbt.load(data, compressed=False).compound
                    for kind, loc, lines in world_pages(root, str(PurePosixPath(path).parent.parent)):
                        pages.append([kind, loc, lines])
                        for idx, line in enumerate(lines, 1):
                            for part in line:
                                if part.startswith("@") and part[1:] in refs:
                                    key = part[1:]
                                    groups[kind].add(key)
                                    uses[key].add(f"{loc} #{idx}")
                except (ValueError, KeyError, UnicodeError, TypeError, RuntimeError, IndexError) as exc:
                    warnings.append(f"{path}: {exc}")
    contexts = {k: hashlib.sha256("\n".join(sorted(v)).encode()).hexdigest()[:20] for k, v in uses.items()}
    return dict(stats=dict(stats), warnings=warnings, pages=pages, events=events, help=help_rows, deaths=deaths,
                objectives=sorted(objectives), groups={k: sorted(v) for k, v in groups.items()},
                contexts=contexts, speakers={k: sorted(v) for k, v in speakers.items()},
                extra={k: sorted(v) for k, v in refs.items() if k not in en})
