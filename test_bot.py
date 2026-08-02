import tempfile
import unittest
from pathlib import Path

from bot import SkillStore, scan_solidity, format_scan_results


class TestSkillStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "skills.json"
        self.store = SkillStore(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_and_list(self):
        self.assertTrue(self.store.add(1, "Python"))
        self.assertTrue(self.store.add(1, "Docker"))
        self.assertEqual(self.store.list(1), ["Python", "Docker"])

    def test_add_duplicate(self):
        self.assertTrue(self.store.add(1, "Python"))
        self.assertFalse(self.store.add(1, "Python"))
        self.assertEqual(self.store.list(1), ["Python"])

    def test_remove(self):
        self.store.add(1, "Python")
        self.assertTrue(self.store.remove(1, "Python"))
        self.assertEqual(self.store.list(1), [])

    def test_remove_missing(self):
        self.assertFalse(self.store.remove(1, "Nope"))

    def test_users_are_isolated(self):
        self.store.add(1, "Python")
        self.store.add(2, "Go")
        self.assertEqual(self.store.list(1), ["Python"])
        self.assertEqual(self.store.list(2), ["Go"])

    def test_persistence(self):
        self.store.add(1, "Python")
        # Reload from disk
        store2 = SkillStore(self.path)
        self.assertEqual(store2.list(1), ["Python"])


class TestSolidityScanner(unittest.TestCase):
    def test_no_findings_for_clean_code(self):
        clean_code = """
        pragma solidity 0.8.20;
        contract Safe {
            uint256 public value;
            function set(uint256 _value) external {
                value = _value;
            }
        }
        """
        findings = scan_solidity(clean_code)
        self.assertEqual(findings, [])

    def test_detects_reentrancy(self):
        vulnerable_code = """
        function withdraw(uint256 amount) public {
            msg.sender.call{value: amount}("");
        }
        """
        findings = scan_solidity(vulnerable_code)
        names = [f["name"] for f in findings]
        self.assertIn("Reentrancy", names)
        self.assertIn("Unchecked External Call", names)

    def test_detects_tx_origin(self):
        code = """
        function transfer(address to, uint256 amount) public {
            require(tx.origin == owner);
        }
        """
        findings = scan_solidity(code)
        names = [f["name"] for f in findings]
        self.assertIn("tx.origin Authentication", names)

    def test_detects_delegatecall(self):
        code = """
        function execute(address target, bytes memory data) public {
            target.delegatecall(data);
        }
        """
        findings = scan_solidity(code)
        names = [f["name"] for f in findings]
        self.assertIn("Delegatecall", names)

    def test_detects_selfdestruct(self):
        code = """
        function kill() public {
            selfdestruct(payable(owner));
        }
        """
        findings = scan_solidity(code)
        names = [f["name"] for f in findings]
        self.assertIn("Selfdestruct", names)

    def test_detects_floating_pragma(self):
        code = """
        pragma solidity ^0.8.0;
        contract Test {}
        """
        findings = scan_solidity(code)
        names = [f["name"] for f in findings]
        self.assertIn("Floating Pragma", names)

    def test_detects_hardcoded_address(self):
        code = """
        contract Test {
            address constant ROUTER = 0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D;
        }
        """
        findings = scan_solidity(code)
        names = [f["name"] for f in findings]
        self.assertIn("Hardcoded Address", names)

    def test_detects_timestamp_dependence(self):
        code = """
        function isExpired() public view returns (bool) {
            return block.timestamp > deadline;
        }
        """
        findings = scan_solidity(code)
        names = [f["name"] for f in findings]
        self.assertIn("Timestamp Dependence", names)

    def test_severity_levels(self):
        code = """
        function withdraw(uint256 amount) public {
            msg.sender.call{value: amount}("");
        }
        """
        findings = scan_solidity(code)
        severities = [f["severity"] for f in findings]
        self.assertIn("HIGH", severities)

    def test_format_scan_results_no_findings(self):
        result = format_scan_results([])
        self.assertIn("No common vulnerability patterns", result)

    def test_format_scan_results_with_findings(self):
        findings = [{
            "name": "Reentrancy",
            "severity": "HIGH",
            "count": 1,
            "description": "Test description",
            "suggestion": "Test suggestion",
        }]
        result = format_scan_results(findings)
        self.assertIn("Reentrancy", result)
        self.assertIn("HIGH", result)
        self.assertIn("Test description", result)
        self.assertIn("Test suggestion", result)


if __name__ == "__main__":
    unittest.main()