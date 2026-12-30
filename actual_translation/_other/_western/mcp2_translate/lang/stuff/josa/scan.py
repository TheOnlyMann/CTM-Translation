"""Extract translate components from MCP2 commands and JSON resources."""
import gzip
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    try:
        Path(f.name).replace(path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()


TOKEN = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\s,"'{}\[\]:]+|[{}\[\]:,]''')
FIELD = re.compile(r'''(?<!\w)["']?translate["']?\s*:\s*("[^"]*"|'[^']*'|[\w.$()-]+)''')


def unquote(t):
    if t.startswith('"'):
        try:
            return json.loads(t)
        except ValueError:
            pass
    return t[1:-1] if t.startswith(("'", '"')) else t


def parse(tokens, i):
    t = tokens[i]
    if t not in ('{', '['):
        return unquote(t), i + 1
    obj = {} if t == '{' else []
    i += 1
    while tokens[i] not in ('}', ']'):
        if isinstance(obj, dict):
            key = unquote(tokens[i])
            if tokens[i+1] != ':':
                raise ValueError(key)
            obj[key], i = parse(tokens, i+2)
        else:
            item, i = parse(tokens, i)
            obj.append(item)
        if tokens[i] == ',':
            i += 1
    if tokens[i] != ('}' if t == '{' else ']'):
        raise ValueError(t)
    return obj, i + 1


def components(line):
    if r'\"translate\"' in line or r'translate:\"' in line:
        line = line.replace(r'\"', '"')
    tokens, stack, owners = [], [], {}
    for m in TOKEN.finditer(line):
        t = m[0]
        if t == '{':
            stack.append(len(tokens))
        elif t == '}' and stack:
            stack.pop()
        elif t in ('translate', '"translate"', "'translate'") and stack:
            owners[m.start()] = stack[-1]
        tokens.append(t)
    for m in FIELD.finditer(line):
        key = unquote(m[1])
        try:
            if m.start() in owners:
                obj, _ = parse(tokens, owners[m.start()])
            else:  # Command nested in a quoted click event.
                obj, _ = parse(TOKEN.findall(line[line.rindex('{', 0, m.start()):]), 0)
            args = obj.get('with', [])
            if obj['translate'] != key or not isinstance(args, list):
                raise ValueError(key)
        except (IndexError, ValueError, KeyError, TypeError, AttributeError):
            args = None
        yield key, args, m.start()


def commands(path, text):
    if path.suffix != '.mcfunction':
        yield 1, text
        return
    buf = ''
    for n, line in enumerate(text.splitlines(), 1):
        if not buf:
            first = n
        buf += line.strip()
        if buf.endswith('\\'):
            buf = buf[:-1]
        else:
            if not buf.startswith('#'):
                yield first, buf
            buf = ''
    if buf:
        yield first, buf


def index(folder, cache):
    files = sorted(p for p in (folder / 'data').rglob('*')
                   if p.suffix in ('.mcfunction', '.json'))
    if not any(p.suffix == '.mcfunction' for p in files):
        raise ValueError(f'No datapack functions found in {folder / "data"}')
    h = hashlib.sha256(Path(__file__).read_bytes())
    data = {}
    for path in files:
        raw = path.read_bytes()
        h.update(encode(path.relative_to(folder).as_posix()))
        h.update(hashlib.sha256(raw).digest())
        if b'translate' in raw:
            data[path] = raw.decode('utf-8-sig')
    digest = h.hexdigest()
    if cache.exists():
        try:
            saved = json.loads(gzip.decompress(cache.read_bytes()))
            if saved['digest'] == digest:
                return saved['calls'], digest, 'cached'
        except (ValueError, KeyError, OSError, EOFError):
            pass
    calls = defaultdict(list)
    for path, text in data.items():
        for n, line in commands(path, text):
            if 'translate' not in line:
                continue
            for key, args, pos in components(line):
                number = n if path.suffix == '.mcfunction' else n + line.count('\n', 0, pos)
                where = f'{path.relative_to(folder).as_posix()}:{number}'
                calls[key].append([where, args])
    atomic(cache, gzip.compress(encode(dict(digest=digest, calls=calls)), compresslevel=3))
    return dict(calls), digest, 'rebuilt'

