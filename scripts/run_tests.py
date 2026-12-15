# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Run every zero-argument test via the standard library, without pytest."""
from pathlib import Path
import hashlib
import runpy
import sys
import unittest

if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O: assertions are required.")
    root = Path(__file__).resolve().parents[1]
    sys.dont_write_bytecode = True
    names = []
    suite = unittest.TestSuite()
    for path in sorted((root / "tests").glob("test_*.py")):
        ns = runpy.run_path(str(path))
        tests = [f for k, f in ns.items() if k.startswith("test_") and callable(f)]
        if not tests:
            sys.exit("Empty test file: " + path.name)
        for f in tests:
            names.append(path.name + "/" + f.__name__)
            suite.addTest(unittest.FunctionTestCase(f, description=path.name + " / " + f.__name__))
    # Detect missing, additional or renamed tests before executing the suite.
    inventory = ("\n".join(sorted(names)) + "\n").encode("utf-8")
    expected = "5cd1c3d0d08602d7be88e833771b7fcef3ca66fd730648b02c6b8bb212e2cdbf"
    if suite.countTestCases() != 89 or hashlib.sha256(inventory).hexdigest() != expected:
        sys.exit("Unexpected test inventory")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.testsRun != 89 or result.skipped or result.expectedFailures:
        sys.exit("Incomplete test execution")
    sys.exit(0 if result.wasSuccessful() else 1)
