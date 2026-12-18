#!/usr/bin/env python3
"""Reconcile a filed-reports ledger (CSV) against verdict notifications (JSONL).

Rules (see WORKFLOW.md): exact duplicates collapse but are counted;
conflicting duplicates alert and fail; title-only verdicts are never
auto-matched; unknown report ids are flagged, not dropped. A report line
is printed only when the accounting identity holds for both inputs.
"""
import csv
import json
import sys
from collections import Counter


def reconcile(filed_path, verdicts_path):
    with open(filed_path, newline="") as f:
        filed = list(csv.DictReader(f))
    ledger = {row["report_id"]: row for row in filed}

    with open(verdicts_path) as f:
        verdict_rows = [json.loads(line) for line in f if line.strip()]

    decided = {}          # report_id -> verdict
    alerts = []
    duplicates = unknown = title_only = 0
    conflict = False

    seen = Counter()
    for row in verdict_rows:
        rid = row.get("report_id")
        verdict = row["verdict"]
        if rid is None:
            title_only += 1
            alerts.append(
                f"TITLE_ONLY '{row.get('title', '?')}' verdict '{verdict}' not auto-matched"
            )
            continue
        if rid not in ledger:
            unknown += 1
            alerts.append(f"UNKNOWN_REPORT {rid} verdict '{verdict}' not in ledger")
            continue
        seen[rid] += 1
        if rid in decided and decided[rid] != verdict:
            conflict = True
            alerts.append(
                f"CONFLICTING_VERDICT {rid} '{decided[rid]}' vs '{verdict}'"
            )
        elif rid in decided:
            duplicates += 1
        else:
            decided[rid] = verdict

    for rid, count in sorted(seen.items()):
        if count > 1 and not conflict:
            alerts.insert(
                0, f"DUPLICATE_VERDICT {rid} x{count} collapsed to one decision"
            )

    pending = sorted(set(ledger) - set(decided))
    decided_list = ", ".join(f"{rid} {decided[rid]}" for rid in sorted(decided))
    lines = [
        f"filed: {len(filed)}",
        f"decided: {len(decided)} ({decided_list})",
        f"pending: {len(pending)} ({', '.join(pending)})",
        "alerts:",
        *[f"  {a}" for a in alerts],
    ]

    ok_filed = len(decided) + len(pending) == len(filed)
    accounted = len(decided) + duplicates + unknown + title_only
    ok_verdicts = accounted == len(verdict_rows)
    lines.append(
        f"check: decided({len(decided)}) + pending({len(pending)}) == "
        f"filed({len(filed)}) {'PASS' if ok_filed else 'FAIL'}"
    )
    lines.append(
        f"check: verdict rows({len(verdict_rows)}) == matched({len(decided)}) + "
        f"duplicates({duplicates}) + unknown({unknown}) + "
        f"title_only({title_only}) {'PASS' if ok_verdicts else 'FAIL'}"
    )
    if conflict or not (ok_filed and ok_verdicts):
        lines.append("report: WITHHELD - resolve alerts first")
        return "\n".join(lines) + "\n", 1
    lines.append(
        f"report: {len(filed)} filed / {len(decided)} decided / "
        f"{len(pending)} pending / {len(alerts)} alerts"
    )
    return "\n".join(lines) + "\n", 0


if __name__ == "__main__":
    out, code = reconcile(sys.argv[1], sys.argv[2])
    sys.stdout.write(out)
    sys.exit(code)
