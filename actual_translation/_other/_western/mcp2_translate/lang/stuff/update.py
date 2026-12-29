"""Update MCP2 translation tables after a manual datapack pull."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
SOURCE = HERE.parents[1] / 'Minecraft Party 2/language files/en_us.json'
sys.path.insert(0, str(ROOT / 'translation_tools/python'))
from purifyjson import remove_comments, remove_trailing_commas
from mergejson import encode_real_pua_in_json_text


def parse(text, duplicates=None):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if not isinstance(value, str):
                raise ValueError(f'Expected string for {key}')
            if key in result:
                if duplicates is None:
                    raise ValueError(f'Duplicate translation key: {key}')
                duplicates.append([key, result[key], value])
            result[key] = value
        return result
    data = json.loads(remove_trailing_commas(remove_comments(text)), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError('Expected language object')
    return data


def build(src, old, shared, single, special, overrides, baseline=None):
    # Never bind a translation to a different English sentence by key alone.
    previous = {k: single.get(k, shared.get(v, v)) for k, v in old.items()}
    stale = {}
    if baseline:
        original, korean = baseline
        for k, v in single.items():
            if k in original and k in old and korean.get(k) == v and original[k] != old[k]:
                if ' '.join(original[k].split()) != ' '.join(old[k].split()):
                    stale[k] = original[k]
    memory = defaultdict(set)
    for k, en in old.items():
        if k in special or k in stale:
            continue
        ko = previous[k]
        if ko != en:
            memory[en].add(ko)
    counts = Counter(src.values())
    group = {k:v for k,v in src.items() if counts[v] > 1}
    unique = {k:v for k,v in src.items() if counts[v] == 1}
    keys = {v:v for v in group.values()}
    conflicts = {}

    def lookup(en):
        if en in shared and shared[en] != en:
            return shared[en]
        choices = memory[en]
        if len(choices) == 1:
            return next(iter(choices))
        if len(choices) > 1:
            conflicts[en] = sorted(choices)
        return en

    ko_keys = {v:lookup(v) for v in keys}
    ko_oth = {}
    for k, v in unique.items():
        if k in single and old.get(k) == v and k not in stale:
            ko_oth[k] = single[k]
        else:
            ko_oth[k] = lookup(v)
    # Keep per-key translations when a unique string becomes shared.
    en_part, ko_part = {}, {}
    for k, v in src.items():
        if k in special:
            en_part[k] = v
            ko_part[k] = overrides[k] if old.get(k) == v else v
        elif k in group and k in single and old.get(k) == v and k not in stale:
            if single[k] not in (v, ko_keys[v]):
                en_part[k], ko_part[k] = v, single[k]
    data = dict(en_us_pr=src, en_us_g=group, en_us_key=keys, en_us_oth=unique,
                ko_kr_key=ko_keys, ko_kr_oth=ko_oth, en_us_2part=en_part, ko_kr_2part=ko_part)
    merged = {k:ko_part.get(k, ko_oth.get(k, ko_keys.get(v, v))) for k,v in src.items()}
    changed = {}
    for k,v in src.items():
        if k in old and (old[k] != v or k in stale):
            changed[k] = dict(before=stale.get(k, old[k]), after=v,
                              previous_ko=overrides.get(k, previous[k]), current=merged[k])
    pending = defaultdict(dict)
    existing_identical = []
    same = {}
    placeholders = {}
    for k, v in src.items():
        ko = merged[k]
        if ko == v:
            # Formatting, punctuation and names may intentionally stay unchanged.
            plain = re.sub(r'§.|%(?:\d+\$)?s|%%', '', v)
            if re.search('[a-zA-Z]', plain) and old.get(k) == v and k not in stale:
                if overrides.get(k, single.get(k, shared.get(v))) == v:
                    existing_identical.append(k)
            if not re.search('[a-zA-Z]', plain):
                same[k] = v
            elif k in ko_part:
                pending['ko_kr_2part'][k] = v
            elif k in unique:
                pending['ko_kr_oth'][k] = v
            else:
                pending['ko_kr_key'].setdefault(v, []).append(k)
        if sorted(re.findall(r'%(?:\d+\$)?s', v)) != sorted(re.findall(r'%(?:\d+\$)?s', ko)):
            placeholders[k] = [v, ko]
    removed = {k:[v, overrides.get(k, previous[k])] for k,v in old.items() if k not in src}
    report = dict(pending=pending, conflicts=conflicts, placeholders=placeholders,
                  added={k:v for k,v in src.items() if k not in old}, changed=changed,
                  removed=removed, unchanged_symbols=same, previously_identical=existing_identical)
    return data, report, merged


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--baseline', help='First migration only: compare unchanged Korean rows to a Git revision')
    args = parser.parse_args()
    duplicates = []
    src = parse(SOURCE.read_text(encoding='utf-8-sig'), duplicates)
    if not src:
        raise ValueError("Empty datapack language file")
    files = ['en_us_pr','ko_kr_key','ko_kr_oth','en_us_2part','ko_kr_2part']
    old, shared, single, special, overrides = [
        parse((HERE / (name+'.json')).read_text(encoding='utf-8-sig')) for name in files]
    if special.keys() != overrides.keys():
        raise ValueError('en_us_2part and ko_kr_2part have different keys')
    baseline = None
    if args.baseline:
        if (HERE / 'update_report.json').exists():
            raise ValueError('Use --baseline only for the first migration')
        baseline = [parse(subprocess.check_output(
            ['git','show', f'{args.baseline}:{HERE.relative_to(ROOT).as_posix()}/{name}.json'],
            cwd=ROOT).decode('utf-8-sig')) for name in ('en_us_pr','ko_kr_oth')]
    data, report, merged = build(src,old,shared,single,special,overrides,baseline)
    report['duplicate_source_keys'] = duplicates
    print('Tables:', {name:len(values) for name,values in data.items()})
    print('Report:', {name:len(values) for name,values in report.items()})
    print('Pending:', {name:len(values) for name,values in report['pending'].items()})
    print('Affected keys:', sum(len(v) if isinstance(v,list) else 1
                                for group in report['pending'].values() for v in group.values()))
    if not args.apply:
        print('Preview only. Use --apply to update and assemble.')
        return
    with TemporaryDirectory(dir=HERE) as temp:
        stage = Path(temp)
        for name, values in data.items():
            path = stage / (name+'.json')
            text = encode_real_pua_in_json_text(values)
            if name == 'en_us_pr':
                text = json.dumps(values, ensure_ascii=False, indent=2)
            path.write_text(text, encoding='utf-8')
            if json.loads(path.read_bytes()) != values:
                raise ValueError(name)
        changed = [p for p in stage.iterdir() if p.read_bytes() != (HERE/p.name).read_bytes()]
        summary = stage / 'update_report.json'
        summary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        if changed:
            folder = HERE / 'assembly' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            backup = folder / 'before'
            backup.mkdir(parents=True)
            for path in changed:
                shutil.copy2(HERE/path.name, backup/path.name)
            shutil.copy2(summary, folder/summary.name)
            for path in changed:
                path.replace(HERE/path.name)
            print('Backup:', backup)
        summary.replace(HERE/summary.name)
    # Use the existing assembly script and validate the actual output.
    proc = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(HERE/'combine.py')],
                          cwd=ROOT, capture_output=True, encoding='utf-8')
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    print(proc.stdout, end='')
    combine_output = ROOT / proc.stdout.split('[DONE] ')[-1].strip()
    if json.loads(combine_output.read_bytes()) != merged:
        raise ValueError('Assembly mismatch')


if __name__ == '__main__':
    main()

