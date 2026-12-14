"""Offline comparison of two independently authorized single-run traces."""

from html import escape
from itertools import zip_longest

from . import public_view


_GROUPS = {
    "事件": ("kind",),
    "决策": ("action", "model", "stage"),
    "工具": ("tool", "code", "status"),
    "证据": ("evidence_id",),
    "结果": ("result_sha256",),
    "用量": ("input_tokens", "output_tokens", "cached_input_tokens"),
    "费用": ("cost_units",),
}


def _ordered(events):
    source = list(events)
    if len({event["run_id"] for event in source}) != 1:
        raise ValueError("Expected a single nonempty run on each side")
    rows = sorted(source, key=lambda event: event["sequence"])
    if [event["sequence"] for event in rows] != list(range(1, len(rows) + 1)):
        raise ValueError("Incomplete or duplicate sequences")
    return list(zip(rows, public_view(rows)))


def _cell(row):
    if row is None:
        return "—"
    safe = row[1]
    details = safe["details"]
    tokens = [str(details.get(key, "?")) for key in ("input_tokens", "output_tokens")]
    label = safe["kind"]
    if tokens != ["?", "?"]:
        label += " · " + " / ".join(tokens)
    return escape(label)


def render_pair(left, right, *, authorize):
    """Return an inert comparison. Never interpolate identifiers or raw event values into HTML."""
    if not callable(authorize) or authorize() is not True:
        raise PermissionError("Comparison denied")
    baseline, candidate = _ordered(left), _ordered(right)
    rows = []
    first = None
    for i, (a, b) in enumerate(zip_longest(baseline, candidate), 1):
        changed = []
        if a is None or b is None:
            changed.append("缺失事件")
        else:
            for name, fields in _GROUPS.items():
                def values(row):
                    event = row[0]
                    return [event["kind"] if key == "kind" else event["details"].get(key)
                            for key in fields]
                if values(a) != values(b):
                    changed.append(name)
        if changed and first is None:
            first = i
        note = "、".join(changed) or "—"
        tag = ' class="diff"' if changed else ""
        rows.append(f"<tr{tag}><td>{i}</td><td>{_cell(a)}</td><td>{_cell(b)}</td><td>{note}</td></tr>")
    heading = f"首处分歧在第 {first} 条事件" if first else "已记录的字段一致"
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>ArcLoom · 运行对照</title>
<style>
body{{max-width:68rem;margin:auto;padding:4vw;color:#102643;font:16px/1.6 system-ui}}
header{{color:#164ed1;font-weight:bold}}h1{{font-size:clamp(1.3rem,4vw,2.1rem)}}
table{{border-collapse:collapse;width:100%;text-align:left;overflow-wrap:anywhere}}
th,td{{padding:.65em;border-bottom:1px solid #d9e2ef}}th{{background:#143254;color:white}}
.diff{{background:#fff1ce;color:#6b3705}}tr:first-child td{{border-top:1px solid #d9e2ef}}
@media(max-width:540px){{table{{font-size:13px}}td,th{{padding:.3em}}}}
</style><header>ArcLoom · 运行对照</header><h1>{heading}</h1>
<p>按事件顺序对齐。数字为输入 / 输出 Token。未记录的证据、结果或费用无法核对。</p>
<table><thead><tr><th>序号</th><th>基线</th><th>候选</th><th>差异</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></html>"""
