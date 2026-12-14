# KisaPc Dashboard

여러 PC에서 받은 [KisaPc](https://github.com/reikys/KisaPc) 점검 결과를 한 장의 한국어 HTML로 정리합니다. 취약 PC가 많은 항목부터 보여 주고 PC마다 다시 확인할 번호를 표시합니다. 데이터는 로컬에서만 읽습니다. 네트워크 연결, 관리자 권한, 외부 패키지가 필요 없습니다.

## 1분 안에 예제 확인

Python 3.10 이상에서 프로젝트 폴더를 엽니다. Windows에서는 `python3` 대신 `py -3`도 사용할 수 있습니다.

```sh
python3 dashboard.py examples -o example.html
```

생성된 `example.html`을 브라우저로 엽니다. 가상 보고서 4개에서 PC 3대가 나오며 취약 4건, 오류 1건, 미점검 2건입니다. 최초 취약 7건 중 3건이 양호로 바뀌어서 조치율은 42.9%입니다.

## 실무에서 쓰기

1. 승인된 내부 폴더에 PC별 하위 폴더를 만들어 각각의 `점검결과.json`을 넣습니다. 백업·화면 캡처는 필요 없습니다.
2. 아래 예시의 `reports`를 수집 폴더로 바꾸세요. 개별 JSON 파일 경로를 여러 개 나열해도 됩니다.
3. 내부 담당자가 실제 PC 이름을 확인해야 할 때만 `--show-names`를 붙이세요. 파일이 이미 있으면 새 이름을 지정해야 합니다.

```sh
python3 dashboard.py reports -o summary.html
python3 dashboard.py reports --show-names -o internal.html
```

## 집계 규칙

- [v2.0.4의 JSON 출력](https://github.com/reikys/KisaPc/blob/v2.0.4/lib/Kisa.Report.ps1)을 기준으로 합니다. 폴더 입력은 이름이 `점검결과.json`인 파일만 하위 폴더까지 읽습니다. 파일당 최대 32 MiB입니다.
- 컴퓨터 이름의 대소문자를 무시하고 저장 시각(`SavedAt`)이 가장 늦은 한 건을 사용합니다. 같은 이름의 다른 PC나 다른 사용자, 시간대가 섞이면 별도 폴더로 집계하세요. 같은 시각의 중복 판정이 충돌하면 중단할 수 있습니다.
- PC-01부터 PC-18까지 최종 `Status`를 사용합니다. 조회 오류, 상태 불일치, 낯선 판정은 오류입니다. 최신 보고서에 빠진 항목은 미점검입니다. 이전 결과를 가져와 채우지 않습니다.
- 조치율의 분모는 최신 보고서에서 `Remediation.Before` 또는 조치가 없으면 `Check`가 오류 없이 취약이었던 건수입니다. 분자는 그중 현재 양호인 건수입니다. 분모가 0이면 산출하지 않습니다. 별도 점검일 사이의 변화는 계산하지 않습니다.
- 기본 출력은 사용자·원본 근거·장비명을 제외합니다. 그래도 시각 및 점검 결과가 남으므로 원본과 보고서를 공개 저장소에 올리지 마세요. KISA 공식 인증 자료가 아닙니다.

## 테스트

```sh
python3 -m unittest discover -s tests -v
```
