import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "monitor"))
import monitor


class MonitorRulesTests(unittest.TestCase):
    def test_company_ticker_uses_word_boundaries(self):
        self.assertIn("AMAT", monitor.match_investments("AMAT announced a new product"))
        self.assertNotIn("AMAT", monitor.match_investments("small materials supplier"))

    def test_semiconductor_geopolitical_event_matches_relevant_holdings(self):
        matched = monitor.match_investments("Taiwan Strait tensions threaten semiconductor supply chain")
        self.assertIn("TSMC", matched)
        self.assertIn("ASML", matched)
        self.assertIn("AMAT", matched)
        self.assertIn("NVDA", matched)
        self.assertIn("QCOM", matched)

    def test_ai_infrastructure_theme_matches_related_holdings(self):
        matched = monitor.match_investments("AI infrastructure spending and GPU demand accelerate")
        self.assertIn("NVDA", matched)
        self.assertIn("GOOGL", matched)
        self.assertIn("AMZN", matched)

    def test_robotics_theme_matches_robotics_watchlist(self):
        matched = monitor.match_investments("Warehouse automation and humanoid robot deployments increase")
        self.assertIn("SYM", matched)
        self.assertIn("6954.T", matched)
        self.assertIn("ISRG", matched)

    def test_autonomous_mobility_theme_matches_related_holdings(self):
        matched = monitor.match_investments("Robotaxi and autonomous driving technology advances")
        self.assertIn("GOOGL", matched)
        self.assertIn("TSLA", matched)
        self.assertIn("005380.KS", matched)

    def test_duplicate_syndicated_headlines_collapse_to_best_source(self):
        items = [
            {"title": "ASML announces major technology breakthrough - Reuters", "symbols": ["ASML"], "source_quality": "Aggregator", "summary": "Short"},
            {"title": "ASML announces major technology breakthrough", "symbols": ["ASML"], "source_quality": "Established media", "summary": "Longer source summary"}
        ]
        result = monitor.deduplicate_events(items)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["source_quality"], "Established media")


    def test_tracking_parameters_do_not_change_canonical_url(self):
        a = "https://example.com/story?id=12&utm_source=feed#section"
        b = "https://example.com/story?id=12"
        self.assertEqual(monitor.canonical_url(a), monitor.canonical_url(b))

    def test_near_identical_headlines_are_deduplicated(self):
        items = [
            {"title": "TSMC announces major expansion of advanced chip capacity", "symbols": ["TSMC"], "source_quality": "Aggregator", "summary": ""},
            {"title": "TSMC announces major expansion in advanced chip capacity", "symbols": ["TSMC"], "source_quality": "Established media", "summary": "Details from a stronger source."}
        ]
        result = monitor.deduplicate_events(items)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["source_quality"], "Established media")
        self.assertTrue(result[0]["summary"])

    def test_unrelated_headlines_are_not_merged(self):
        items = [
            {"title": "ASML raises annual guidance after strong orders", "symbols": ["ASML"], "source_quality": "Established media"},
            {"title": "ASML faces new export restrictions in China", "symbols": ["ASML"], "source_quality": "Established media"}
        ]
        self.assertEqual(len(monitor.deduplicate_events(items)), 2)

    def test_plain_language_alert_explains_event_and_limits(self):
        event = {
            "symbols": ["TSMC"],
            "matched_signals": [{"category": "capital_and_capacity"}],
            "direction": "uncertain",
            "source_type": "News discovery feed"
        }
        summary = monitor.plain_language_summary(event)
        self.assertIn("IN SIMPLE TERMS", summary)
        self.assertIn("TSMC", summary)
        self.assertIn("factories", summary)
        self.assertIn("automated headline-based explanation", summary)


    def test_notification_explains_direct_and_indirect_holding_exposure(self):
        direct = {
            "title": "ASML announces a new EUV system",
            "summary": "ASML Holding reports a technology milestone.",
            "symbols": ["ASML", "AMAT"],
            "source_type": "News discovery feed"
        }
        exposures = monitor.exposure_assessment(direct)
        by_symbol = {item["symbol"]: item for item in exposures}
        self.assertEqual(by_symbol["ASML"]["impact_type"], "DIRECT")
        self.assertEqual(by_symbol["AMAT"]["impact_type"], "INDIRECT")
        self.assertIn("not confirmed", by_symbol["AMAT"]["reason"])

    def test_sec_filing_is_direct_exposure(self):
        event = {"title": "Company SEC filing", "symbols": ["TSMC"], "source_type": "SEC filing"}
        self.assertEqual(monitor.exposure_assessment(event)[0]["impact_type"], "DIRECT")

    def test_primary_source_is_identified(self):
        quality, note, bonus = monitor.source_quality("sec.gov")
        self.assertEqual(quality, "Primary")
        self.assertGreater(bonus, 0)

    def test_official_domains_for_new_watchlist_are_primary(self):
        for domain in ("investor.nvidia.com", "blog.google", "investors.symbotic.com", "bostondynamics.com"):
            quality, note, bonus = monitor.source_quality(domain)
            self.assertEqual(quality, "Primary")
            self.assertGreater(bonus, 0)

    def test_export_control_news_is_significant_for_established_media(self):
        event = {
            "title": "New semiconductor export control restrictions announced",
            "summary": "New restrictions apply to advanced chipmaking equipment.",
            "url": "https://www.reuters.com/world/example",
            "publisher": "reuters.com",
            "source_type": "News discovery feed",
            "symbols": ["ASML", "AMAT"]
        }
        result = monitor.assess_event(event)
        self.assertEqual(result["severity"], "SIGNIFICANT")
        self.assertEqual(result["direction"], "uncertain")  # event category alone does not establish company-specific direction
        self.assertIn("geopolitical_or_export_control", [x["category"] for x in result["matched_signals"]])

    def test_low_information_headline_is_not_overstated(self):
        event = {
            "title": "Company shares trade higher in afternoon session",
            "summary": "Market commentary.",
            "url": "https://example.com/story",
            "publisher": "example.com",
            "source_type": "News discovery feed",
            "symbols": ["ASML"]
        }
        result = monitor.assess_event(event)
        self.assertEqual(result["severity"], "ROUTINE")
        self.assertEqual(result["direction"], "uncertain")
        self.assertLessEqual(result["impact_score"], 20)


if __name__ == "__main__":
    unittest.main()
