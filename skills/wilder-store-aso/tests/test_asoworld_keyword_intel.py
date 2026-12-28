#!/usr/bin/env python3
"""Unit tests for `asoworld_keyword_intel.py` (offline, zero network calls)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import asoworld_keyword_intel as aki


class TestAsoWorldKeywordIntel(unittest.TestCase):
    def test_token_resolution_priority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_tok = Path(tmp) / ".asoworld.token"
            user_tok = Path(tmp) / "user.token"
            skill_tok.write_text("# comment\nskill_jwt_123\n", encoding="utf-8")
            user_tok.write_text("user_jwt_456\n", encoding="utf-8")

            with mock.patch.object(aki, "SKILL_TOKEN_FILE", skill_tok), \
                 mock.patch.object(aki, "USER_TOKEN_FILE", user_tok):
                # 1. Env var wins
                with mock.patch.dict(os.environ, {"ASOWORLD_TOKEN": "env_jwt_000"}):
                    self.assertEqual(aki.resolve_asoworld_token(config_token="cfg_jwt"), "env_jwt_000")
                # 2. Config token beats file
                with mock.patch.dict(os.environ, {}, clear=True):
                    self.assertEqual(aki.resolve_asoworld_token(config_token="cfg_jwt"), "cfg_jwt")
                    # 3. Skill token file beats user token file
                    self.assertEqual(aki.resolve_asoworld_token(), "skill_jwt_123")
                    # 4. Falls back to user token file if skill token absent
                    skill_tok.unlink()
                    self.assertEqual(aki.resolve_asoworld_token(), "user_jwt_456")

    def test_aggregate_competitor_gaps_filters_brands_and_ranks_shared(self) -> None:
        comp_recs = {
            "com.comp.one": [
                {"keyword": "delete apps", "hot": 47, "rank": 1},
                {"keyword": "uninstaller app", "hot": 42, "rank": 2},
                {"keyword": "revo uninstaller", "hot": 48, "rank": 1},
                {"keyword": "noise word", "hot": 5, "rank": 80},
            ],
            "com.comp.two": [
                {"keyword": "delete apps", "hot": 47, "rank": 2},
                {"keyword": "uninstaller app", "hot": 42, "rank": 4},
                {"keyword": "remove app", "hot": 42, "rank": 3},
            ],
        }
        res = aki.aggregate_competitor_gaps(
            comp_recs,
            copy_text="Uninstaller: Batch Delete Apps cleanly.",
            brand_blocklist={"revo"},
            max_rank=20,
        )
        covered_kws = [x["keyword"] for x in res["covered"]]
        missing_kws = [x["keyword"] for x in res["missing"]]

        self.assertIn("delete apps", covered_kws)
        self.assertEqual(missing_kws[0], "uninstaller app")
        self.assertIn("remove app", missing_kws)
        self.assertNotIn("revo uninstaller", missing_kws)
        self.assertNotIn("noise word", missing_kws)


if __name__ == "__main__":
    unittest.main()
