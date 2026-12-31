import os
import runpy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


class TestStaleIssues(unittest.TestCase):
    def run_bot(self, limit):
        remaining = list(range(1, 8))
        fetched = []

        def get_issues(**kwargs):
            # Each page is a fresh slice of the issues that still match.
            offset = 0
            while page := remaining[offset:offset + 2]:
                fetched.append(page)
                for number in page:
                    yield SimpleNamespace(
                        number=number,
                        pull_request=None,
                        labels=[SimpleNamespace(name='Close?'), SimpleNamespace(name='keep-open')],
                        remove_from_labels=lambda label, n=number: remaining.remove(n),
                    )
                offset += 2

        github = Mock()
        github.Github.return_value.get_repo.return_value.get_issues = get_issues
        env = {
            'GITHUB_EVENT_NAME': 'schedule',
            'GITHUB_REPOSITORY': 'example/repo',
            'GITHUB_TOKEN': 'unused',
            'STALEBOT_MAX_ISSUES': str(limit),
        }
        with patch.dict(sys.modules, {'github': github}), patch.dict(os.environ, env, clear=True):
            runpy.run_path(str(Path(__file__).with_name('stale_issues.py')))
        return remaining, fetched

    def test_unlimited_processes_every_page(self):
        remaining, _ = self.run_bot(-1)
        self.assertEqual(remaining, [])

    def test_limit_stops_on_page_boundary(self):
        remaining, fetched = self.run_bot(4)
        self.assertEqual(remaining, [5, 6, 7])
        self.assertEqual(fetched, [[1, 2], [3, 4]])

    def test_zero_limit_fetches_no_pages(self):
        remaining, fetched = self.run_bot(0)
        self.assertEqual(remaining, list(range(1, 8)))
        self.assertEqual(fetched, [])
