import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import gates  # noqa: E402
import store  # noqa: E402

PROFILE = store.DEFAULT_PROFILE


class GateTests(unittest.TestCase):
    def test_hackmas_is_go(self):
        text = ("Hack-mas: build a personal agent on Fly.io Sprites. Grand prize "
                "$2,500, second $1,500. Free plan, no credit card needed to start. "
                "Use any AI tools you like. Developers everywhere welcome. "
                "Submit before January 1.")
        out = gates.analyze(text, PROFILE)
        self.assertEqual(out["verdict"], "GO")
        self.assertEqual(out["prize_usd"], 2500)

    def test_wallet_scam_is_skip(self):
        text = ("Guaranteed passive income! Connect your wallet and import your "
                "wallet to claim. Deposit $50 to unlock withdrawals.")
        out = gates.analyze(text, PROFILE)
        self.assertEqual(out["verdict"], "SKIP")

    def test_entry_fee_blocks_free_only(self):
        out = gates.analyze("Win $500! Entry fee of $20 to participate.", PROFILE)
        self.assertEqual(out["verdict"], "SKIP")

    def test_up_to_prize_warns(self):
        out = gates.analyze(
            "Up to $100,000 in monthly prizes for eligible partners. "
            "Apply now for free. Follow and repost to enter.", PROFILE)
        gates_seen = {f["gate"] for f in out["findings"]}
        self.assertIn("up_to", gates_seen)
        self.assertNotEqual(out["verdict"], "GO")

    def test_deadline_parsed(self):
        out = gates.analyze("Free to enter. Deadline January 4, 2027.", PROFILE)
        self.assertEqual(out["deadline"], "2027-01-04")


if __name__ == "__main__":
    unittest.main()
