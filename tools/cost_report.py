"""Build logs\\cost_report.html: what making a video cost, from the logs only (no claude call, no tokens).

usage:  python tools\\cost_report.py        then open anim\\logs\\cost_report.html in a browser

Reads
  logs\\video_costs.jsonl           one line per run of tools\\measure.py
  logs\\video_costs_backfill.jsonl  runs before measure.py existed (filled from the old logs, marked 後から集計)
  logs\\llm_calls.jsonl             every claude -p call (llm.py)
  ~\\.claude\\projects\\D--claude*\\*.jsonl   Remote Control sessions on this PC (only those that touch D:\\claude\\anim)
  logs\\session_usage.json          cloud sessions of the project, written by Claude when asked ("コストを集計して")
"""
import datetime
import glob
import html
import json
import os


import paths as P  # where things are on this PC (tools\paths.py)

ANIM = P.ANIM
LOGS = P.LOGS
OUT = os.path.join(LOGS, "cost_report.html")
PROJECTS = os.path.join(os.path.expanduser("~"), ".claude", "projects")

# 既存動画制作ログの数値検証.md (2026-10-10): the 7 s video Claude made directly in Blender on 2026-10-06
DIRECT = {"label": "直接依頼（10/6、Claude が Blender を直接操作）", "video_sec": 7, "usd": 8.90,
          "input_tokens": 20534778 + 353311, "output_tokens": 98391, "wall_sec": 22 * 60 + 40}

MODE_JA = {"full": "一から（構造化あり）", "story": "再作成（story使い回し）", "beats": "再作成（beats指定）",
           "local_llm": "一から（ローカルLLM）", "reshoot": "演出だけ撮り直し", "retext": "文字だけ差し替え"}
FIRST = {"full", "local_llm"}


def jsonl(path):
    if not os.path.exists(path):
        return []
    out = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def tok_in(u):
    return (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0) + \
           (u.get("cache_read_input_tokens") or 0)


def rc_sessions():
    """Token sums of Remote Control sessions on this PC that worked in D:\\claude\\anim."""
    rows = []
    for path in glob.glob(os.path.join(PROJECTS, "D--claude*", "*.jsonl")):
        if os.path.getsize(path) == 0:
            continue
        seen, tin, tout, t0, t1, anim, models = set(), 0, 0, None, None, False, set()
        for line in open(path, encoding="utf-8", errors="replace"):
            if not anim and "claude\\\\anim" in line:
                anim = True
            if '"usage"' not in line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            m = r.get("message") or {}
            u = m.get("usage")
            key = (m.get("id"), r.get("requestId"))
            if not u or key in seen:  # one API reply is written as several lines with the same usage
                continue
            seen.add(key)
            tin += tok_in(u)
            tout += u.get("output_tokens") or 0
            models.add(m.get("model") or "?")
            ts = r.get("timestamp")
            if ts:
                t0 = min(t0, ts) if t0 else ts
                t1 = max(t1, ts) if t1 else ts
        if anim and seen:
            rows.append({"session": os.path.splitext(os.path.basename(path))[0][:8], "start": t0, "end": t1,
                         "calls": len(seen), "input_tokens": tin, "output_tokens": tout,
                         "model": ", ".join(sorted(models))})
    return sorted(rows, key=lambda r: r["start"] or "")


def utc_to_local(ts):
    if not ts:
        return ""
    try:
        t = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
        return t.strftime("%m/%d %H:%M")
    except ValueError:
        return ts[:16]


def n(x):
    return "" if x is None else f"{x:,.0f}"


def usd(x):
    return "" if x is None else "$0" if x == 0 else f"${x:,.4f}" if x < 0.01 else f"${x:,.3f}"


def mins(s):
    return "" if s is None else f"{s / 60:.1f}分"


def e(s):
    return html.escape(str(s if s is not None else ""))


def table(head, rows):
    h = "".join(f"<th>{e(x)}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<div class=tw><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"


def main():
    videos = [dict(v, backfill=True) for v in jsonl(os.path.join(LOGS, "video_costs_backfill.jsonl"))] + \
             jsonl(os.path.join(LOGS, "video_costs.jsonl"))
    calls = jsonl(os.path.join(LOGS, "llm_calls.jsonl"))
    rcs = rc_sessions()
    cloud_path = os.path.join(LOGS, "session_usage.json")
    cloud = json.load(open(cloud_path, encoding="utf-8")) if os.path.exists(cloud_path) else {}

    # tiles: per second of video, first-time vs re-make vs the direct request
    def per_sec(vs):
        vs = [v for v in vs if v.get("video_sec")]
        sec = sum(v["video_sec"] for v in vs)
        if not sec:
            return None
        return {"n": len(vs), "out": sum(v["llm"]["output_tokens"] for v in vs) / sec,
                "inp": sum(v["llm"]["input_tokens"] for v in vs) / sec,
                "usd": sum(v["llm"]["usd_estimate"] for v in vs) / sec,
                "wall": sum(v.get("wall_sec") or 0 for v in vs) / sec}
    first = per_sec([v for v in videos if v["mode"] in FIRST])
    remake = per_sec([v for v in videos if v["mode"] not in FIRST])
    d = DIRECT
    direct = {"n": 1, "out": d["output_tokens"] / d["video_sec"], "inp": d["input_tokens"] / d["video_sec"],
              "usd": d["usd"] / d["video_sec"], "wall": d["wall_sec"] / d["video_sec"]}

    def tile(title, t, note):
        if not t:
            return f"<div class=tile><h3>{e(title)}</h3><p class=muted>まだ記録なし</p></div>"
        return (f"<div class=tile><h3>{e(title)}</h3><div class=big>{usd(t['usd'])}<small> / 動画1秒</small></div>"
                f"<p>出力 {n(t['out'])} ・ 入力 {n(t['inp'])} トークン / 秒</p>"
                f"<p>PC {t['wall']:.0f} 秒 / 動画1秒 ・ {t['n']} 本</p><p class=muted>{e(note)}</p></div>")
    ratio = ""
    if first and first["usd"]:
        ratio = f"<p class=ratio>一から作っても、直接依頼の <b>約{direct['usd'] / first['usd']:,.0f}分の1</b>（claude -p 分だけで比較）</p>"
    tiles = ("<div class=tiles>" + tile("一から作成", first, "claude -p の分のみ") +
             tile("再作成", remake, "story使い回し・撮り直し・文字差し替え") +
             tile("参考：直接依頼", direct, "10/6 の7秒動画。会話そのものの数字") + "</div>" + ratio)

    vrows = []
    for v in sorted(videos, key=lambda v: v.get("start") or ""):
        l = v.get("llm") or {}
        q = ""
        if v.get("quota_before_pct") is not None and v.get("quota_after_pct") is not None:
            q = f"{v['quota_after_pct'] - v['quota_before_pct']:+.1f}%"
        vrows.append([e((v.get("start") or "")[5:16].replace("T", " ")), e(v.get("name")),
                      e(MODE_JA.get(v["mode"], v["mode"]) + (f" ＋判定{v['judge']}" if v.get("judge") else "")),
                      e(v.get("video_sec") or ""), mins(v.get("wall_sec")), n(l.get("calls")),
                      n(l.get("input_tokens")), n(l.get("output_tokens")), usd(l.get("usd_estimate")), q,
                      e(("後から集計。" if v.get("backfill") else "") + (v.get("note") or ""))])
    vtable = table(["開始", "名前", "種類", "動画秒", "PC時間", "呼出", "入力", "出力", "$換算", "週間枠", "メモ"], vrows)

    by_day = {}
    for c in calls:
        k = (c.get("time", "")[:10], c.get("label", "?"), c.get("model", "?"))
        b = by_day.setdefault(k, [0, 0, 0, 0.0])
        u = c.get("usage") or {}
        b[0] += 1
        b[1] += tok_in(u)
        b[2] += u.get("output_tokens") or 0
        b[3] += c.get("cost_usd_estimate") or 0.0
    ctable = table(["日付", "用途", "モデル", "回数", "入力", "出力", "$換算"],
                   [[e(k[0]), e(k[1]), e(k[2]), n(b[0]), n(b[1]), n(b[2]), usd(b[3])]
                    for k, b in sorted(by_day.items())])

    rtable = table(["開始", "終了", "セッション", "モデル", "API呼出", "入力", "出力"],
                   [[e(utc_to_local(r["start"])), e(utc_to_local(r["end"])), e(r["session"]), e(r["model"]),
                     n(r["calls"]), n(r["input_tokens"]), n(r["output_tokens"])] for r in rcs] +
                   [["<b>合計</b>", "", "", "", n(sum(r["calls"] for r in rcs)),
                     n(sum(r["input_tokens"] for r in rcs)), n(sum(r["output_tokens"] for r in rcs))]])
    p_in = sum(tok_in(c.get("usage") or {}) for c in calls)
    p_out = sum((c.get("usage") or {}).get("output_tokens") or 0 for c in calls)
    r_out = sum(r["output_tokens"] for r in rcs)
    share = (f"<p class=ratio>出力トークンで比べると、会話側（このPCのリモートコントロール）は claude -p の "
             f"<b>約{r_out / p_out:,.0f}倍</b>（会話 {n(r_out)} / claude -p {n(p_out)}、入力は {n(sum(r['input_tokens'] for r in rcs))} / {n(p_in)}）</p>"
             if p_out and r_out else "")
    crows = [[e(s.get("title")), e(utc_to_local(s.get("start"))), e(utc_to_local(s.get("end"))),
              n(s.get("input_tokens")), n(s.get("output_tokens")), usd(s.get("usd_list"))]
             for s in cloud.get("sessions", [])]
    ctable2 = table(["スレッド", "開始", "最終", "入力", "出力", "$換算（定価）"], crows) if crows else \
        "<p class=muted>まだありません。Claude に「コストを集計して」と頼むと、このプロジェクトのスレッドの分を書き込みます。</p>"
    cnote = e(cloud.get("note", ""))

    page = f"""<!doctype html><html lang=ja><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>動画コスト</title>
<style>
:root{{--bg:#fafaf8;--fg:#1d1d1b;--mut:#6b6b66;--line:#e2e1dc;--card:#fff;--acc:#2f6f4f}}
@media (prefers-color-scheme:dark){{:root{{--bg:#171716;--fg:#ecebe6;--mut:#a3a29c;--line:#34332f;--card:#201f1d;--acc:#7cc39b}}}}
body{{background:var(--bg);color:var(--fg);font:15px/1.6 system-ui,"Yu Gothic UI",sans-serif;margin:0;padding:24px 16px;}}
main{{max-width:1100px;margin:auto}} h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:17px;margin:32px 0 8px}}
.muted{{color:var(--mut)}} .tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin-top:16px}}
.tile{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}}
.tile h3{{margin:0 0 6px;font-size:14px;color:var(--mut);font-weight:600}} .tile p{{margin:2px 0;font-size:13px}}
.big{{font-size:28px;font-weight:700;color:var(--acc);font-variant-numeric:tabular-nums}} .big small{{font-size:13px;color:var(--mut);font-weight:400}}
.ratio{{font-size:16px;margin:14px 0 0}} .tw{{overflow-x:auto}}
table{{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}}
th,td{{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;white-space:nowrap}} th{{color:var(--mut);font-weight:600}}
</style></head><body><main>
<h1>動画コスト</h1><p class=muted>作成 {datetime.datetime.now():%Y-%m-%d %H:%M}・ログからの集計のみ。$は claude -p が返す API 定価換算で、Max/Pro の請求額ではありません。</p>
{tiles}
{share}
<h2>動画ごと</h2>{vtable}
<p class=muted>週間枠は measure.py の --quota-before / --quota-after で /status の％を書いたときだけ出ます。</p>
<h2>claude -p 呼び出し（日別）</h2>{ctable}
<h2>会話側：このPCのリモートコントロール</h2><p class=muted>D:\\claude\\anim を触ったセッションのみ。動画1本ごとには分けられません。</p>{rtable}
<h2>会話側：クラウドのスレッド</h2><p class=muted>{cnote}</p>{ctable2}
</main></body></html>"""
    open(OUT, "w", encoding="utf-8").write(page)
    print(f"cost_report: {len(videos)} videos, {len(calls)} claude -p calls, {len(rcs)} RC sessions -> {OUT}")


if __name__ == "__main__":
    main()
