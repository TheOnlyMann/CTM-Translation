
import os
import json
import datetime
import importlib.util
from pathlib import Path
from collections import OrderedDict


# ============================================================
# 1. 경로 설정
# ============================================================

snippet_dir = [
    "actual_translation/_other/caketeamtower_translate/assets/ctt_lang/lang/ko_kr.json",
    "actual_translation/_other/caketeamtower_translate/assets/ctt_lang/lang/modular/song/ko_kr.json",
    "actual_translation/_other/caketeamtower_translate/assets/ctt_lang/lang/modular/trigger/ko_kr.json",
    "actual_translation/_other/caketeamtower_translate/assets/ctt_lang/lang/modular/deaths/ko_kr.json",
]

mergejson_dir = "translation_tools/python/mergejson.py"
managemultivalue_dir = "translation_tools/python/managemultivalue.py"

base_dir = (
    "actual_translation/_other/caketeamtower_translate/"
    "assets/ctt_lang/lang/en_us.json"
)

save_dir_base = (
    "actual_translation/_other/caketeamtower_translate/"
    "assets/ctt_lang/lang/modular/assembly/"
)

# value -> value 형태의 번역 매핑 파일
# 여러 개 지정할 수 있으며 위에서 아래 순서로 적용
multivalue_dir = [
    "actual_translation/_other/caketeamtower_translate/assets/ctt_lang/lang/modular/characters/tr_key.json",
]

MULTIVALUE_AFTER_MERGE = True

# True: 원본 JSON의 value를 기준으로 비교
# False: 현재 병합된 JSON의 value를 기준으로 비교
MULTIVALUE_USE_ORIGINAL = True

WARN_UNUSED_VALUES = True


# ============================================================
# 2. 외부 Python 모듈 불러오기
# ============================================================

def load_module(name, path):
    module_path = os.path.abspath(path)

    if not os.path.isfile(module_path):
        raise FileNotFoundError(module_path)

    spec = importlib.util.spec_from_file_location(
        name, module_path
    )

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


mergejson = load_module(
    "mergejson",
    mergejson_dir
)

managemultivalue = load_module(
    "managemultivalue",
    managemultivalue_dir
)


# ============================================================
# 3. JSON 불러오기
# ============================================================

def load_json(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(
            f,
            object_pairs_hook=OrderedDict
        )


# ============================================================
# 4. 중복 value 번역 적용
# ============================================================

def apply_multivalue(
    data,
    translation_files,
    reference=None
):
    result = OrderedDict(data)

    for path in translation_files:

        pairs = managemultivalue.load_pairs(
            Path(path)
        )

        translations = managemultivalue.as_unique_map(
            pairs,
            path
        )

        # 원본 또는 현재 JSON을 비교 기준으로 선택
        if reference is not None:
            lookup_data = reference
        else:
            lookup_data = result.copy()

        matched_values = set()
        matched = 0
        changed = 0

        for key, original_value in lookup_data.items():

            # 실제 수정 대상에 존재하는 key만 처리
            if key not in result:
                continue

            # 비교 기준의 value로 번역 검색
            if original_value not in translations:
                continue

            new_value = translations[original_value]

            matched_values.add(original_value)
            matched += 1

            # 실제 병합된 JSON의 value 수정
            if result[key] != new_value:
                result[key] = new_value
                changed += 1

        if WARN_UNUSED_VALUES:
            unused = set(translations) - matched_values

            if unused:
                print(
                    f"[WARNING] {path}: "
                    f"{len(unused)}개 원본 value를 찾지 못함"
                )

        print(
            f"[MULTIVALUE] {path}: "
            f"{matched}개 일치, "
            f"{changed}개 변경"
        )

    return result


# ============================================================
# 5. 메인 처리
# ============================================================

def main():

    # 원본 JSON 보존
    original = load_json(base_dir)

    # 실제 병합 대상은 별도로 복사
    merged = original.copy()

    # 비교 기준 설정
    reference = (
        original
        if MULTIVALUE_USE_ORIGINAL
        else None
    )

    # 모듈 병합 전 중복 value 번역
    if not MULTIVALUE_AFTER_MERGE:
        merged = apply_multivalue(
            merged,
            multivalue_dir,
            reference=reference
        )

    # 모듈 병합
    for snippet in snippet_dir:

        snippet_data = load_json(snippet)

        merged = mergejson.merge_json(
            merged,
            snippet_data,
            override=True,
            discard_b_keys=False
        )

        print(f"[MERGE] {snippet}")

    # 모듈 병합 후 중복 value 번역
    if MULTIVALUE_AFTER_MERGE:
        merged = apply_multivalue(
            merged,
            multivalue_dir,
            reference=reference
        )

    # 타임스탬프 출력 디렉터리
    ts = datetime.datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    out_dir = os.path.join(
        save_dir_base,
        ts
    )

    os.makedirs(out_dir, exist_ok=True)

    out_file = os.path.join(
        out_dir,
        "ko_kr.json"
    )

    # PUA 처리 및 저장
    json_text = mergejson.encode_real_pua_in_json_text(
        merged
    )

    mergejson.save_json(
        json_text,
        out_file
    )

    print(f"[DONE] {out_file}")


if __name__ == "__main__":
    main()
