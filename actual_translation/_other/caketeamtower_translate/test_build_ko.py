"""Run with python -B test_build_ko.py from this project. No changes to active assets."""
import csv
import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import build_ko as b


def rejects(action, text):
    try:
        action()
    except (ValueError, FileExistsError) as exc:
        assert text in str(exc), exc
    else:
        raise AssertionError(f"expected failure containing {text}")


def fixture(root, new=False):
    name = root / ("updated.zip" if new else "original.zip")
    source = {"help": "Help ", "desc": "Use /trigger Spray set 2", "title": "Available",
              "ctt_Test_Sign_1": "/trigger", "ctt_Test_Sign_2": "Bank", "bank": "Bank",
              "story": "Cost 25" if new else "Cost 50"}
    if new:
        source["added"] = "New sentence"
    else:
        source["removed"] = "Previous sentence"
    with ZipFile(root / "pack.zip", "w") as pack:
        pack.writestr("pack.mcmeta", "{}")
        pack.writestr("assets/ctt_lang/lang/en_us.json", json.dumps(source))
        pack.writestr("assets/new_menu/lang/en_us.json", '{"menu":"Menu"}')
    with ZipFile(name, "w") as world:
        world.writestr("world/level.dat", "")
        world.write(root / "pack.zip", "world/" + ("resourcepacks/" if new else "") + "resources.zip")
        world.writestr("world/datapacks/Test/data/test/function/show.mcfunction",
                       'scoreboard objectives add Help trigger\n'
                       'tellraw @a[scores={Help=1..}] {"translate":"title"}\n'
                       'tellraw @a[scores={Help=1..}] [{"translate":"help"},{"translate":"desc"}]\n')
    return name


def test_update():
    b.WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=b.WORK) as folder, redirect_stdout(StringIO()):
        root = Path(folder)
        work = root / "work"
        work.mkdir()
        with patch.multiple(b, ROOT=root, WORK=work, NEXT=work / "next"):
            one, two = fixture(root), fixture(root, new=True)
            b.analyze(one)
            assert not (root / "assets").exists()
            rejects(lambda: b.analyze(one), "already exists")
            b.apply()
            rejects(b.build, "empty translation")
            md = b.modules(root)
            assert "help" not in b.load(md / "trigger/ko_kr.json")
            for f in (root / "assets").rglob("ko_kr.json"):
                data = b.load(f)
                if not data:
                    continue
                original = b.load(f.with_name("en_us.json"))
                b.write(f, {k: ("은행" if k == "bank" else original[k]) for k in data})
            b.build()
            release = work / "release/resources.zip"
            with ZipFile(release) as pack:
                assert pack.read("pack.mcmeta") == b"{}"
                assert "assets/new_menu/lang/ko_kr.json" in pack.namelist()
                result = json.loads(pack.read("assets/ctt_lang/lang/ko_kr.json"))
                assert result["help"] == "Help " and result["bank"] == "은행"
            before = b.digest(release)
            b.analyze(two)
            edited = md / "trigger/ko_kr.json"
            backup = edited.read_bytes()
            b.write(edited, {**b.load(edited), "desc": "/trigger Spray set 3"})
            rejects(b.apply, "changed after analysis")
            rejects(b.build, "command changed")
            assert b.digest(release) == before
            edited.write_bytes(backup)
            b.apply()
            with (work / "review/changes.csv").open(encoding="utf-8-sig", newline="") as f:
                diff = {r["key"]: r["status"] for r in csv.DictReader(f)}
            assert diff == {"story": "text changed", "added": "added", "removed": "removed"}
            data = b.active()[1][b.MAIN]
            assert data["bank"] == "은행" and data["story"] == data["added"] == ""
            assert "removed" not in data
            rejects(b.build, "empty translation")
            b.analyze(two)
            assert b.state(b.NEXT) == b.state(root)


def test_current():
    sources, languages, owners, mapping = b.active()
    b.validate(sources, languages, mapping)
    en, ko = sources[b.MAIN], languages[b.MAIN]
    assert list(en) == list(ko)
    assert all(ko[k] == en[k] for k in mapping["locked"])
    if b.read(b.ROOT / "analysis/source.json")["pack_sha256"] != (
            "137a5a1d11eb36ec78c5aff0d1478663e1fc9226fd128b1759aad17bf3a1d937"):
        return
    assert len(en) == 54686
    assert all(owners[f"ctt_Lobby_Sign_{n}"] == "sign" for n in range(169, 182))
    assert owners["ctt_Lobby_Book_41"] == "book"
    assert owners["Other_Misc_Function_Server_Main_7"] == "trigger"
    assert owners["Misc_Namespace_Server_Main_22"] == "locked"
    assert ko["Misc_Namespace_Server_Main_22"] == "CraftingGuide "
    assert [ko["ctt_Break_Room_Sign_" + str(n)] for n in (3, 6, 9, 12)] == [
        "SaveAndQuit", "Help", "WarpLobby", "CraftingGuide"]
    assert ko["shop01_main_shop_7"] == "은행"
    assert all(owners[k] == "characters/tr_key" for k in ("Swan", "Lazy", "Quartz"))
    assert ko["Misc_Song_203"] == " - 칸노 유고" and ko["Misc_Song_16"] == " - Toby Fox"
    assert "Grant Kirkhope" in ko["Misc_Song_149"] and "나루케 미치코" in ko["Misc_Song_149"]
    assert ko["Lobby_Cake_Team_Tower_Function_Lobby_Lobby_Spawn_2"] == ko["ctt_Lobby_Book_34"]
    assert ko["Crafting_Swans_Wrath_1"] == "\n" + ko["Items_RandomDSword_1_1"]
    assert "25" in ko["Items_RandomMisc_76_26"]


if __name__ == "__main__":
    rejects(lambda: b.parse('{"a":"x","a":"y"}'), "duplicate")
    rejects(lambda: b.check_players("npc", "U", "UUID"), "player name")
    rejects(lambda: b.check_players("npc", "Nikko and Nikko", "Nikko"), "player name")
    rejects(lambda: b.check_text("line", "One\nTwo", "하나\\n둘"), "format changed")
    b.check_players("item", "Frost Lily", "서리 백합")
    assert b.commands("/trigger\u00a0Help") == ["/trigger Help"]
    test_update()
    test_current()
    print("OK")
