"""Verify assembly isolation and cache invalidation without touching the real pack."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from josa import finalize
from josa.engine import ending


def test():
    assert ending('길', '(으)로') == '로'
    assert ending('코인', '(으)로') == '으로'
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        pack = root / 'Minecraft Party 2'
        command = pack / 'data/mcp/function/demo.mcfunction'
        command.parent.mkdir(parents=True)
        line = 'tellraw @a {translate:k,with:[{translate:item}]}'
        command.write_text(line, encoding='utf-8')
        cache = root / 'calls.json.gz'
        source = root / 'assembly/20260101_000000/ko_kr.json'
        source.parent.mkdir(parents=True)
        raw = b'\xef\xbb\xbf' + (
            '{\r\n "k":"\\uE000 %1$s을(를) %%", "item":"§e스타§r", "manual":"%1$s이"\r\n}'
        ).encode()
        source.write_bytes(raw)

        def check(before, particle, mode):
            path = finalize(source, pack, cache)
            assert path == source.parent / 'final/ko_kr.json'
            assert source.read_bytes() == before
            assert path.read_bytes() == before.replace('을(를)'.encode(), particle.encode())
            report = json.loads((source.parent / 'josa_report.json').read_bytes())
            assert report['summary']['index'] == mode

        check(raw, '를', 'rebuilt')
        raw = raw.replace('스타'.encode(), '코인'.encode())
        source.write_bytes(raw)
        check(raw, '을', 'cached')
        for arg in ['selector:"@s"', 'text:"스타"', 'keybind:"key.jump"',
                    'score:{name:"x",objective:"y"}']:
            command.write_text(line + '\n' + line.replace('translate:item', arg), encoding='utf-8')
            check(raw, '을(를)', 'rebuilt')
        command.write_text('# unused', encoding='utf-8')
        check(raw, '을(를)', 'rebuilt')


if __name__ == '__main__':
    test()
    print('OK')
