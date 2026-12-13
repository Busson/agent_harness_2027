"""Shows, from a strands-evals run report, the cases that failed and the reason.

    python view_report.py output_data/report_C.json
"""

import json
import sys

report = json.load(open(sys.argv[1], encoding="utf-8"))
print(f"overall score: {report['overall_score']:.2f}")
for case, note, passed_check, reason in zip(report["cases"], report["scores"],
                                      report["test_passes"], report["reasons"]):
    if not passed_check:
        print(f"\n[{case['evaluator']}] {case['name']} score={note}")
        print(f"  trajectory: {case['actual_trajectory']}")
        print(f"  response: {case['actual_output'][:300]}")
        print(f"  reason: {str(reason)[:400]}")
