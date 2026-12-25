# Setup and verification checklist

- [ ] Repository is public if using GitHub Pages on the free GitHub plan.
- [ ] GitHub Pages source is set to GitHub Actions.
- [ ] Actions permissions allow repository contents read/write for the monitoring workflow.
- [ ] Repository secret SEC_USER_AGENT contains an identifying application name and monitored contact email.
- [ ] Repository secret NTFY_TOPIC is set to a long, private topic name.
- [ ] Optional NTFY_TOKEN or Telegram credentials are configured only if required.
- [ ] Run Actions → Monitor quality checks and confirm all tests pass.
- [ ] Run Actions → Market news monitor manually once.
- [ ] Check the monitor log for RSS feed errors and SEC retrieval errors.
- [ ] Check web/data.json system section for feed health, run status and warnings.
- [ ] Confirm new event history is committed and Pages deployment succeeds.
- [ ] Open the dashboard and verify event links, source-quality labels, screening rules and limitations.
- [ ] Send a notification test and confirm it reaches Android.

## Important limitations

The monitor is a free rule-based screening tool. It does not use a paid AI API, fetch complete news articles, independently fact-check claims, calculate valuation effects or forecast returns. Google News RSS is used for discovery; open original disclosures before relying on an item. VWCE is monitored through fund/index and broad-market themes, not a live constituent holdings look-through. GitHub scheduled runs and third-party notification delivery are best-effort.
