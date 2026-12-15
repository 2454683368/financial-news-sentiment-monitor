# CHANGELOG

## 2026-12-15 · Pipeline walkthrough
- Added an eight-stage, source-linked GitHub Pages entry point generated from archived data.
- Kept the bilingual daily dashboard at `docs/daily.html`, with explicit market close dates.
- Added offline verification for counts, dates, template escaping, and missing market rows.


## 2026-03-10
- Added bilingual zh/en toggle to GitHub Pages landing page
- Fixed cross-day rendering by falling back to the latest available dataset
- Improved Chinese font rendering for charts using macOS font selection
- Added sentiment-market linkage summary and Today’s Take section
- Added historical sentiment charts and daily history persistence
- Added footer, methodology, how-it-works, data sources, and known limitations sections
- Tightened example selection to prefer finance-focused headlines
- Improved sentiment rules for obvious finance-specific mislabels such as oil-price-surge headlines
- Clarified project scope: observation dashboard rather than direct trading signal
- Documented OpenClaw scheduled automation and daily usage flow

## 2026-03-09
- Bootstrapped repository structure and end-to-end MVP pipeline
- Implemented ingestion, cleaning, sentiment analysis, market data fetching, report generation, and publishing scripts
- Initialized GitHub repository and enabled GitHub Pages
- Added initial charts, landing page, and project documentation
