import json
import os
from datetime import date
from pathlib import Path
import subprocess
import unittest

from engine.models import Prerequisite, Topic
from engine.scheduler import build_plan
from engine.serialization import plan_to_payload


class EnginePlanContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[3]
        folder = "docs/contracts/fixtures"
        files = [f"{folder}/engine-plan.{case}.{kind}.json"
                 for case in ("happy", "no-time") for kind in ("request", "response")]
        ref = os.environ.get("LEARNLOOP_CONTRACT_REF")
        cls.fixtures = []
        for file in files:
            try:
                if ref:
                    content = subprocess.check_output(
                        ["git", "show", f"{ref}:{file}"], cwd=root, stderr=subprocess.DEVNULL,
                    )
                else:
                    content = (root / file).read_text(encoding="utf-8")
            except (FileNotFoundError, subprocess.CalledProcessError) as error:
                source = f"Git ref {ref}" if ref else "the checkout"
                raise AssertionError(
                    f"Missing canonical LL-01 fixture {file} in {source}. "
                    "Before LL-01 merges, fetch the contract and set LEARNLOOP_CONTRACT_REF."
                ) from error
            cls.fixtures.append(json.loads(content))

    def compare_fixture(self, payload, expected):
        topics = [
            Topic(row["id"], row["examWeight"], row["baseMinutes"], row["mastery"], row["name"])
            for row in payload["topics"]
        ]
        edges = [
            Prerequisite(row["id"], prerequisite_id)
            for row in payload["topics"] for prerequisite_id in row["prerequisiteIds"]
        ]
        plan = build_plan(
            topics, edges, start_date=date.fromisoformat(payload["today"]),
            exam_date=date.fromisoformat(payload["examDate"]), minutes_per_day=payload["minutesPerDay"],
        )
        self.maxDiff = None
        self.assertEqual(json.loads(json.dumps(plan_to_payload(plan))), expected)

    def test_happy_path_matches_shared_fixture(self):
        self.compare_fixture(*self.fixtures[:2])

    def test_zero_budget_matches_shared_fixture(self):
        self.compare_fixture(*self.fixtures[2:])
