"""对已保存的报告重新运行确定性评估器，而无需再次运行智能体。

响应和轨迹都保存在 strands-evals run 的报告中。要修改代码中的规则并查看其对过去运行结果的影响，只需重新读取文件。

    python reevaluate.py output_data/v1/report_B.json output_data/report_B.json
"""

import json
import sys

from strands_evals.types.evaluation import EvaluationData

from judges import FreightRule

rule = FreightRule(name="shipping_rule")
for file_path in sys.argv[1:]:
    report = json.load(open(file_path, encoding="utf-8"))
    cases = [c for c in report["cases"] if c["evaluator"] == "shipping_rule"]
    failures = []
    for c in cases:
        given = EvaluationData[str, str](input=c["input"], actual_output=c["actual_output"],
                                        actual_trajectory=c["actual_trajectory"], metadata=c["metadata"],
                                        name=c["name"])
        output_data = rule.evaluate(given)[0]
        if not output_data.test_pass:
            failures.append(f"{c['name']}：{output_data.reason} | {c['actual_trajectory']}")
    print(f"{file_path}：{len(cases) - len(failures)}/{len(cases)}")
    for f in failures:
        print(f"  {f}")
