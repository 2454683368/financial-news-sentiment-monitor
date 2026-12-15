# 财经新闻情绪监测

把公开财经新闻标题变成一份可追溯的日报：从哪里抓到标题、哪些被过滤、分数怎样算，以及如何与你看到的指数行情一起读。

**[打开八步流程工作台](https://2454683368.github.io/financial-news-sentiment-monitor/)** · [中英双语日报](https://2454683368.github.io/financial-news-sentiment-monitor/daily.html) · [最新 Markdown 日报](docs/latest.md)

## 从标题到发布

| 环节 | 看什么 |
| --- | --- |
| [01 新闻采集](scripts/ingest_news.py) | 新浪财经、中证网的公开栏目；查看快照中的标题、链接与实际入样来源 |
| [02 规则清洗](scripts/clean_news.py) | 规范化、去重、过滤，并核对保留数与规则剔除样例 |
| [03 情绪打分](scripts/sentiment_analysis.py) | 用 SnowNLP 和财经词规则做混合分，逐条查看模型分、规则分、混合分与标签 |
| [04 行情对照](scripts/fetch_market_data.py) | 沪深 300 与上证指数最近可得的两个交易日收盘价，区分新闻日期和行情日期 |
| [05 历史归档](scripts/update_history.py) | [快照历史](docs/assets/history.json)按日期更新，标注可辨识的回填 |
| [06 生成图表](scripts/build_charts.py) | 正中负标签、主题分布、历史情绪与指数对照 |
| [07 形成日报](scripts/build_report.py) | 主题、关键词、标题样例与双语摘要 |
| [08 发布页面](scripts/publish_github.py) | [流程页生成器](scripts/build_pipeline_view.py)从归档渲染 HTML；显式启用发布才提交并推送 |

## 用已保存的数据离线复现

在仓库根目录运行：

```bash
python scripts/build_pipeline_view.py --date 2026-12-15 --output /tmp/pipeline-2026-12-15.html
python -m unittest discover -s tests -v
```

重放直接读归档的 JSON，不请求新闻或行情、不提交、不推送。若要本地浏览图表，把生成页放在 `docs/` 下；不带 `--output` 会生成正式工作台。中英日报用 `python scripts/build_report.py --date 2026-12-15` 重建；此命令会更新本地的日报产物。

实时执行需先安装 `requirements.txt` 中的依赖，然后运行 `python scripts/run_daily.py`。只在确实需要发布且已检查 Git 工作区时加 `--publish`。

## 如何解读

- 样本是有限来源的**标题**，不是全文或全市场舆情；筛选和分词规则会误判。
- 历史快照不保证连续，含回填；历史平滑是近 3 个快照，不等同于近 3 个自然日。
- 新闻日期是采集日期；行情标注实际收盘日期。并列展示用于描述，不代表预测能力、因果或投资建议。

[项目状态](docs/STATUS.md) · [更新记录](CHANGELOG.md)
