#!/usr/bin/env python3
"""fetch_ttsi.py — TrakToken TTSI（SDLLMTK 的开源复现指数，CC BY 4.0）

数据源：https://www.traktoken.com/spend-index（Next.js RSC 流内嵌全量日频序列，2025-12-01 起）
字段：all=全市场用量加权价格(USD/M) index=指数点 frontier=闭源前沿 open=开源权重
      premium=前沿溢价(倍) cpi=CPI-per-IQ flags 含 price_extrapolated=早期价格外推
口径提醒：TTSI 是独立复现（篮子与 Silicon Data 官方不同，绝对水平有差异）——趋势拐点一致，绝对值勿混用。
用法：python3 fetch_ttsi.py --outdir <项目>/data/market_data
"""
import argparse, csv, os, re, subprocess, time

URL = "https://www.traktoken.com/spend-index"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"

def curl(url, timeout=40, retries=3):
    for _ in range(retries):
        r = subprocess.run(["curl", "-sL", "--compressed", "--max-time", str(timeout), "-A", UA, url],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout:
            return r.stdout
        time.sleep(2)
    return ""

def reassemble_rsc(html):
    """Next.js App Router 的 RSC 流被切成多个 self.__next_f.push([1,"片段"])——按序拼接并反转义"""
    frags = re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]', html)
    def unesc(x):
        return x[1:-1].replace('\\"', '"').replace("\\\\", "\\").replace("\\n", "\n")
    return "".join(unesc(f) for f in frags)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default=".")
    args = ap.parse_args()
    html = curl(URL)
    if not html:
        raise SystemExit("抓取失败")
    payload = reassemble_rsc(html)
    i = payload.find('"series":[')
    if i < 0:
        raise SystemExit("序列未找到（页面结构可能已变）")
    seg = payload[i:]  # 不懒惰截断（flags 内层 ] 会截断），点正则自锚定
    pts = re.findall(
        r'\{"date":"([\d-]+)","p":([\d.]+),"pm":[\d.]+,"i":([\d.]+),"im":[\d.]+,'
        r'"f":([\d.]+),"fm":[\d.]+,"o":([\d.]+),"om":[\d.]+,"premium":([\d.]+),"cpi":([\d.]+)'
        r'(?:,"flags":\[([^\]]*)\])?\}', seg)
    if not pts:
        raise SystemExit("点解析为 0")
    path = os.path.join(args.outdir, "TTSI.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "all", "index", "frontier", "open", "premium", "cpi", "flags"])
        for d, p_, i_, f_, o_, pr, cpi, fl in pts:
            w.writerow([d, p_, i_, f_, o_, pr, cpi, (fl or "").strip('"')])
    print(f"✅ {path}（{len(pts)} 日，{pts[0][0]} ~ {pts[-1][0]}）")
    L = pts[-1]
    print(f"   最新 {L[0]}: 全市场 ${L[1]}/M · 闭源 ${L[3]} · 开源 ${L[4]} · 溢价 {L[5]}x")

if __name__ == "__main__":
    main()
