"""Generate a deployment copy without modifying the assembled translation."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from .engine import analyze, slots
from .scan import atomic, index

PACK = Path(__file__).resolve().parents[3] / 'Minecraft Party 2'
CACHE = Path(__file__).with_name('calls.json.gz')

STRING = re.compile(r'"(?:\\.|[^"\\])*"')
ESCAPE = re.compile(r'\\u[dD][89aAbB][0-9a-fA-F]{2}\\u[dD][c-fC-F][0-9a-fA-F]{2}|\\u[0-9a-fA-F]{4}|\\.|.', re.S)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def language(raw):
    obj = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(obj, dict) or not obj or not all(isinstance(v, str) for v in obj.values()):
        raise ValueError('Expected a nonempty JSON object of strings')
    if len(STRING.findall(raw.decode())) != 2 * len(obj):
        raise ValueError('Duplicate language key')
    return obj


def patch(raw, lang, edits):
    # Work on source spans, retaining BOM, escapes, CRLF and indentation.
    src = raw.decode()
    strings = iter(STRING.finditer(src))
    expected = lang.copy()
    pieces = []
    last = 0
    for key, value in lang.items():
        name, token = next(strings), next(strings)
        if json.loads(name[0]) != key or json.loads(token[0]) != value:
            raise ValueError('Unexpected JSON layout')
        if key not in edits:
            continue
        body = token[0][1:-1]
        offsets = [m.start() for m in ESCAPE.finditer(body)] + [len(body)]
        for pos, old, new in reversed(edits[key]):
            if not value.startswith(old, pos):
                raise ValueError(key)
            body = body[:offsets[pos]] + new + body[offsets[pos+len(old)]:]
            value = value[:pos] + new + value[pos+len(old):]
        expected[key] = value
        pieces.extend((src[last:token.start()+1], body))
        last = token.end()-1
    result = (''.join(pieces) + src[last:]).encode()
    check = language(result)
    if list(check.items()) != list(expected.items()):
        raise ValueError('Output validation failed')
    for key in edits:
        pattern = r'%(?:\d+\$)?[a-zA-Z%]|§.|\s|[\ue000-\uf8ff]'
        if re.findall(pattern, lang[key]) != re.findall(pattern, check[key]):
            raise ValueError(f'Formatting changed in {key}')
    return result


def finalize(source, pack=PACK, cache=CACHE):
    raw = source.read_bytes()
    lang = language(raw)
    calls, digest, mode = index(pack, cache)
    edits, rows = analyze(lang, calls)
    result = patch(raw, lang, edits)
    missing = {}
    for key, text in lang.items():
        required = max((i for _, i in slots(text)), default=0)
        for loc, args in calls.get(key, []):
            if args is None or len(args) < required:
                missing.setdefault(key, []).append([loc, required, None if args is None else len(args)])
    counts = Counter(p['reason'] for entry in rows.values() for p in entry['particles'])
    changes = sum(map(len, edits.values()))
    info = dict(pack=pack.name, index=mode, fingerprint=digest,
                source=sha(raw), output=sha(result), keys=len(lang),
                changed_keys=len(edits), changes=changes, reasons=counts)
    report = dict(summary=info, missing_arguments=missing, keys=rows)
    if source.read_bytes() != raw:
        raise ValueError('Assembly changed during particle analysis')
    final = source.parent / 'final' / source.name
    atomic(source.parent / 'josa_report.json', json.dumps(report, ensure_ascii=False, indent=2).encode())
    atomic(final, result)
    print(f'[JOSA] {mode}, {changes} changes in {len(edits)} keys, {len(missing)} argument warnings')
    return final
