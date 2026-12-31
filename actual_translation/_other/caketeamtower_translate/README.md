# Cake Team Towers 한국어 번역

[원본 맵](https://www.patreon.com/c/CakeTeamTowers/home) · Chapter 3, Quartz Trials, Premium 4.5.6

맵 제작자와 공식적으로 관련이 없는 개인 사용 목적의 번역입니다. 자동번역기는 kunho-park가 개발했고, 수동 번역은 TheOnlyMann이 맡았습니다.

**번역은 `assets/`에서 수정합니다.** 완성된 리소스팩은 `work/release/resources.zip`입니다. 월드 ZIP을 직접 읽으며 월드 파일을 변경하지 않습니다.

## 시작하기

이 README가 있는 폴더에서 PowerShell을 엽니다. Python 3.11 환경에서 확인했습니다. 월드 분석에는 `amulet-nbt`가 필요합니다. 기존 번역을 빌드할 때는 표준 라이브러리만 사용합니다.

```powershell
python -m pip install -r requirements.txt
```

원본 월드 ZIP은 별도로 준비합니다. 현재 번역 기준 파일은 `Cake Team Towers Chapter 3 Update #4.5.6 (Quartz Trials) (Premium).zip`입니다. 저장소를 새로 받았다면 이 폴더에 해당 파일을 두세요. 빌드는 `work/resources.zip`이 없으면 기록된 월드 ZIP에서 원본 팩을 복원합니다.

### 현재 번역만 수정할 때

1. 키를 찾기 어렵다면 `python build_ko.py review`를 실행한 뒤 `work/review/lookup.csv`에서 키나 영어 문구를 검색합니다.
2. 아래 표에서 편집할 파일을 찾아 한국어 값만 고칩니다. 영어 파일과 키는 유지합니다.
3. 다음 명령으로 검수 자료를 갱신하고 빌드합니다. 기존 번역을 수정할 때는 `analyze`와 `apply`를 다시 실행할 필요가 없습니다.

```powershell
python build_ko.py review
python build_ko.py build
```

한국어 JSON은 `work/release/assets/<namespace>/lang/ko_kr.json`에서 확인할 수 있습니다. 이 폴더는 다음 빌드에서 교체됩니다. 게임 언어를 한국어로 설정하고 월드 복사본에서 완성된 팩을 사용하세요.

### 새 버전의 맵을 받았을 때

원본 월드 ZIP을 이 프로젝트 폴더 안에 두고, 아래 예시의 파일 이름을 실제 이름으로 바꿉니다. 입력은 이미 한국어가 추가된 팩이 아닌 원본 월드입니다.

```powershell
python build_ko.py analyze ".\새 맵.zip"
```

`analyze`는 월드 루트의 `resources.zip` 또는 `resourcepacks/resources.zip`을 찾습니다. 원본 ZIP을 보존하고 그 안의 언어 파일을 `work/next/assets/<namespace>/lang/`에 꺼냅니다. 데이터팩 함수와 JSON, 월드 리전과 엔티티, 스코어보드를 조사합니다. 팩의 영어 파일을 기준으로 이전 번역을 이관합니다. 기존 `assets/`와 현재 빌드는 이 단계에서 바뀌지 않습니다.

**먼저 `work/next/review/`를 검토하세요.**

| 파일 | 확인할 내용 |
| --- | --- |
| `changes.csv` | 신규, 삭제, 원문 변경, 사용 문맥 변경, 보호 이름, 이전 번역과 제안 |
| `warnings.json` | 맵과 팩의 원문 차이, 명령어 불일치, 분석하지 못한 청크 |
| `references.csv` | 원본 언어 파일과 보충 번역에서 찾지 못한 참조와 첫 사용처 |
| `literal-pages.csv` | 표지판과 책에 직접 적힌 영문이 포함된 문구 |

검토 후 아래 명령을 실행합니다.

```powershell
python build_ko.py apply
```

`apply`는 후보를 현재 `assets/`, `analysis/`, `work/resources.zip`, `work/review/`에 반영합니다. 직전 상태를 `work/history/<시각>/`에 보존합니다. 분석 후 현재 번역이나 후보의 원본·번역 파일이 변경됐다면 적용을 거부합니다. 다시 분석하려면 필요한 변경을 보관하고 `work/next`의 폴더 이름을 바꿔 기존 후보를 남겨 두세요. 생성 중 오류가 난 경우에도 이 폴더를 확인합니다.

- 같은 키와 원문은 번역을 유지합니다. 화자, 조립 순서나 사용처가 바뀌면 `context changed`로 표시합니다. 기존 번역을 읽고 문맥에 맞게 수정합니다.
- 새 키와 영어가 달라진 키는 이전 번역이나 같은 문구를 후보로 제시합니다. 이름 고정, 공통 치환, 참조 등으로 결정되지 않은 항목은 빈칸입니다. 빈 번역이 있으면 빌드가 중단됩니다.
- 삭제된 키는 신규 팩에 넣지 않습니다. 이전 번역은 변경 목록과 백업에서 확인합니다.
- 새로 추가된 원본 네임스페이스의 영어 파일에도 한국어 작업 파일을 만듭니다. 외부 번역 서비스로 문구를 보내지 않습니다.

이관 후 `assets/`에서 빈칸과 문맥 변경을 검수하고 `python build_ko.py build`를 실행합니다.

## 편집 파일

주 언어 파일은 `assets/ctt_lang/lang/en_us.json`입니다. 키 순서와 원문을 보존합니다. 주 언어의 한국어 통합본은 빌드할 때 조립합니다.

아래 경로는 `assets/ctt_lang/lang/modular/` 기준입니다. 각 분류의 `en_us.json`과 `ko_kr.json`은 동일한 키를 사용합니다. 하나의 키가 여러 장소에 표시돼도 편집 위치는 한 곳입니다.

| 편집 파일 | 편집 범위 | 검수할 파일 |
| --- | --- | --- |
| `sign/ko_kr.json` | 표지판 문구 | `sign.csv`에서 좌표, 앞뒷면, 네 줄과 공유 키 확인 |
| `book/ko_kr.json` | 책 본문 | `book.csv`에서 독서대, 페이지와 줄바꿈 확인 |
| `deaths/ko_kr.json` | 사망 메시지 | `deaths.csv`에서 사망자·공격자 선택자가 들어간 문장 확인 |
| `trigger/ko_kr.json` | 도움말 제목, 공통 조건, 설명, 관련 안내 | `help.csv`, `commands.csv` |
| `song/ko_kr.json` | 재생 문구, 곡명, 개별 크레딧 | `song-functions.csv` |
| `song/composers.json` | 작곡가와 편곡가별 표기 | `Yugo Kanno`는 칸노 유고, `Toby Fox`는 원문 유지 |
| `characters/tr_key.json` | 공통 인명과 문구 | `lookup.csv`에서 `characters/tr_key`로 연결된 키 확인 |
| `item`, `floors`, `lobby` 등 각 폴더의 `ko_kr.json` | 아이템, 장면, 로비, 개별 예외 등 | `lookup.csv`, `speakers.csv` |

검수 파일은 적용 후 `work/review/`에 있습니다. `review`는 현재 번역으로 문맥 표를 다시 만듭니다. 버전 이관 시점의 `changes.csv`, `warnings.json`, `references.csv`는 유지합니다. CSV는 참조용이며 직접 수정한 값은 빌드에 반영되지 않습니다.

### 자동 보호와 공통 치환

- `/trigger Help`의 이름은 함수가 조립하는 첫 이름 컴포넌트에서 찾습니다. 원문 그대로 출력하므로 해당 이름은 번역 파일에 없습니다. 4.5.6에서는 도움말 이름 30개와 표지판 이름 6개가 고정됩니다. 일반 명사로 쓰인 `Bank`는 ‘은행’으로 번역할 수 있습니다.
- 같은 `/trigger` 줄을 공유하는 표지판도 면별로 검사합니다. 대사와 설명에 들어간 명령어의 대소문자와 `set 2` 같은 인수를 유지하세요. 원본 도움말의 `Unweld`와 실제 등록명 `UnWeld` 차이는 원문 경고로 남깁니다.
- `tr_key.json`은 공백을 포함한 영어 문구 전체에 적용합니다. 연결된 키를 함께 변경하고 이미 분리한 문맥별 예외를 유지합니다. 기존 용어의 값은 즉시 반영됩니다. 새 치환이나 작곡가를 추가한 뒤에는 재분석해야 연결 후보를 확인할 수 있습니다. 처음 보는 작곡가의 표기는 직접 검수합니다.
- 후원자 닉네임 26개와 별칭의 철자 및 대소문자를 유지합니다. 목록은 `build_ko.py`의 `PLAYERS`, `ALIASES`에 있습니다.
- 게임 메뉴는 `assets/ctt_dialog/lang/ko_kr.json`, 제작대 문구는 `assets/custom_crafting_table/lang/ko_kr.json`에서 수정합니다. 연결된 주 언어 키에도 같은 번역을 사용합니다.
- `assets/ctt_extra/lang/ko_kr.json`은 맵에서 이미 참조하고 원본 팩이 정의하지 않은 번역을 보충합니다. `references.csv`에는 기본 게임 키나 사용하지 않는 지역의 참조도 포함되므로 필요한 키만 확인하고 추가하세요.

## 출력과 검사

기본 팩은 4.5.6 기준으로 `ctt_lang`, `ctt_dialog`, `custom_crafting_table`, `ctt_extra`를 포함합니다. 아래 선택 명령은 `worldtranslation` 746키까지 포함해 같은 출력 ZIP을 교체합니다. 해당 키를 참조하도록 별도로 수정된 월드에서만 추가 번역이 표시됩니다.

```powershell
python build_ko.py build --with-world
```

```powershell
python test_build_ko.py
python audit_dialogue.py
```

테스트는 임시 맵 두 버전으로 분석, 이관, 충돌 방지와 빌드를 검증하고 현재 번역의 키, 서식과 명령어를 확인합니다. 대화 검사는 분석한 원본 월드가 있어야 실행됩니다. `work/review/`에 `Speaker-Names.csv`, `Unassigned.csv`, `Subtitle-Index.csv`를 기록합니다. 스크립트의 정적 분석으로 확인할 수 없는 화면 폭과 자막 타이밍은 별도로 게임 안에서 확인하세요.

## 보관과 Git

- `assets/`와 `analysis/`는 함께 관리합니다. `analysis/`에는 사용처 비교 정보와 키 연결, 원본 해시가 들어 있습니다.
- `_old/`는 이전 통합본, 초안, 스크립트와 [영문 보고서](_old/reports/Dialogue-Report.md)를 보관합니다. 활성 번역이 있으면 이 폴더의 파일은 재적용하지 않습니다.
- ZIP과 `work/`는 로컬 파일입니다. 여기에 생성된 빌드, 분석 캐시와 이관 백업은 Git에서 제외합니다. `work/release/assets`에는 보관할 수동 작업을 두지 마세요.
