# Market Impact Monitor

A free, rule-based investment event monitor for:

- Vanguard FTSE All-World UCITS ETF (VWCE, ISIN IE00BK5BQT80)
- ASML Holding (ASML)
- Taiwan Semiconductor Manufacturing Company (TSMC)
- Applied Materials (AMAT)
- NVIDIA (NVDA)
- Alphabet / Google (GOOGL), including Google DeepMind and Waymo themes
- Intuitive Surgical (ISRG)
- FANUC (6954.T)
- Amazon (AMZN), including AWS and warehouse robotics themes
- Qualcomm (QCOM)
- Symbotic (SYM)
- Teradyne (TER), including Universal Robots and MiR
- Hyundai Motor (005380.KS), including Boston Dynamics themes
- Tesla (TSLA), including Optimus and autonomous mobility themes

## What it does

- Runs automatically about every 30 minutes using GitHub Actions (GitHub may delay scheduled jobs).
- Collects news discovery results from Google News RSS queries covering each company, official-domain searches, policy/regulatory topics, established financial media and semiconductor industry themes.
- Retrieves recent SEC EDGAR filing records for ASML, TSMC and Applied Materials.
- Uses transparent, inspectable keyword rules to classify event categories, source quality, direction and screening priority.
- Deduplicates repeated and lightly rewritten headlines, strips common tracking parameters when comparing source URLs, and prefers higher-quality source records while retaining the fullest summary.
- Displays the requested global-equity research scorecard (20/20/20/15/15/10) and an explicit evidence gate for any future stock ranking.
- Stores event history in web/data.json (a JSON file committed to this repository; not a separate database).
- Sends Critical and Significant alerts to ntfy and/or Telegram; routine items go to the daily digest.
- Publishes a mobile-friendly Progressive Web App through GitHub Pages.

## Cost

The application uses no paid AI API and does not require an AI key. It collects public RSS discovery results and SEC filing metadata; it does not fetch or independently verify every full article. GitHub Actions, GitHub Pages and ntfy have free usage options subject to their current plan limits and policies. There is no guarantee that third-party free tiers or scheduled job availability will remain unchanged.

## Global equity research mandate

The dashboard now includes the institutional comparison framework requested: financial quality (20%), growth (20%), valuation (20%), competitive advantage (15%), risk (15%), and macro/industry positioning (10%). These are research weights, not live company scores. The system deliberately does not nominate a global winner, publish price targets, estimate expected returns, or run a DCF without current, dated financial statements, market prices, share counts, debt/cash, cash-flow forecasts and defensible discount-rate assumptions. It would be misleading to manufacture those inputs from headlines.

The current free/no-API edition is an event-monitoring system for the 14 investments listed above, with additional industry-level AI, robotics, autonomous-mobility and semiconductor searches. It is not a comprehensive global equity screener. Expanding it into a defensible global stock-selection platform requires structured, regularly refreshed financial and valuation data across exchanges, plus primary-source verification and analyst review. No AI API is used.

## Reliability boundaries — read this

This is a screening and research aid, not an investment adviser, financial terminal, price forecast or buy/sell signal.

- Google News RSS is a discovery layer. It is not the original publisher and can omit, delay, duplicate or misattribute information.
- SEC filing metadata is a primary-source record, but a filing form alone does not tell you whether the disclosure is good or bad.
- Publisher quality is a coarse domain classification, not a fact-check.
- Impact scores prioritise manual review. They are not probabilities, expected returns, global equity research scores or calibrated estimates of share-price impact.
- Direction is inferred from explicit headline/summary phrases; neutral or ambiguous items remain uncertain.
- The system does not fetch full article text, verify every claim, calculate valuation effects or compare information with market expectations.
- VWCE coverage includes ETF/index/provider and broad global-market themes. It does not yet download the current official ETF holdings file and perform constituent-level look-through. A broad market event may be relevant to VWCE without being directly attributable to the fund.
- SEC monitoring covers the US filing records listed in monitor/config.json (including NVIDIA, Alphabet, Intuitive Surgical, Amazon, Qualcomm, Symbotic, Teradyne and Tesla, alongside the existing ASML, TSMC and Applied Materials records). FANUC and Hyundai are monitored through news and official-domain RSS discovery, not this SEC feed. Coverage is not complete for every exchange, regulator or filing jurisdiction.
- Scheduled GitHub workflows may be delayed or temporarily unavailable. Notifications are best-effort, not guaranteed emergency alerts.

Always open the collected source, verify the original disclosure and assess whether the information is new and already reflected in market prices.

## Screening methodology

Each newly detected event is assessed using:

1. Exposure match: exact company / fund / sector terms associate the item with one or more monitored holdings. Ticker matching uses word boundaries to reduce accidental matches.
2. Event categories: explicit phrases identify geopolitical/export-control, operational disruption, earnings/guidance, capital/capacity, demand/orders, legal/regulatory, technology and fund/index events.
3. Source-quality bonus: official company/regulator domains receive the highest source bonus; established financial media and specialist industry media receive smaller bonuses; unknown and aggregator domains receive no bonus.
4. Impact score: a deterministic prioritisation heuristic based on the strongest matched category, source-quality bonus and multiple-category corroboration.
5. Direction: positive, negative, mixed or uncertain based on explicit phrases. This is not a forecast.
6. Evidence confidence: a coarse measure of source category and collected description completeness, not a probability that the event will move a stock.

Default severity thresholds:
- Critical: score ≥78
- Significant: score ≥52
- Routine: score <52

These thresholds are configurable in monitor/settings.json. Significant notifications are capped per run to avoid notification bursts; all collected items remain in dashboard history. Critical alerts are not subject to that cap.

## Setup and operations

1. Use a public repository if you want GitHub Pages on the free GitHub plan.
2. In Settings → Pages, select GitHub Actions as the deployment source.
3. In Settings → Actions → General, allow workflows to read and write repository contents (the monitor commits web/data.json).
4. Add repository secret SEC_USER_AGENT with a real contact email, e.g. MarketImpactMonitor contact you@example.com.
5. Add NTFY_TOPIC for Android ntfy delivery. Use a long, hard-to-guess topic and do not publish it. NTFY_TOKEN is optional if your ntfy setup requires authentication.
6. Optionally add Telegram secrets TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.
7. Run Actions → Market news monitor → Run workflow once.
8. Check Actions → Monitor quality checks and ensure the tests pass.
9. Check web/data.json for system.last_run_status, feed health and collection warnings.
10. Open the GitHub Pages URL. On Android Chrome, use the browser menu → Install app / Add to Home screen.

### Secrets

- SEC_USER_AGENT: required for SEC access etiquette; include a monitored contact email.
- NTFY_TOPIC: optional notification topic.
- NTFY_TOKEN: optional ntfy access token.
- TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID: optional Telegram delivery.

Never put secrets in source files, commits, screenshots or web/data.json.

## Schedule

- Monitor: cron 7,37 * * * * (roughly every 30 minutes).
- Routine digest: cron 0 7 * * * (07:00 UTC).
- Change the cron expressions in .github/workflows/monitor.yml and .github/workflows/daily-digest.yml to change cadence.

## Android and notifications

The dashboard is a Progressive Web App, not a native APK. Open its HTTPS GitHub Pages URL in Chrome on Android and choose Install app / Add to Home screen. Push alerts are delivered by ntfy or Telegram, not browser web-push. Dashboard notification controls are stored locally on the current device; actual server-side alert settings live in monitor/settings.json.

## Local test

Run: python -m pip install -r monitor/requirements.txt
Then: SEC_USER_AGENT='MarketImpactMonitor contact you@example.com' python monitor/monitor.py
Then: python -m unittest discover -s tests -v

The monitor writes web/data.json. The test suite checks matching, source classification and basic scoring behavior.
