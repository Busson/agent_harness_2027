"""显示 strands-evals run 报告中失败的案例及其原因。

    python view_report.py output_data/report_C.json
"""

import json
import sys

report = json.load(open(sys.argv[1], encoding="utf-8"))
print(f"总体得分：{report['overall_score']:.2f}")
for case, note, passed_check, reason in zip(report["cases"], report["scores"],
                                      report["test_passes"], report["reasons"]):
    if not passed_check:
        print(f"\n[{case['evaluator']}] {case['name']} 得分={note}")
        print(f"  轨迹：{case['actual_trajectory']}")
        print(f"  响应：{case['actual_output'][:300]}")
        print(f"  原因：{str(reason)[:400]}")
