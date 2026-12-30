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
            "direction": "unclear",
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
        self.assertEqual(result["direction"], "negative")  # explicit export restrictions are an adverse signal
        self.assertIn("geopolitical_or_export_control", [x["category"] for x in result["matched_signals"]])

    def test_direction_classifier_detects_positive_signals_across_all_watchlist_sectors(self):
        examples = [
            ("VWCE", "Global equities rally as ETF inflows rise to a record"),
            ("ASML", "ASML secures new EUV orders as demand accelerates"),
            ("TSMC", "TSMC revenue surges and beats expectations"),
            ("AMAT", "Applied Materials wins a major semiconductor equipment contract"),
            ("NVDA", "NVIDIA data-centre demand exceeds supply"),
            ("GOOGL", "Google Cloud revenue growth accelerates"),
            ("ISRG", "da Vinci procedure growth accelerates and hospital adoption increases"),
            ("6954.T", "FANUC orders recover and operating margins improve"),
            ("AMZN", "AWS growth accelerates and customer demand strengthens"),
            ("QCOM", "Qualcomm secures new design wins"),
            ("SYM", "Symbotic wins a major warehouse automation contract"),
            ("TER", "Teradyne semiconductor test bookings surge"),
            ("005380.KS", "Hyundai vehicle deliveries rise and operating profit grows"),
            ("TSLA", "Tesla deliveries beat expectations")
        ]
        for symbol, title in examples:
            with self.subTest(symbol=symbol):
                self.assertEqual(monitor.classify_direction({"title": title})["direction"], "positive")

    def test_direction_classifier_detects_negative_signals_across_all_watchlist_sectors(self):
        examples = [
            ("VWCE", "Global equities sell off as broad-market risk aversion rises"),
            ("ASML", "ASML faces new export restrictions and order cancellations"),
            ("TSMC", "TSMC revenue falls as customers delay orders"),
            ("AMAT", "Applied Materials faces weakening equipment demand and falling orders"),
            ("NVDA", "NVIDIA customers consider alternatives amid growing competition"),
            ("GOOGL", "Google faces an antitrust ruling and regulatory restrictions"),
            ("ISRG", "Intuitive Surgical announces a product recall after a safety issue"),
            ("6954.T", "FANUC orders plunge as China demand weakens"),
            ("AMZN", "AWS customers cut spending and cloud demand slows"),
            ("QCOM", "Qualcomm handset demand weakens and licensing revenue declines"),
            ("SYM", "Symbotic faces deployment delays and customer cancellations"),
            ("TER", "Teradyne bookings fall as semiconductor test demand weakens"),
            ("005380.KS", "Hyundai announces a vehicle recall and warns of falling profits"),
            ("TSLA", "Tesla deliveries fall and operating margins deteriorate")
        ]
        for symbol, title in examples:
            with self.subTest(symbol=symbol):
                self.assertEqual(monitor.classify_direction({"title": title})["direction"], "negative")

    def test_classifier_marks_both_directions_as_mixed(self):
        event = {
            "title": "NVIDIA beats earnings estimates but customers consider alternatives",
            "summary": "Strong data-centre demand continues while export restrictions threaten sales."
        }
        result = monitor.classify_direction(event)
        self.assertEqual(result["direction"], "mixed")
        self.assertTrue(any("Positive cues:" in item for item in result["direction_basis"]))
        self.assertTrue(any("Negative cues:" in item for item in result["direction_basis"]))

    def test_classifier_handles_negated_phrases_without_false_positive(self):
        result = monitor.classify_direction({"title": "NVIDIA did not beat estimates"})
        self.assertEqual(result["direction"], "negative")
        no_change = monitor.classify_direction({"title": "TSMC did not report record revenue"})
        self.assertEqual(no_change["direction"], "unclear")

    def test_regex_classifier_catches_common_financial_headline_structures(self):
        positive_examples = [
            "SK Hynix Orders $7 Billion in ASML DUV Chip Equipment",
            "TSMC to Capture 90% of Fourth-Quarter Foundry Growth",
            "NVIDIA AI Infrastructure Demand Fuels Share Rally",
            "Key facts: Symbotic posts $133 million income, $22.3 billion backlog; support revenue up 62%",
            "Hyundai Motor stock rebounds 2.25%",
            "Teradyne Rides on Strong AI Infrastructure Demand",
            "TSMC Reportedly Eyes Up To 10% Hike In Advanced Chip Prices"
        ]
        for title in positive_examples:
            with self.subTest(title=title):
                self.assertEqual(monitor.classify_direction({"title": title})["direction"], "positive")

        negative_examples = [
            "Federal Regulators Expand Investigation Involving Tesla Door Handles",
            "Tesla stock slips below $400 amid robotaxi pause and analyst cuts",
            "U.S. Tightens Semiconductor Export Controls on China"
        ]
        for title in negative_examples:
            with self.subTest(title=title):
                self.assertEqual(monitor.classify_direction({"title": title})["direction"], "negative")

    def test_outlook_upgrade_combined_with_export_risk_is_mixed(self):
        title = "Applied Materials Lifts 2026 Outlook as AI Chip Demand Offsets China Export Curbs"
        self.assertEqual(monitor.classify_direction({"title": title})["direction"], "mixed")

    def test_mixed_financial_headline_with_revenue_record_and_share_fall(self):
        title = "Applied Materials reports record revenue and shares fall on China export threat"
        self.assertEqual(monitor.classify_direction({"title": title})["direction"], "mixed")

    def test_single_company_story_does_not_transfer_tone_to_sector_neighbours(self):
        event = {
            "title": "Tesla Wins German Approval to Acquire EMAG Machine Tool Assets",
            "symbols": ["TSLA", "ISRG", "6954.T", "SYM", "TER"]
        }
        directions = monitor.classify_symbol_directions(event, "positive")
        self.assertEqual(directions["TSLA"], "positive")
        for symbol in ("ISRG", "6954.T", "SYM", "TER"):
            self.assertEqual(directions[symbol], "unclear")

    def test_broad_semiconductor_export_policy_applies_to_relevant_chip_holdings(self):
        event = {
            "title": "U.S. Tightens Semiconductor Export Controls on China",
            "symbols": ["ASML", "TSMC", "AMAT", "NVDA", "QCOM"]
        }
        directions = monitor.classify_symbol_directions(event, "negative")
        self.assertTrue(all(value == "negative" for value in directions.values()))

    def test_classifier_keeps_neutral_or_unsubstantiated_news_unclear(self):
        result = monitor.classify_direction({
            "title": "Investors eye space as an extension of AI infrastructure bets"
        })
        self.assertEqual(result["direction"], "unclear")

    def test_reclassify_saved_events_updates_labels_and_explanations_but_preserves_scores(self):
        history = [{
            "title": "NVIDIA beats estimates but faces export restrictions",
            "summary": "Strong demand continues.",
            "direction": "uncertain",
            "impact_score": 44,
            "analysis": {"direction": "uncertain", "interpretation": ["Old note"]}
        }]
        changed = monitor.reclassify_saved_events(history)
        self.assertEqual(changed, 1)
        self.assertEqual(history[0]["direction"], "mixed")
        self.assertEqual(history[0]["impact_score"], 44)
        self.assertEqual(history[0]["analysis"]["direction"], "mixed")
        self.assertTrue(any(x.startswith("Sentiment evidence:") for x in history[0]["analysis"]["interpretation"]))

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
        self.assertEqual(result["direction"], "unclear")
        self.assertLessEqual(result["impact_score"], 20)


if __name__ == "__main__":
    unittest.main()

