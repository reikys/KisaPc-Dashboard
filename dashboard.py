"""KisaPc v2.0.4 점검결과.json을 읽어 오프라인 HTML을 만든다."""
import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from html import escape
import json
from pathlib import Path

LABELS = (
    "암호 변경 주기", "암호 관리 정책", "복구 콘솔 로그인", "공유 폴더", "불필요한 서비스",
    "비인가 메신저", "NTFS 사용", "멀티 부팅", "브라우저 임시 파일", "보안 패치",
    "Windows 지원 상태", "자동 로그인", "백신 업데이트", "실시간 감시", "방화벽",
    "화면 보호기", "이동식 미디어", "원격 지원",
)
TITLES = {f"PC-{i:02d}": title for i, title in enumerate(LABELS, 1)}
STATES = {"양호": "ok", "취약": "bad", "오류": "err", "미점검": "na"}


@dataclass
class Snapshot:
    name: str
    saved: datetime
    states: dict[str, str]
    initial_bad: set[str]


def status_of(item):
    current = item.get("Current")
    state = item.get("Status")
    if current is not None:
        if not isinstance(current, dict) or current.get("Error") or current.get("Status") != state:
            return "오류"
    if state is None or state == "미점검":
        return "미점검"
    return state if state in ("양호", "취약") else "오류"


def read_snapshot(path):
    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("32 MiB 초과")
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(doc, dict) or doc.get("Tool") != "KisaPc 2.0.4":
        raise ValueError("KisaPc 보고서가 아닙니다")
    name = doc.get("Computer")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Computer 누락")
    saved = datetime.strptime(str(doc.get("SavedAt")), "%Y-%m-%d %H:%M:%S")
    items = doc.get("Items")
    if not isinstance(items, list) or not items:
        raise ValueError("점검 목록이 비어 있습니다")
    states, initial_bad = {}, set()
    for item in items:
        code = item.get("Id") if isinstance(item, dict) else None
        if not isinstance(code, str) or code not in TITLES or code in states:
            raise ValueError("알 수 없거나 중복된 점검 코드")
        states[code] = status_of(item)
        rem = item.get("Remediation")
        before = rem.get("Before") if isinstance(rem, dict) else item.get("Check")
        if isinstance(before, dict) and not before.get("Error") and before.get("Status") == "취약":
            initial_bad.add(code)
    return Snapshot(name.strip(), saved, states, initial_bad)


def collect(paths):
    latest = {}
    for index, path in enumerate(paths, 1):
        try:
            snap = read_snapshot(path)
        except (OSError, ValueError, RecursionError) as exc:
            raise ValueError(f"{index}번째 입력의 형식·코드·파일 접근 권한을 확인하세요.") from exc
        key = snap.name.casefold()
        prev = latest.get(key)
        if prev and prev.saved == snap.saved:
            if (prev.states, prev.initial_bad) != (snap.states, snap.initial_bad):
                raise ValueError(f"{index}번째 입력에서 같은 PC·저장 시각의 판정이 충돌합니다.")
        elif not prev or prev.saved < snap.saved:
            latest[key] = snap
    if not latest:
        raise ValueError("점검결과.json 파일을 찾지 못했습니다.")
    return [latest[k] for k in sorted(latest)]


def count_states(snap):
    return Counter(snap.states.get(code, "미점검") for code in TITLES)


def render(snapshots, source_count, show_names=False):
    counts = [count_states(s) for s in snapshots]
    total = Counter()
    for count in counts:
        total.update(count)
    base = sum(len(s.initial_bad) for s in snapshots)
    fixed = sum(s.states[k] == "양호" for s in snapshots for k in s.initial_bad)
    rate = f"{fixed / base:.1%}" if base else "산출 불가"
    items = []
    for code, label in TITLES.items():
        stats = Counter(s.states.get(code, "미점검") for s in snapshots)
        items.append((code, label, stats))
    items.sort(key=lambda x: (-x[2]["취약"], -x[2]["오류"], x[0]))
    item_rows = []
    for code, label, stats in items:
        bars = "".join(f'<i class="{cls}" style="flex:{stats[state]}"></i>'
                       for state, cls in STATES.items() if stats[state])
        values = "".join(f'<td class="{cls}">{stats[state]}</td>' for state, cls in STATES.items())
        item_rows.append(f'<tr><th scope="row"><small>{code}</small> {label}</th>'
                         f'<td><div class="bar" aria-hidden="true">{bars}</div></td>{values}</tr>')
    rows = []
    for i, (snap, count) in enumerate(zip(snapshots, counts), 1):
        name = escape(snap.name) if show_names else f"PC {i:03d}"
        groups = []
        for state in ("취약", "오류", "미점검"):
            codes = [code[3:] for code in TITLES if snap.states.get(code, "미점검") == state]
            groups.append(f'<td class="{STATES[state]}">{", ".join(codes) or "–"}</td>')
        rows.append(f'<tr><th scope="row">{name}</th><td>{snap.saved:%Y-%m-%d %H:%M}</td>'
                    f'<td>{count["양호"]}</td>{"".join(groups)}</tr>')
    metrics = [
        ("대상 PC", len(snapshots), f"보고서 {source_count}개 중 최신본 기준"),
        ("취약", total["취약"], f'{sum(bool(c["취약"]) for c in counts)}대에서 확인'),
        ("확인 필요", total["오류"] + total["미점검"], f'오류 {total["오류"]}건 · 미점검 {total["미점검"]}건'),
        ("조치율", rate, f"초기 취약 {base}건 중 양호 전환 {fixed}건"),
    ]
    summary = "".join(f"<div><dt>{title}</dt><dd>{value}</dd><dt>{detail}</dt></div>"
                      for title, value, detail in metrics)
    style = Path(__file__).with_name("report.css").read_text(encoding="utf-8")
    privacy = "실제 PC 이름 포함 · 외부 공유 주의" if show_names else "PC 이름 숨김 · 번호는 이 보고서 안에서만 유효"
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>KisaPc | PC 보안 점검 현황</title><style>{style}</style></head>
<body><main><header><b>KisaPc / DASHBOARD</b><span>{privacy}</span></header>
<h1>PC 보안 점검 현황</h1>
<p>최신 보고서 저장일　{min(s.saved for s in snapshots):%Y.%m.%d} ~ {max(s.saved for s in snapshots):%Y.%m.%d}</p>
<dl>{summary}</dl>
<section><h2>항목별 점검 결과 <small>취약 PC가 많은 순 · 단위 대</small></h2>
<div class="scroll" tabindex="0"><table><thead><tr><th>점검 항목</th><th>판정 분포</th>
<th class="ok">양호</th><th class="bad">취약</th><th class="err">오류</th><th class="na">미점검</th>
</tr></thead><tbody>{''.join(item_rows)}</tbody></table></div></section>
<section><h2>PC별 확인 목록 <small>항목 번호 01은 PC-01을 뜻합니다</small></h2>
<div class="scroll" tabindex="0"><table class="hosts"><thead><tr><th>PC</th><th>저장 시각</th>
<th>양호 건수</th><th class="bad">취약 번호</th><th class="err">오류 번호</th><th>미점검 번호</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div></section>
<footer>조치율은 각 PC의 최신 보고서에서 최초 취약으로 확인된 항목 중 최종 양호인 비율입니다.
조회 오류는 별도 집계합니다. 최신 보고서에 없는 항목은 미점검으로 표시합니다.</footer></main></body></html>"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, help="JSON 파일 또는 점검결과.json을 모은 폴더")
    parser.add_argument("-o", "--output", required=True, type=Path, help="새 HTML 파일")
    parser.add_argument("--show-names", action="store_true", help="실제 PC 이름 포함 (내부용)")
    args = parser.parse_args(argv)
    if args.output.suffix.lower() != ".html":
        parser.error("출력 확장자는 .html이어야 합니다.")
    try:
        paths = []
        for src in args.inputs:
            if src.is_dir():
                matches = sorted(src.rglob("점검결과.json"))
                if not matches:
                    raise ValueError("지정한 폴더에 점검결과.json이 없습니다.")
                paths.extend(matches)
            else:
                paths.append(src)
        snapshots = collect(paths)
        report = render(snapshots, len(paths), args.show_names)
        with args.output.open("x", encoding="utf-8") as out:
            out.write(report)
    except FileExistsError:
        parser.error("같은 이름의 파일이 이미 있습니다. 다른 출력 이름을 지정하세요.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"보고서 {len(paths)}개 → PC {len(snapshots)}대 집계 완료")


if __name__ == "__main__":
    main()
