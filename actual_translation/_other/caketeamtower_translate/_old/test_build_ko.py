"""Run python test_build_ko.py beside the original Cake Team Towers assets."""
from pathlib import Path
from tempfile import TemporaryDirectory

from build_ko import (
    LANG, MOD, REVIEWED, ROOT, check_players, check_text, load, merge, output_dir, parse, save, split,
)


def rejects(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("invalid input was accepted")


def test_round_trip():
    rejects(lambda: output_dir(ROOT))
    rejects(lambda: output_dir(ROOT.parent))
    rejects(lambda: output_dir(LANG / "work"))
    rejects(lambda: parse('{"k": "one", "k": "two"}'))
    rejects(lambda: check_players("npc", "Talk to Lily", "릴리와 대화"))
    rejects(lambda: check_players("npc", "Nikko and Nikko", "Nikko"))
    rejects(lambda: check_players("npc", "Traz's Scythe", "traz의 낫"))
    rejects(lambda: check_players("npc", "U", "UUID"))
    rejects(lambda: check_players("npc", "Lily", "LilyPad"))
    rejects(lambda: check_text("line", "One\nTwo", "하나\\n둘"))
    check_players("npc", "I'm U, hello", "나는 U야, 안녕")
    check_players("item", "Frost Lily", "서리 백합")
    check_players("item", "Lily Pad", "수련잎")
    check_players("dialogue", "...U good?", "...괜찮아?")
    source = load(LANG / "en_us.json")
    with TemporaryDirectory(dir=ROOT) as folder:
        out = Path(folder)
        split(out, source, load(LANG / "ko_kr.json"))
        ko = merge(out, source)
        committed = load(LANG / "ko_kr.json")
        assert list(committed) == list(ko) == list(source)
        assert ko == committed
        assert [ko[k] for k in ("Quartz", "Swan", "Lazy")] == ["쿼츠", "스완", "레이지"]
        assert ko["shop12_petal_park_6"].startswith("] ")
        assert "레이지" in ko["Items_RandomMisc_140_7"]
        assert ko["Heart of Otherside"] == ko["Advancements_Main_Storyline_Chapter_3_5"]
        world = load(ROOT / "assets/worldtranslation/lang/ko_kr.json")
        assert world["ctt456.book.3.5"] == ko["Items_RandomDSword_1_1"] == "스완의 분노"
        for group in REVIEWED:
            assert load(MOD / group / "ko_kr.json").items() <= ko.items()
        assert ko["Lobby_Cake_Team_Tower_Function_Lobby_Lobby_Spawn_6"] == ko["ctt_Lobby_Sign_86"]
        assert "25" in ko["Items_RandomMisc_76_26"]
        assert ko["Items_Consumable76_Herring_2"] == ko["Items_RandomConsumable_76_7"] == "+5 얼음 방어력"
        assert [ko[f"Items_RandomMisc_103_{i}"] for i in (15, 16, 17)] == ["보관", "주기", "받기"]
        assert ko["Floors_Shop08_Casino_9"] == "코인입니다."
        assert ko["Crafting_Swans_Wrath_1"] == "\n" + ko["Items_RandomDSword_1_1"]
        assert ko["henley_1"] != ko["Henry"]
        assert ko["Floors_Boss08_The_Summoner_297"] == "비전 ("
        assert ko["Floors_Scenes_Heart_Of_Otherside_Act_2_Overgrown_178"] == "로즈"
        assert ko["thew_1"] == load(MOD / "characters/tr_key.json")["Thew"]
        for group, key, replacement in (("dialog", "dialog_1", "메뉴\n"),
                                        ("sign", "ctt_Lobby_Sign_21", "ResourcePackTypo"),
                                        ("song", "Misc_Song_1", "changed")):
            path = out / "modules" / group / "ko_kr.json"
            original = load(path)
            save(path, {**original, key: replacement})
            rejects(lambda: merge(out, source))
            save(path, original)


if __name__ == "__main__":
    test_round_trip()
    print("OK")
