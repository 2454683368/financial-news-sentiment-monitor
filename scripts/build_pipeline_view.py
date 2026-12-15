"""Render the public pipeline walkthrough from the repository's archived files."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from html import escape
import json
from math import isfinite
from pathlib import Path
from string import Template

BASE = Path(__file__).resolve().parents[1]
REPO = "https://github.com/2454683368/financial-news-sentiment-monitor"
SOURCE = {"sina_finance": "新浪财经", "cs_news": "中证网", "google_news_rss": "Google News RSS"}
LABEL = {"positive": "正面", "neutral": "中性", "negative": "负面"}


def read_json(root: Path, path: str, optional: bool = False):
    file = root / path
    if optional and not file.exists():
        return None
    return json.loads(file.read_text(encoding="utf-8"))


def market_snapshot(rows, target):
    valid = {}
    for row in rows:
        try:
            day = date.fromisoformat(row["date"][:10]).isoformat()
            close = float(row["close"])
        except (KeyError, TypeError, ValueError):
            continue
        if day <= target and isfinite(close) and close > 0:
            valid[day] = close
    days = sorted(valid)
    if not days:
        return None, None, None
    if len(days) == 1:
        return days[-1], None, None
    prev, current = days[-2:]
    return current, prev, (valid[current] / valid[prev] - 1) * 100


def load_snapshot(root, day):
    day = date.fromisoformat(day).isoformat()
    raw_path, clean_path, scored_path, market_path = (
        f"data/raw/news_{day}.json", f"data/processed/news_clean_{day}.json",
        f"data/processed/sentiment_{day}.json", f"data/processed/market_{day}.json",
    )
    raw = read_json(root, raw_path, optional=True)
    clean, scored, market = (read_json(root, p) for p in (clean_path, scored_path, market_path))
    history_rows = read_json(root, "docs/assets/history.json", optional=True) or []
    all_dates = [h["date"] for h in history_rows if isinstance(h.get("date"), str)]
    history = {h["date"]: h for h in history_rows if isinstance(h.get("date"), str) and h["date"] <= day}
    labels = Counter(row.get("sentiment_label") for row in scored["items"])
    n_raw = len(raw["items"]) if raw is not None else None
    n_clean, n_scored = len(clean["items"]), len(scored["items"])
    drops = clean.get("dropped_count")
    difference = None if n_raw is None or not isinstance(drops, int) else n_raw - n_clean - drops
    source_counts = Counter(row.get("source") or "未标来源" for row in raw["items"]) if raw else Counter()
    left, right = market_snapshot(market.get("hs300", []), day), market_snapshot(market.get("sh_index", []), day)
    examples = sorted(
        (x for x in scored["items"] if x.get("sentiment_label") in LABEL and all(isinstance(x.get(k), (float, int)) and isfinite(x[k]) for k in ("model_score", "rule_score", "hybrid_score"))),
        key=lambda x: abs(x["hybrid_score"]), reverse=True,
    )
    example = next((x for x in examples if x["sentiment_label"] == "positive" and x["rule_score"] > 0), examples[0] if examples else None)
    return dict(day=day, paths=(raw_path,clean_path,scored_path,market_path), raw=raw, clean=clean, scored=scored,
                n_raw=n_raw, n_clean=n_clean, n_scored=n_scored, drops=drops, difference=difference,
                sources=source_counts, labels=labels, markets=(left,right), history=history, latest_history=max(all_dates, default=None), example=example)


def link(path, title):
    url = path if path.startswith(("./", REPO + "/")) else f"{REPO}/blob/main/{path}"
    return f'<a href="{escape(url, quote=True)}">{escape(title)}</a>'


def panel(index, key, title, text, evidence, links, extra=""):
    return (
        f'<article class="stage" id="{key}"><header class="stage-head"><span class="stage-no">{index:02}</span>'
        f'<h3>{title}</h3></header>{extra if key == "score" else ""}<p>{text}</p>'
        f'<div class="evidence">{evidence}</div>{extra if key != "score" else ""}'
        f'<div class="stage-links">{"".join(link(p,t) for p,t in links)}</div></article>'
    )


def count(value):
    return str(value) if value is not None else "未归档"


def chart(name, title):
    path = f"./assets/{name}.png"
    return f'<figure><a href="{path}"><img src="{path}" alt="{title}" loading="lazy"></a><figcaption>{title}</figcaption></figure>'



def trend_points(history, limit=14):
    points = []
    for key, row in history.items():
        try:
            when = date.fromisoformat(key)
            value = row["sentiment_index"]
        except (TypeError, KeyError, ValueError):
            continue
        if type(value) in (int, float) and isfinite(value):
            points.append((when, float(value), bool(row.get("backfill_source"))))
    return sorted(points)[-limit:]


def sparkline(history):
    points = trend_points(history)
    if not points:
        return '<p class="terminal-empty">暂无可用历史读数</p>'
    lo, hi = min(-.10, *(v for _, v, _ in points)), max(.10, *(v for _, v, _ in points))
    pad = (hi - lo) * .08
    lo, hi = lo - pad, hi + pad
    start, end = points[0][0], points[-1][0]

    def x(day):
        return 212 if start == end else 14 + (day - start).days / (end - start).days * 396

    def y(score):
        return 104 - (score-lo) / (hi-lo) * 91

    coords = [(x(d), y(v), d, v, backfill) for d, v, backfill in points]
    segments = []
    for point in coords:
        # A visible break avoids filling in missing calendar dates.
        if not segments or (point[2] - segments[-1][-1][2]).days > 1:
            segments.append([])
        segments[-1].append(point)
    grid = []
    for score, color, dash in ((.08,"#8dabc9","3 4"),(0,"#6b829a","none"),(-.08,"#8dabc9","3 4")):
        grid.append(f'<path d="M14 {y(score):.1f}H410" stroke="{color}" stroke-dasharray="{dash}" fill="none"/>')
    bands = f'<rect x="14" y="{y(.08):.1f}" width="396" height="{y(-.08)-y(.08):.1f}" rx="3" fill="#c9ddf0" opacity=".42"/>'
    strokes = "".join(
        '<polyline points="'+" ".join(f"{px:.1f},{py:.1f}" for px,py,*_ in seg)+'" fill="none" stroke="#295f9b" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>'
        for seg in segments if len(seg) > 1
    )
    dots = "".join(
        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{4 if i == len(coords)-1 else 2.4}" fill="{"#f1f5f9" if backfill else "#2e6da5"}" stroke="#234e87" stroke-width="1.3">'
        f'<title>{when.isoformat()}：{value:+.4f}{"（回填）" if backfill else ""}</title></circle>'
        for i,(px,py,when,value,backfill) in enumerate(coords)
    )
    dates = start.isoformat() if start == end else f"{start.isoformat()} 至 {end.isoformat()}"
    summary = f'<svg viewBox="0 0 424 116" role="img" aria-labelledby="trend-title trend-desc"><title id="trend-title">最近 {len(coords)} 个有效快照的情绪趋势</title><desc id="trend-desc">{dates}。最新分数 {coords[-1][3]:+.4f}。按日历日期定位，缺日断线，浅色带标记正负 0.08，空心为回填。</desc>{bands}{"".join(grid)}{strokes}{dots}</svg>'
    return summary+f'<div class="trend-caption"><span>{dates}</span><span>{len(coords)} 个快照 · 中性带 ±0.08</span></div>'


def funnel_chart(s):
    values = [("入档标题", s["n_raw"]), ("清洗保留", s["n_clean"]), ("完成打分", s["n_scored"])]
    denominator = max((n for _,n in values if n is not None), default=0)
    rows = []
    for label, value in values:
        width = f"{100 * value / denominator:.4f}%" if denominator and value is not None else "0%"
        rows.append(f'<li><span>{label}</span><span class="track" aria-hidden="true"><i style="width:{width}"></i></span><b>{count(value)}</b></li>')
    kept = f"保留率 {100 * s['n_clean'] / s['n_raw']:.1f}% · " if s["n_raw"] and s["n_raw"] >= s["n_clean"] else ""
    return '<ol class="funnel">'+"".join(rows)+f'</ol><p class="mini-note">{kept}规则过滤 {count(s["drops"])} 条。保留率不是分类准确率。</p>'


def label_chart(labels):
    labels = [(key, cls, LABEL[key], labels[key]) for key,cls in (("positive","pos"),("neutral","neu"),("negative","neg"))]
    n = sum(v for _,_,_,v in labels)
    if not n:
        return '<p class="mini-note">该快照无有效情绪标签。</p>'
    bar = "".join(f'<i class="{cls}" style="width:{100 * v / n:.6f}%"></i>' for _,cls,_,v in labels)
    legend = "".join(f'<li><span class="{cls}" aria-hidden="true"></span>{title}<b>{v} <small>· {100 * v / n:.1f}%</small></b></li>' for _,cls,title,v in labels)
    return f'<div class="distribution" aria-hidden="true">{bar}</div><ul class="legend">{legend}</ul><p class="mini-note">以 {n} 条有标签的标题为分母。标题数量分布和日均分是不同指标。</p>'

def market_tiles(markets):
    cards = []
    for name, (session, previous, value) in zip(("沪深 300", "上证指数"), markets):
        if value is None:
            amount = "无可比收益"
            dates = f"{session} · 缺前收盘" if session else "未取得收盘数据"
            css = ""
        else:
            amount = f"{value:+.2f}%"
            dates = f"{session} 对比 {previous}"
            css = "up" if value > 0 else "down" if value < 0 else ""
        cards.append(f'<div class="market-tile"><span>{name}</span><b class="{css}">{amount}</b><small>{dates}</small></div>')
    return '<div class="market-tiles">'+"".join(cards)+'</div>'


def title_line(root, path, title):
    """Deep-link when the source JSON preserves the one-field-per-line layout."""
    needles = {json.dumps(title, ensure_ascii=False), json.dumps(title)}
    file = root / path
    if not file.is_file():
        return None
    for index, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
        prefix = '"title":'
        line = line.lstrip()
        if line.startswith(prefix) and line[len(prefix):].strip().rstrip(",") in needles:
            return f"{path}#L{index}"
    return None


def example_review(example):
    if not example:
        return '<p class="muted">本期没有可核对的单条打分记录。</p>'
    source = example.get("source") or "未标来源"
    source_text = escape(SOURCE.get(source, source))
    model, rule = example["model_score"], example["rule_score"]
    model_contribution = .4*(model-.5)
    rule_contribution = .6*(rule/3)
    total = example["hybrid_score"]
    return (
        '<section class="sample" aria-label="单条标题评分示例">'
        f'<p class="record-name">评分示例 · {source_text}</p>'
        f'<blockquote>{escape(example["title"])}</blockquote>'
        '<dl class="record-results">'
        f'<div><dt>模型贡献</dt><dd>{model_contribution:+.4f}</dd><small>原模型分 {model:.4f}</small></div>'
        f'<div><dt>规则贡献</dt><dd>{rule_contribution:+.4f}</dd><small>原规则分 {rule:+.4f}</small></div>'
        f'<div class="result"><dt>混合分</dt><dd>{total:+.4f}</dd><small>{LABEL[example["sentiment_label"]]}</small></div>'
        '</dl><p class="record-foot">示例按混合分选取，不代表整个样本。分项按存档精度计算，末位可能有舍入差。</p></section>'
    )


def render(root, snapshot):
    s = snapshot
    day = s["day"]
    raw_path, clean_path, scored_path, market_path = s["paths"]
    labels, history, example = s["labels"], s["history"], s["example"]
    score = s["scored"].get("daily_sentiment_index")
    score_text = f"{score:+.4f}" if s["n_scored"] and isinstance(score, (float, int)) and isfinite(score) else "无可用读数"
    market_dates = " / ".join(dict.fromkeys(d for d, _, _ in s["markets"] if d)) or "无可用日期"
    sources = " · ".join(f"{escape(SOURCE.get(k,k))} {v} 条" for k,v in s["sources"].most_common()) or "没有可核实的来源分布"
    diff = s["difference"]
    if diff is None:
        remainder = "其余差额未能核对"
    elif diff < 0:
        remainder = "归档计数不一致，需复核"
    else:
        remainder = f"清洗去重等差额 {diff} 条"
    dropped = s["clean"].get("dropped_examples") or []
    evidence_filter = ""
    if dropped and isinstance(dropped[0].get("title"), str):
        evidence_filter = f"<details><summary>看一条被过滤的标题</summary><p>{escape(dropped[0]['title'])}</p><p class=\"muted\">被规则命中不等于新闻质量差，仍可能误删。</p></details>"
    example_block = example_review(example)
    scored_example = title_line(root, scored_path, example["title"]) if example else None
    raw_example = title_line(root, raw_path, example["title"]) if example else None
    scored_links = [(scored_example, "核对这条打分")] if scored_example else []
    if raw_example:
        scored_links.append((raw_example, "核对原标题记录"))
    scored_links.append((scored_path, "全部标题打分"))
    image_files = [("label_distribution","正 / 中 / 负标签分布"),("topic_distribution","主题分布"),
                   ("sentiment_history","历史新闻情绪"),("sentiment_vs_hs300_history","历史情绪与沪深 300 并列展示")]
    charts = "".join(chart(n,t) for n,t in image_files if (root / "docs/assets" / (n + ".png")).is_file())
    dated_charts = s["latest_history"] == day
    charts_block = ('<details><summary>展开原始图表</summary><div class="figures">'+charts+'</div></details>') if charts and dated_charts else ""
    chart_text = "主题图按首个命中的类别计数，不含未命中；日报的主题表允许多标签。历史平滑线用近三个快照，不是三个自然日。" if charts_block else "本次离线重放不展示无法与该快照对应的图表。"
    history_dates = f"{min(history)} 至 {max(history)}" if history else "无可用日期"
    marked = sum(bool(h.get("backfill_source")) for h in history.values())
    definitions = [
        ("ingest","新闻采集","从新浪财经和中证网的公开栏目抓取标题及链接；抓取阶段先按标题去重。快照不等于各站当天发布量。",
         f"<strong>{count(s['n_raw'])} 条入档</strong> · {sources}。未入样的来源不代表已确认故障。", [(raw_path,"原始快照")] if s["raw"] is not None else [], "ingest_news.py",""),
        ("clean","规则清洗","规范空白、移除时间前缀，过滤过短标题、活动入口等噪声，再按规范化标题去重。",
         f"<strong>{s['n_clean']} 条保留</strong> · 规则过滤 {count(s['drops'])} 条 · {remainder}。",[(clean_path,"清洗产物")],"clean_news.py",evidence_filter),
        ("score","情绪打分","模型分先减 0.5，再与规则分融合：<code>0.4 × (SnowNLP − 0.5) + 0.6 × (规则分 ÷ 3)</code>。标题混合分大于 +0.08 为正面，小于 −0.08 为负面，其余为中性。",
         f"<strong>日均 {score_text}</strong> · 正 {labels['positive']} / 中 {labels['neutral']} / 负 {labels['negative']} · 共 {s['n_scored']} 条。",scored_links,"sentiment_analysis.py",example_block),
        ("market","行情对照","用 AkShare 取得沪深 300 和上证指数收盘价。最近两个可用交易日的收盘价计算涨跌，不能把它们当作采集当天的行情。",
         f"行情截至 <strong>{market_dates}</strong>，新闻快照日期为 <strong>{day}</strong>。",[(market_path,"收盘价快照")],"fetch_market_data.py",market_tiles(s["markets"])),
        ("archive","归档留痕","按快照日期写入历史，同一天重跑会替换该天记录。保留稀疏日期和回填标签，不能把记录数当作连续天数。",
         f"<strong>{len(history)} 个快照</strong> · {history_dates} · {marked} 个明确标注为回填。",[("./assets/history.json","历史 JSON")],"update_history.py",""),
        ("charts","生成图表","把统计结果生成静态图片；图表用于展示分布与历史观察，不验证预测能力。",
         chart_text,[("./assets/charts.json","图表清单")] if charts_block else [],"build_charts.py",charts_block),
        ("report","形成日报","把标题、主题、关键词与行情整理成可读摘要；先看结论，也能从工作台回到每一步的原始证据。",
         f"这份页面展示 <strong>{day}</strong> 采集快照。旧版中英日报仍可访问。",[(f"reports/{day}.md","当期归档"),("./daily.html","最新中英日报")],"build_report.py",""),
        ("publish","发布与复现","先在本地完成生成，再由可选发布命令提交和推送；Pages 从仓库发布静态产物。本页读的是归档，不实时拉取行情。",
         "<code>python scripts/run_daily.py</code> 只生成；加 <code>--publish</code> 才调用发布。",[(REPO + "/actions","部署记录")],"publish_github.py",""),
    ]
    stages = "".join(panel(i,key,title,body,evidence,[*links,(f"scripts/{script}","本步源码")],more)
        for i,(key,title,body,evidence,links,script,more) in enumerate(definitions,1))
    nav = "".join(f'<a href="#{key}"><span class="index">{i:02}</span>{title}</a>' for i,(key,title,*_) in enumerate(definitions,1))
    return Template((root/"scripts/templates/pipeline.html").read_text(encoding="utf-8")).substitute(
        repo=REPO,date=day,daily=f"{REPO}/blob/main/reports/{day}.md",market_dates=market_dates,nav=nav,stages=stages,
        headline_score=(f"<strong>{score_text}</strong><span class='score-tone'>{('偏正面' if score > .08 else '偏负面' if score < -.08 else '中性')}</span>"
            if score_text != "无可用读数" else "<strong>无读数</strong>"),
        trend=sparkline(history),funnel=funnel_chart(s),distribution=label_chart(labels))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", help="Archived snapshot date (default: latest sentiment file)")
    parser.add_argument("--output", type=Path, help="Override output path for an offline replay")
    args = parser.parse_args()
    day = args.date or max(p.stem.removeprefix("sentiment_") for p in (BASE/"data/processed").glob("sentiment_*.json"))
    output = args.output or BASE/"docs/index.html"
    html = render(BASE, load_snapshot(BASE, day))
    tmp = output.with_suffix(output.suffix + ".tmp")
    tmp.write_text(html, encoding="utf-8")
    tmp.replace(output)
    print(f"pipeline view generated: {output}")


if __name__ == "__main__":
    main()
