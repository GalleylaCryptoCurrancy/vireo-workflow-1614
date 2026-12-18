#!/usr/bin/env python3
"""Pass/fail check for the triage-verdict reconciliation sample."""
import json
import os
import tempfile

from reconcile import reconcile

HERE = os.path.dirname(os.path.abspath(__file__))
FILED = os.path.join(HERE, "sample", "filed.csv")
VERDICTS = os.path.join(HERE, "sample", "verdicts.jsonl")
EXPECTED = open(os.path.join(HERE, "sample", "expected.txt")).read()

passed = failed = 0


def expect(name, cond):
    global passed, failed
    print(("PASS " if cond else "FAIL ") + name)
    passed, failed = passed + bool(cond), failed + (not cond)


def with_verdicts(rows):
    fd, path = tempfile.mkstemp(suffix=".jsonl")
    with os.fdopen(fd, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return path


rows = [json.loads(l) for l in open(VERDICTS) if l.strip()]

out, code = reconcile(FILED, VERDICTS)
expect("sample output equals expected.txt byte for byte", out == EXPECTED and code == 0)

# Sensitivity: dropping one verdict must change the report (check can fail).
out2, _ = reconcile(FILED, with_verdicts([r for r in rows if r.get("report_id") != "R-04"]))
expect("dropping R-04 verdict -> 2 decided / 3 pending",
       "report: 5 filed / 2 decided / 3 pending" in out2)

# Conflicting duplicate must alert and withhold the report, exit 1.
out3, code3 = reconcile(FILED, with_verdicts(rows + [{"report_id": "R-02", "verdict": "accepted"}]))
expect("conflicting verdict -> CONFLICTING_VERDICT alert, exit 1, report withheld",
       code3 == 1 and "CONFLICTING_VERDICT R-02" in out3 and "WITHHELD" in out3)

print(f"{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
