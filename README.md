# Market Impact Monitor

A personal, evidence-led monitoring dashboard for:

- Vanguard FTSE All-World UCITS ETF (VWCE, ISIN IE00BK5BQT80)
- ASML Holding (ASML)
- Taiwan Semiconductor Manufacturing Company (TSMC)
- Applied Materials (AMAT)

The project uses GitHub Actions for scheduled collection, GitHub Pages for an Android-installable PWA dashboard, a JSON event history committed to the repository, and optional ntfy / Telegram push delivery. An optional OpenAI-compatible API can provide structured AI assessments. Without an AI key, the app clearly labels its output as preliminary rule-based screening.

## Important reliability boundary

This is a personal research aid, not a financial data terminal. Google News RSS is used as a discovery layer, not treated as a primary source. SEC filing records link to SEC documents. Always open the original publisher/source and verify important facts. A headline keyword score is not a forecast or investment recommendation. Free-tier feeds, GitHub scheduled workflows, and AI APIs have availability/rate limits; scheduled GitHub Actions can be delayed.

## Deploy (free-tier target)

1. Create a **public** GitHub repository named `market-impact-monitor` (GitHub Pages is available for free on public repositories).
2. Upload/push the complete contents of this folder to the repository's `main` branch.
3. In repository Settings → Pages, choose **GitHub Actions** as the build/deployment source.
4. In Settings → Secrets and variables → Actions, add the secrets below.
5. In Settings → Actions → General, allow workflows to read and write repository contents (the monitor commits `web/data.json`).
6. Run Actions → **Market news monitor** → Run workflow once.
7. Wait for **Deploy dashboard to GitHub Pages** to complete. The Pages URL appears in the deployment job. Open it in Chrome on Android → menu → Add to Home screen / Install app.

### Required repository secret

- `SEC_USER_AGENT`: identify the app and provide a monitored contact email, e.g. `MarketImpactMonitor contact your-email@example.com`. SEC asks automated clients to identify themselves. Replace the example with your own contact email.

### Choose one notification service

**ntfy (simple Android push):** install the ntfy Android app, subscribe to a long, hard-to-guess private topic, and set:
- `NTFY_TOPIC`: your topic name (keep it private; anyone who knows it may be able to publish/subscribe depending on topic settings).
- `NTFY_TOKEN`: optional if using an ntfy account/access token.

**Telegram:** create a bot with BotFather, start a private chat with it, obtain your chat ID, and set:
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

Never put any token in source code or `web/data.json`.

### Optional AI assessment

Set:
- `AI_API_KEY` (repository secret)
- `AI_BASE_URL` (repository variable; defaults to `https://api.openai.com/v1`)
- `AI_MODEL` (repository variable; defaults to `gpt-4o-mini`)

Use a provider/model whose terms and free-tier limits you have checked. The code sends only candidate news items with preliminary scores of at least 35 for AI review. If the provider is unavailable, the event remains marked as rule-based preliminary screening. AI output is not treated as verified fact.

## Monitoring cadence and alerts

- The scheduled workflow runs twice per hour, approximately every 30 minutes. GitHub may delay scheduled jobs.
- `monitor/settings.json` documents intended alert preferences and cadence. Change the workflow cron in `.github/workflows/monitor.yml` to change actual cadence.
- Critical and significant notifications are sent immediately when a new event is detected, provided a notification secret is configured.
- Routine events are included in the daily digest workflow (07:00 UTC), provided a notification secret is configured.
- Alert severity defaults: Critical ≥70; Significant ≥40; Routine <40. These are screening thresholds, not calibrated financial risk probabilities.
- Existing event IDs are used to avoid repeat alerts. Event history is capped at 300 entries by default.

## Android installation

This is a Progressive Web App (PWA), not a Play Store APK. Open the published HTTPS Pages URL in Chrome on Android and choose Install app or Add to Home screen. Push alerts are delivered by ntfy or Telegram, not by browser web-push. The PWA dashboard refreshes its event feed when opened/refreshed; the backend runs independently.

## Data sources and limitations

- SEC EDGAR submissions API for ASML, TSMC and Applied Materials filings.
- Google News RSS search feeds as a discovery layer for the four holdings and semiconductor-sector themes. The displayed publisher/credibility must be checked against the original article.
- Add official company IR RSS feeds and government/regulator feeds in `monitor/config.json` as you validate their stable URLs.
- VWCE is an ETF share class; this first version monitors news discovery around the ETF and Vanguard, not a full constituents-level look-through or live NAV/price feed.

## Local test

```bash
cd monitor
python -m pip install -r requirements.txt
SEC_USER_AGENT='MarketImpactMonitor contact your-email@example.com' python monitor.py
```

The output is written to `web/data.json`.
