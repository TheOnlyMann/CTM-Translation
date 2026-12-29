# Cake Team Towers 4.5.6 한국어 번역

이 번역은 맵 제작자와 공식적으로 관련이 없으며, 오직 개인적인 사용을 목적으로 제작되었습니다.
[원본 맵](https://www.patreon.com/c/CakeTeamTowers/home) · [영문 검수 보고서](reports/Dialogue-Report.md)

- 자동번역기 개발은 kunho-park가 맡았습니다.
- 수동 번역은 TheOnlyMann이 맡았습니다.

## 한국어 팩 만들기

Python 3.11 표준 라이브러리로 실행합니다. 아래 명령은 이 폴더에서 실행하세요.
검수한 통합본은 `assets/ctt_lang/lang/ko_kr.json`입니다. 원본 ZIP은 저장소에 포함하지 않습니다.

1. 원본 **Chapter 3 · Quartz Trials · Premium 4.5.6** 월드의 `resourcepacks/resources.zip`을 이 폴더에 `resources.zip`으로 복사합니다.
2. 새 작업 폴더에 영어와 한국어를 18개 모듈로 분리한 뒤 조립합니다.

```powershell
python -B test_build_ko.py
python -B build_ko.py split .\work\edit
python -B build_ko.py build .\work\edit
```

`test_build_ko.py`는 ZIP 없이도 실행됩니다. 통합본과 재조립본의 키 순서와 번역을 검사합니다.
`split`은 원본 팩과 영어 파일의 키, 문구, 순서를 대조합니다. 기존 `modules` 폴더는 덮어쓰지 않습니다.
`build`는 원문 변경, 누락, 중복, 빈 번역, 서식, 개행, 명령어, 후원자 이름과 검수본 변경을 검사합니다.
출력 경로는 이 폴더 아래에서 `assets`와 분리해 지정합니다.

- `work/edit/resources.zip`에 원본 파일과 한국어 JSON 5개가 들어갑니다. 원본 파일별 내용과 ZIP 무결성을 확인한 뒤 결과를 교체합니다.
- `work/edit/changes.csv`는 현재 통합본과의 차이를 기록합니다. 마지막 열은 분리 당시의 번역 출처입니다. 수정 없이 재조립하면 헤더만 남습니다.
- 월드 복사본에 팩을 적용하고 게임 언어를 한국어로 설정합니다. 스크립트는 월드를 수정하지 않습니다. `worldtranslation`의 746개 문구는 해당 키를 참조하는 월드에서만 표시됩니다. 원본 월드에 직접 적힌 영어는 팩만 교체하면 그대로 남습니다.

## 번역 수정

1. 한 번 분리한 뒤에는 `work/edit/modules/<분류>/ko_kr.json`을 고치고 `build`만 다시 실행합니다. 표지판과 책을 참조하는 항목은 참조 대상 키를 수정합니다.
2. 다음 분리에도 쓸 교정은 `assets/ctt_lang/lang/modular/review.json`에 키별로 기록합니다. 문구 전체가 같을 때 적용할 공통 치환은 `characters/tr_key.json`에 기록합니다. 공백도 일치해야 합니다.
3. 새 폴더에서 다시 분리 및 조립하고 차이를 확인합니다. 검수한 출력의 한국어 JSON을 해당 `assets` 경로에 반영한 뒤 테스트합니다. 기존 작업 폴더에서만 수정한 내용은 자동으로 이관되지 않습니다.

통합본이 기본입니다. `item`, `sign`, `book`의 기계 번역은 원문이 일치하고 통합본에 해당 키가 없을 때 사용합니다. 원문이 일치하는 `characters`와 `deaths`의 번역은 통합본보다 우선합니다.
이후 공통 치환, `ctt_dialog`, 키별 교정 순으로 반영합니다. 검수를 마친 `trigger`와 `song`의 847개 키를 보호합니다. 제작 문구는 `custom_crafting_table`에서, 원본 팩에 없는 추가 키는 `ctt_extra`에서 관리합니다. `ctt_dialog`와 `ctt_lang`의 공유 메뉴 29개는 같은 한국어를 사용합니다.

후원자 26명의 이름과 표시명은 원문에 사용된 대소문자와 공백을 보존합니다. 예를 들어 `Dantui People`과 `dantui_people`을 구별합니다. `Frost Lily`, `Lily Pad`와 대명사 `U`는 문맥에 따라 제외합니다. 보호 목록은 `build_ko.py`의 `PLAYERS`와 `ALIASES`에 있습니다.

## 대화 검수

원본 `Cake Team Towers Chapter 3 Update #4.5.6 (Quartz Trials) (Premium).zip`을 이 폴더에 두고 실행합니다. 압축을 풀지 않습니다.

```powershell
python -B audit_dialogue.py .\work\qa
```

현재 `assets` 기준으로 화자 대조표 `Speakers.csv`, 동일 조건 자막 목록 `Subtitle-Index.csv`, 화자를 확정하지 않은 자막 목록 `Unassigned.csv`를 생성합니다. 함수에서 발견한 이름표와 괄호 문제는 콘솔에 출력합니다. 게임 내 재생 확인이 필요한 장면은 [보고서](reports/Dialogue-Report.md)에 정리했습니다.
