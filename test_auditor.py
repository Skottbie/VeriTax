#!/usr/bin/env python3
"""Test suite for AuditorClaw — ≥5 test cases (AC-P5-9)."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "skills" / "auditor-claw"))

from merkle_utils import sha256, build_merkle_tree, get_proof, verify_proof
from ipfs_utils import upload_json_to_ipfs


class TestMerkleTree(unittest.TestCase):
    """Test 1: Merkle tree construction and verification."""

    def test_two_leaves(self):
        leaves = [sha256("scan"), sha256("compliance")]
        tree = build_merkle_tree(leaves)
        self.assertEqual(len(tree["layers"]), 2)  # leaves + root
        self.assertEqual(len(tree["root"]), 64)  # SHA256 hex

    def test_three_leaves(self):
        leaves = [sha256("scan"), sha256("compliance"), sha256("optimizer")]
        tree = build_merkle_tree(leaves)
        self.assertEqual(len(tree["layers"]), 3)  # leaves + mid + root

    def test_reproducibility(self):
        """AC-2: Same inputs produce same root."""
        leaves = [sha256("a"), sha256("b")]
        r1 = build_merkle_tree(leaves)["root"]
        r2 = build_merkle_tree(leaves)["root"]
        self.assertEqual(r1, r2)

    def test_single_leaf_error(self):
        with self.assertRaises(ValueError):
            build_merkle_tree([sha256("one")])


class TestMerkleProof(unittest.TestCase):
    """Test 2: Merkle proof generation and verification (AC-3)."""

    def test_valid_proof(self):
        leaves = [sha256("x"), sha256("y"), sha256("z")]
        tree = build_merkle_tree(leaves)
        for i in range(len(leaves)):
            proof = get_proof(tree, i)
            self.assertTrue(verify_proof(proof, leaves[i], tree["root"]))

    def test_invalid_proof(self):
        leaves = [sha256("x"), sha256("y")]
        tree = build_merkle_tree(leaves)
        proof = get_proof(tree, 0)
        self.assertFalse(verify_proof(proof, sha256("fake"), tree["root"]))


class TestIPFSUpload(unittest.TestCase):
    """Test 3: IPFS upload mock fallback (AC-5)."""

    def test_mock_cid(self):
        result = upload_json_to_ipfs({"test": True})
        self.assertTrue(result["is_mock"])
        self.assertTrue(result["cid"].startswith("Qm"))
        self.assertIn("PINATA_JWT", result["note"])

    def test_mock_cid_reproducible(self):
        r1 = upload_json_to_ipfs({"a": 1})
        r2 = upload_json_to_ipfs({"a": 1})
        self.assertEqual(r1["cid"], r2["cid"])


class TestTEEAttestation(unittest.TestCase):
    """Test 4: TEE attestation (AC-4)."""

    def test_report_data_is_hash_of_root(self):
        """report_data should equal SHA256(merkle_root)."""
        from auditor import _generate_tee_attestation
        import hashlib
        root = "abc123"
        tee = _generate_tee_attestation(root)
        expected = hashlib.sha256(root.encode()).hexdigest()
        self.assertEqual(tee["report_data"], expected)
        self.assertIn(tee["type"], ["intel_tdx", "mock_tdx"])


class TestCLIPipeline(unittest.TestCase):
    """Test 5: CLI end-to-end (AC-1, AC-6, AC-7, AC-8)."""

    def _run_auditor(self, *args):
        cmd = [sys.executable, "skills/auditor-claw/auditor.py", *args]
        return subprocess.run(cmd, capture_output=True, text=True, cwd=str(Path(__file__).parent))

    def test_two_step_json(self):
        r = self._run_auditor("--scan-hash", "aaa", "--compliance-hash", "bbb", "--json")
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertIn("merkle_root", out)
        self.assertIn("tee_attestation", out)
        self.assertIn("ipfs", out)
        self.assertEqual(len(out["steps"]), 2)

    def test_three_step_json(self):
        r = self._run_auditor("--scan-hash", "aaa", "--compliance-hash", "bbb", "--optimizer-hash", "ccc", "--json")
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertEqual(len(out["steps"]), 3)
        self.assertIn("optimizer", out["steps"])

    def test_missing_required_arg(self):
        r = self._run_auditor("--scan-hash", "aaa")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
