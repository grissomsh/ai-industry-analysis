#!/usr/bin/env python3
"""fetch_sdllmtk.py — 抓取 Silicon Data SDLLMTK（LLM Token 支出价格指数）

数据源：https://www.silicondata.com/products/silicon-index/llm-token-expenditure-index
页面内嵌三条 8 日滚动序列（转义 JSON）：混合指数（SDLLMTK，与页面主读数一致）、
闭源指数（≈SDLLMCS，$2.5-3 区间）、第三序列（≈0.4 区间，官方未标名，暂记 sub_other）。
历史限制：页面只暴露最近 8 天 → 本地 CSV 逐日累积，无法回补。

用法：python3 fetch_sdllmtk.py --outdir <项目>/data/market_data [--backfill]
      --backfill：经 Wayback Machine 历史快照回补（每快照含当时最近 8 天，拼接成史；
      快照间隔决定覆盖密度，11 月上中旬为快照真空段）
输出：SDLLMTK.csv（date, sdllmtk, sdllmcs, sub_other）+ 控制台摘要（含 7D 变化与
      可直接粘贴到 耦合点/30 的 markdown 行）。
口径坑（2026-12-16 实测）：页面 7D 徽章箭头为原生下箭头 rotate-180=向上，勿凭箭头
方向判断涨跌——一律以序列数值自算。
"""
import argparse, csv, json, os, re, subprocess, sys, time, urllib.request

def curl(url, timeout=40, retries=3):
    """archive.org 对 urllib 不稳定（RemoteDisconnected），Wayback 相关抓取走 curl 子进程"""
    for i in range(retries):
        r = subprocess.run(["curl", "-sL", "--compressed", "--max-time", str(timeout), "-A", UA["User-Agent"], url],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout:
            return r.stdout
        time.sleep(2)
    return ""

URL = "https://www.silicondata.com/products/silicon-index/llm-token-expenditure-index"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}

def fetch():
    req = urllib.request.Request(URL, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "ignore")

def parse(html):
    m = re.search(r"As of ([A-Z][a-z]{2} \d{1,2}, \d{4})", html)
    asof = m.group(1) if m else "?"
    blocks = re.findall(r'points\\":\[(.*?)\]', html, re.S)
    series = []
    for b in blocks:
        pts = re.findall(r'date\\":\\"([\d-]+)\\"[^}]*?price\\":([\d.]+)', b)
        if len(pts) >= 4:
            series.append(pts)
    # 主显示值
    mv = re.search(r'text-\[48px\][^>]*>([\d.]+)<', html)
    main_disp = float(mv.group(1)) if mv else None
    # 按"末值≈主显示值"识别混合指数；按数值区间识别闭源
    sdllmtk = sdllmcs = sub = None
    for pts in series:
        last = float(pts[-1][1])
        if main_disp is not None and abs(last - main_disp) < 0.05:
            sdllmtk = pts
        elif last > 1.5:
            sdllmcs = pts
        else:
            sub = pts
    return asof, sdllmtk, sdllmcs, sub

def backfill_snapshots(parse_fn):
    """经 Wayback 快照收集历史序列，返回 [(series_main, series_cs, series_sub), ...]"""
    cdx = ("http://web.archive.org/cdx/search/cdx?url="
           "silicondata.com/products/silicon-index/llm-token-expenditure-index"
           "&from=20251101&to=20261231&output=json&filter=statuscode:200")
    body = curl(cdx)
    if not body:
        print("   CDX 查询失败（archive.org 无响应）")
        return []
    rows = json.loads(body)
    out = []
    for row in rows[1:]:
        ts = row[1]
        link = f"https://web.archive.org/web/{ts}id_/{URL.replace('https://','')}"
        try:
            html = curl(link)
            _, main, cs, sub = parse_fn(html) if html else (None, None, None, None)
            if not main and html:
                main = parse_headline(html)  # 旧版页面回退：单点
            if main:
                out.append((ts, main, cs, sub))
                kind = "窗口" if len(main) > 1 else "单点"
                print(f"   快照 {ts[:8]}: {len(main)} 点{kind}（{main[0][0]} ~ {main[-1][0]}）")
        except Exception as e:
            print(f"   快照 {ts[:8]}: 失败（{e}）")
        time.sleep(1.0)
    return out

MONTHS = {"Jan":1,"Feb":2,"Mar":3,"Apr":4,"May":5,"Jun":6,"Jul":7,"Aug":8,"Sep":9,"Oct":10,"Nov":11,"Dec":12}

def parse_headline(html):
    """旧版页面回退：只取主读数 + As of 日期（单点）"""
    m = re.search(r"As of ([A-Z][a-z]{2}) (\d{1,2}), (\d{4})", html)
    v = re.search(r'text-\[48px\][^>]*>([\d.]+)<', html)
    if not (m and v):
        return None
    mo = MONTHS.get(m.group(1))
    if not mo:
        return None
    import datetime
    d = datetime.date(int(m.group(3)), mo, int(m.group(2))).isoformat()
    return [(d, v.group(1))]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--backfill", action="store_true", help="经 Wayback 快照回补历史")
    args = ap.parse_args()
    html = fetch()
    asof, main, cs, sub = parse(html)
    if not main:
        sys.exit("❌ 未能解析主序列（页面结构可能已变）")
    path = os.path.join(args.outdir, "SDLLMTK.csv")
    existing = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                existing[r["date"]] = r
    n_new = 0
    sources = [(None, main, cs, sub)]
    if args.backfill:
        print("⏳ Wayback 回补中…")
        sources = backfill_snapshots(parse) + sources
    for _, main_s, cs_s, sub_s in sources:
        for d, v in main_s:
            rec = existing.get(d, {"date": d})
            rec["sdllmtk"] = v
            if cs_s: rec["sdllmcs"] = dict(cs_s).get(d, rec.get("sdllmcs", ""))
            if sub_s: rec["sub_other"] = dict(sub_s).get(d, rec.get("sub_other", ""))
            existing[d] = rec
    for d, v in main:
        rec = existing.get(d, {"date": d})
        rec["sdllmtk"] = v
        if cs: rec["sdllmcs"] = dict(cs).get(d, rec.get("sdllmcs", ""))
        if sub: rec["sub_other"] = dict(sub).get(d, rec.get("sub_other", ""))
        existing[d] = rec
        n_new += 1
    dates = sorted(existing)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["date", "sdllmtk", "sdllmcs", "sub_other"])
        w.writeheader()
        for d in dates:
            w.writerow(existing[d])
    # 摘要
    vals = [(d, float(existing[d]["sdllmtk"])) for d in dates]
    last_d, last_v = vals[-1]
    wk_ago = [v for d, v in vals if (parse_iso(last_d) - parse_iso(d)).days <= 7]
    chg = (last_v / wk_ago[0] - 1) * 100 if wk_ago else float("nan")
    print(f"✅ {path}（{len(dates)} 日累积，本次刷新 {n_new} 日）")
    print(f"   SDLLMTK {last_v:.4f}（{last_d}，As of {asof}）｜7D {chg:+.1f}%")
    if cs: print(f"   SDLLMCS  {float(dict(cs)[last_d]):.4f}（同日）")
    print(f"   表格行：| 更新 | {last_d} | ${last_v:.2f}，7D {chg:+.1f}% | （含义） |")

def parse_iso(s):
    from datetime import date
    return date(*map(int, s.split("-")))

if __name__ == "__main__":
    main()
