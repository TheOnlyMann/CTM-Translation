"""Resolve Korean particles from the current translation and all pack calls."""
import re
from collections import Counter, defaultdict

FORMS = {'이(가)': ('가','이'), '을(를)': ('를','을'), '은(는)': ('는','은'),
         '과(와)': ('와','과'), '(으)로': ('로','으로')}
ALIASES = {'가(이)':'이(가)', '를(을)':'을(를)', '는(은)':'은(는)',
           '와(과)':'과(와)', '로(으로)':'(으)로', '으로(로)':'(으)로'}
PAIR = {**{k:k for k in FORMS}, **ALIASES}
PART = re.compile('|'.join(map(re.escape, PAIR)))
PH = re.compile(r'%%|%(?:(\d+)\$)?s')
GAP = re.compile(r'(?:§.)*(?:\(밤\)|\(밤 단계에서는 2개\))?')
LEAD = re.compile(r'^\s*(?:§.)*')
READINGS = {'Star':'스타', 'Fira Trap':'트랩', 'Spherica Ice Cream Melt':'멜트',
            '매직 8':'팔', '"/trigger BoardDescription"':'디스크립션'}


def slots(text):
    implicit = 0
    for m in PH.finditer(text):
        if m[0] == '%%':
            continue
        if not m[1]:
            implicit += 1
        yield m, int(m[1] or implicit)


def clean(text):
    return re.sub('§.', '', text.replace('§f§k§lM', '')).strip()


def render(a, lang):
    if isinstance(a, str):
        if '$(' in a:
            raise ValueError('macro')
        return a
    if isinstance(a, list):
        return ''.join(render(x, lang) for x in a)
    if not isinstance(a, dict):
        raise ValueError('unknown')
    for field in ('selector','score','keybind','nbt','sprite'):
        if field in a:
            raise ValueError(field)
    if 'translate' in a:
        key = a['translate']
        text = lang.get(key)
        if text is None:
            if a.get('fallback') in ('!', '.', '?'):
                return a['fallback'] + render(a.get('extra', []), lang)
            raise ValueError('unknown translation')
        args = a.get('with', [])
        for m, i in reversed(list(slots(text))):
            if not i:
                raise ValueError('invalid placeholder')
            text = text[:m.start()] + render(args[i-1], lang) + text[m.end():]
    elif 'text' in a:
        text = a['text']
    else:
        raise ValueError('unknown')
    return text + render(a.get('extra', []), lang)


def ending(text, form):
    word = text.rstrip('!.?] ')
    word = READINGS.get(word, word)
    if word.endswith('2.0'):
        word = '영'
    if not re.search('[가-힣]$', word):
        return None
    jong = (ord(word[-1]) - 0xAC00) % 28
    return FORMS[form][bool(jong and not (jong == 8 and form == '(으)로'))]


def preceding(prefix, args, lang):
    # A separate component can contain only punctuation or an icon.
    prefix = clean(prefix)
    m = re.search(r'%(\d+)\$s$', prefix)
    if not m:
        return prefix
    return argument(args, int(m[1]), prefix[:m.start()], lang)


def argument(args, number, prefix, lang):
    if args is None:
        raise ValueError('unparsed')
    if number < 1 or number > len(args):
        raise ValueError('missing')
    a = args[number-1]
    if isinstance(a, dict) and 'sprite' in a:
        text = ''
    else:
        text = clean(render(a, lang))
    if text in ('', '!', '.', ']', '?', '\ue005') and re.search(r'%\d+\$s$', clean(prefix)):
        return preceding(prefix, args, lang)
    return text


def contexts(calls):
    # Index uses of a translated fragment as an argument to another key.
    parents = defaultdict(list)
    for parent, sites in calls.items():
        for loc, args in sites:
            for i, a in enumerate(args or [], 1):
                if isinstance(a, dict) and isinstance(a.get('translate'), str):
                    parents[a['translate']].append((loc, parent, i, args))
    return parents


def fragment(key, sites, parents, lang):
    refs = parents.get(key, [])
    if not refs or Counter(t[0] for t in refs) != Counter(t[0] for t in sites):
        raise ValueError('no fixed prefix')
    for _, parent, i, args in refs:
        text = lang.get(parent, '')
        prefixes = [text[:m.start()] for m, n in slots(text) if n == i]
        if not prefixes:
            raise ValueError('missing prefix')
        for prefix in prefixes:
            yield preceding(prefix, args, lang)


def decide(key, n, prefix, form, calls, parents, lang):
    sites = calls.get(key, [])
    if not sites:
        return form, 'unused', []
    try:
        values = (fragment(key, sites, parents, lang) if n == 0 else
                  (argument(args, n, prefix, lang) for _, args in sites))
        words = sorted(set(values))
    except (IndexError, KeyError, TypeError, RecursionError):
        return form, 'unresolved', []
    except ValueError as e:
        return form, str(e), []
    choices = {ending(w, form) for w in words}
    if None in choices:
        return form, 'uncertain', words
    if len(choices) != 1:
        return form, 'mixed', words
    return choices.pop(), 'fixed', words


def analyze(lang, calls):
    parents = contexts(calls)
    edits, report = {}, {}
    for key, text in lang.items():
        seen, rows, changes = Counter(), [], []
        points = [(0, 0, LEAD.match(text).end())]
        for m, n in slots(text):
            if n:
                points.append((n, m.start(), GAP.match(text, m.end()).end()))
        for n, start, pos in points:
            seen[n] += 1
            slot = f'{n}.{seen[n]}'
            match = PART.match(text, pos)
            if not match:
                continue
            before = match[0]
            form = PAIR[before]
            after, reason, words = decide(key, n, text[:start], form, calls, parents, lang)
            if after != before:
                changes.append((pos, before, after))
            rows.append(dict(slot=slot, offset=pos, form=form, before=before,
                             after=after, reason=reason, values=words))
        if changes:
            edits[key] = changes
        if rows:
            report[key] = dict(particles=rows, calls=[loc for loc, _ in calls.get(key, [])])
    return edits, report

