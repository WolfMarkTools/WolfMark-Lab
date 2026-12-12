import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from context_budget import inventory, recommend, RetryBudget

SERVERS = [
    {"name": "github", "tools": [
        {"name": "create_issue", "description": "Open a GitHub issue in a repository", "parameters": {"title": "string"}},
        {"name": "list_prs", "description": "List pull requests", "parameters": {}}]},
    {"name": "salesforce", "tools": [
        {"name": "query_accounts", "description": "SOQL query for CRM accounts and opportunities", "parameters": {"soql": "string"}}]},
]

class TestContextBudget(unittest.TestCase):
    def test_inventory_estimates(self):
        inv = inventory(SERVERS)
        self.assertEqual(inv["total_tools"], 3); self.assertGreater(inv["total_est_tokens"], 0)

    def test_recommendation_picks_relevant_and_flags_irrelevant(self):
        r = recommend("create a github issue about the login bug", SERVERS, budget_tokens=100000)
        names = [t["tool"] for t in r["selected"]]
        self.assertIn("create_issue", names)
        self.assertIn("query_accounts", r["irrelevant_tools"])
        self.assertEqual(r["mode"], "advisory")

    def test_budget_excludes_overflow(self):
        r = recommend("create github issue list pull requests query accounts opportunities",
                      SERVERS, budget_tokens=10)
        self.assertLessEqual(r["est_tokens_selected"], 10)

    def test_retry_budget_terminates(self):
        b = RetryBudget(max_attempts=2)
        b.record_failure("lint failed", 100); self.assertTrue(b.allow_retry())
        b.record_failure("lint failed again", 100)
        self.assertFalse(b.allow_retry()); self.assertIn("attempt", b.stop_reason())
        self.assertEqual(len(b.history), 2)

if __name__ == "__main__": unittest.main()
