---
name: test-profile
description: Use when the task is to find slow tests, measure the test suite's execution time, or explain why a test takes a long time in a Python project with pytest.
---

# pytest testing profile

Objective: identify the slowest test and the cause in the code, with measured evidence rather than assumptions.

1. Measure before reading the code. Run the suite once with timings:
   `python -m pytest -q --durations=5 -p node:cacheprovider`
   `--durations=5` lists the five slowest tests; the rest remain hidden.
2. Open the slowest test and the function it calls. Look, in this order, for:
   - a loop that searches for an item in a list (`x in item_collection`) inside another loop: quadratic time;
   - a large input created within the test itself;
   - a fixed wait (`sleep`), network, or disk access;
   - an expensive fixture that runs for every test.
3. Confirm the hypothesis with a number, for example by running only that test with half the input.
4. Respond with: test name, measured time, file and line of the cause, and the suggested fix
   in one sentence. Do not modify project files.
