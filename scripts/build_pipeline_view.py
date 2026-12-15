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
    return f'<a href="{escape(url, quote=True)}">{escape(title)} ↗</a>'


def metric(label, value):
    return f'<div class="metric"><span>{escape(label)}</span><b>{escape(str(value))}</b></div>'


def panel(index, key, title, text, evidence, links, extra=""):
    return (
        f'<article class="stage" id="{key}"><header class="stage-head"><span class="stage-no">{index:02}</span>'
        f'<h3>{title}</h3></header><p>{text}</p><div class="evidence">{evidence}</div>{extra}'
        f'<div class="stage-links">{"".join(link(p,t) for p,t in links)}</div></article>'
    )


def count(value):
    return str(value) if value is not None else "未归档"


def market_line(name, record):
    day, prev, ret = record
    if day is None:
        return f"{name}：无可用收盘数据"
    if ret is None:
        return f"{name}：{day} 有收盘记录，但前一交易日缺失，无法计算涨跌"
    return f"{name} <strong>{ret:+.2f}%</strong>（{day} 对比 {prev} 收盘）"


def chart(name, title):
    path = f"./assets/{name}.png"
    return f'<figure><a href="{path}"><img src="{path}" alt="{title}" loading="lazy"></a><figcaption>{title}</figcaption></figure>'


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
    example_block = ""
    if example:
        example_block = (
            "<details open><summary>标题拆分示例</summary>"
            f"<p>{escape(example['title'])}</p><p class=\"muted\">SnowNLP {example['model_score']:.4f} · "
            f"规则分 {example['rule_score']:+.4f} · 混合分 <strong>{example['hybrid_score']:+.4f}</strong>"
            f" · {LABEL[example['sentiment_label']]}</p></details>"
        )
    image_files = [("label_distribution","正 / 中 / 负标签分布"),("topic_distribution","主题分布"),
                   ("sentiment_history","历史新闻情绪"),("sentiment_vs_hs300_history","历史情绪与沪深 300 并列展示")]
    charts = "".join(chart(n,t) for n,t in image_files if (root / "docs/assets" / (n + ".png")).is_file())
    dated_charts = s["latest_history"] == day
    charts_block = ("<div class=\"figures\">"+charts+"</div>") if charts and dated_charts else ""
    chart_text = "主题图按首个命中的类别计数，不含未命中；日报的主题表允许多标签。历史平滑线用近三个快照，不是三个自然日。" if charts_block else "本次离线重放不展示无法与该快照对应的图表。"
    history_dates = f"{min(history)} 至 {max(history)}" if history else "无可用日期"
    marked = sum(bool(h.get("backfill_source")) for h in history.values())
    definitions = [
        ("ingest","新闻采集","从新浪财经和中证网的公开栏目抓取标题及链接；抓取阶段先按标题去重。快照不等于各站当天发布量。",
         f"<strong>{count(s['n_raw'])} 条入档</strong> · {sources}。未入样的来源不代表已确认故障。", [(raw_path,"原始快照")] if s["raw"] is not None else [], "ingest_news.py",""),
        ("clean","规则清洗","规范空白、移除时间前缀，过滤过短标题、活动入口等噪声，再按规范化标题去重。",
         f"<strong>{s['n_clean']} 条保留</strong> · 规则过滤 {count(s['drops'])} 条 · {remainder}。",[(clean_path,"清洗产物")],"clean_news.py",evidence_filter),
        ("score","情绪打分","模型分先减 0.5，再与规则分融合：<code>0.4 × (SnowNLP − 0.5) + 0.6 × (规则分 ÷ 3)</code>。标题混合分大于 +0.08 为正面，小于 −0.08 为负面，其余为中性。",
         f"<strong>日均 {score_text}</strong> · 正 {labels['positive']} / 中 {labels['neutral']} / 负 {labels['negative']} · 共 {s['n_scored']} 条。",[(scored_path,"逐条打分")],"sentiment_analysis.py",example_block),
        ("market","行情对照","用 AkShare 取得沪深 300 和上证指数收盘价。最近两个可用交易日的收盘价计算涨跌，不能把它们当作采集当天的行情。",
         "<br>".join(market_line(n,r) for n,r in zip(("沪深 300","上证指数"),s["markets"])),[(market_path,"收盘价快照")],"fetch_market_data.py",""),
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
    nav = "".join(f'<a href="#{key}">{i:02} {title}</a>' for i,(key,title,*_) in enumerate(definitions,1))
    metrics = "".join(metric(k,v) for k,v in (("清洗后标题",s["n_clean"]),("新闻情绪日均分",score_text),("历史快照",len(history)),("行情截至",market_dates)))
    return Template((root/"scripts/templates/pipeline.html").read_text(encoding="utf-8")).substitute(
        repo=REPO,date=day,daily=f"{REPO}/blob/main/reports/{day}.md",metrics=metrics,nav=nav,stages=stages)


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
