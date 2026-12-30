# Minecraft Party 2, 미니게임 맵 비공식 번역

이 번역은 맵 제작자와 공식적으로 관련이 없으며, 오직 개인적인 사용을 목적으로 제작되었습니다.  
원본 맵은 [여기](https://www.planetminecraft.com/project/minecraft-party-2-6030280/)에서 확인할 수 있습니다.

자동번역기: kunho-park  
수동번역: TheOnlyMann  

## 한국어 번역 업데이트

`Minecraft Party 2` 저장소에서 직접 `git pull`한 뒤 `lang/stuff`에서 실행합니다. 영어 원문은 같은 저장소의 `language files/en_us.json`에서 읽고 조사는 `data/`의 함수와 JSON을 기준으로 판별합니다.

- `python update.py`로 변경 내용을 미리 봅니다.
- `python update.py --apply`로 번역 표를 갱신하고 조립과 조사 치환을 실행합니다.
- 한국어 번역 표만 수정했다면 `python combine.py`로 조립과 조사 치환을 다시 실행합니다.

실행할 때마다 `assembly/날짜/`에 조립 원본 `ko_kr.json`, 배포용 `final/ko_kr.json`, 조사별 판단 근거와 인수 경고를 담은 `josa_report.json`이 생성됩니다. 매번 원본의 이중 조사를 분석하므로 번역 표에는 이중 조사를 유지하세요. 데이터팩 호출 정보는 `josa/calls.json.gz`에 저장되며 데이터 파일이 바뀌면 다시 분석합니다.
