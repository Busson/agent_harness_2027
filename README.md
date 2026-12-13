# Agent Harness 2027

**Orchestrating Advanced Artificial Intelligence Systems**

A hands-on book on building AI agents with [Strands Agents](https://strandsagents.com/), from a first agent to an evaluated, observable multi-agent system running in production. It is a *living book*: the HTML edition and the code in this repository keep being updated.

**Read it online: https://busson.github.io/agent_harness_2027/docs/**

| English | Português | Español | 简体中文 |
|:---:|:---:|:---:|:---:|
| <a href="book/agent-harness-2027-en.pdf"><img src="cover/agent-harness-2027-capa.png" width="190" alt="Cover of the English edition"></a> | <a href="book/agent-harness-2027-pt-br.pdf"><img src="cover/agent-harness-2027-capa-pt-br.png" width="190" alt="Cover of the Portuguese edition"></a> | <a href="book/agent-harness-2027-es.pdf"><img src="cover/agent-harness-2027-capa-es.png" width="190" alt="Cover of the Spanish edition"></a> | <a href="book/agent-harness-2027-zh-hans.pdf"><img src="cover/agent-harness-2027-capa-zh-hans.png" width="190" alt="Cover of the Simplified Chinese edition"></a> |
| [PDF](book/agent-harness-2027-en.pdf) · [HTML](https://busson.github.io/agent_harness_2027/docs/en/) | [PDF](book/agent-harness-2027-pt-br.pdf) · [HTML](https://busson.github.io/agent_harness_2027/docs/pt/) | [PDF](book/agent-harness-2027-es.pdf) · [HTML](https://busson.github.io/agent_harness_2027/docs/es/) | [PDF](book/agent-harness-2027-zh-hans.pdf) · [HTML](https://busson.github.io/agent_harness_2027/docs/zh/) |
| DOI [10.5281/zenodo.25138515](https://doi.org/10.5281/zenodo.25138515) | DOI [10.5281/zenodo.25137460](https://doi.org/10.5281/zenodo.25137460) | DOI [10.5281/zenodo.25138582](https://doi.org/10.5281/zenodo.25138582) | DOI [10.5281/zenodo.25138603](https://doi.org/10.5281/zenodo.25138603) |

## Abstract

*Agent Harness 2027* is a hands-on book on building AI agents with Strands Agents, AWS's open-source SDK, and with the Strands harness, the ready-made agent that ships with it. It starts from the agent loop (model, tools and context) and ends with an evaluated, observable multi-agent system running in production.

All code was actually run, and every module reports accuracy, model calls, tokens and time for its reference runs, including the ones that failed and how they were fixed. The original edition is in Portuguese; the English, Spanish and Simplified Chinese editions were translated from it, and their examples were re-run in each language.

## Syllabus

The book opens with a chapter on preparing the environment (Python 3.12, dependencies and a model provider), followed by ten modules. Each module has a lab.

| Module | Topic | Goal |
|---|---|---|
| 1 | First agent with the SDK | Understand the agent loop by running a minimal agent and switching the model without changing anything else. |
| 2 | Strands harness | Get a complete agent running in one line and understand what each harness pattern does, and when to drop down to the SDK. |
| 3 | Tools and MCP | Give the agent access to real systems with custom tools and MCP servers. |
| 4 | Multi-agent: the five patterns | Choose between agents as tools, workflow, Graph, Swarm and A2A, based on how much of the execution path is known in advance. |
| 5 | Swarm | Build and control a Swarm in which the agents decide who acts next, with limits, ping-pong detection and human approval. |
| 6 | Memory, sessions, context and Stash | Make the agent remember what it should, forget the rest, and stop within a token budget. |
| 7 | Security and control | Control what the agent can do with guardrails, approval, steering and policy-based authorization (Cedar and Dogwood). |
| 8 | Isolated execution: Strands Shell and Box | Let the agent run commands and code without unrestricted access to the machine, isolating the tool (Shell) or the whole agent (Box). |
| 9 | Evaluation with Strands Evals | Know, with numbers, whether a change made the agent better or worse, including under injected failures. |
| 10 | Observability and deployment | Instrument the agent with OpenTelemetry, publish it, and monitor cost, latency and errors in production. |

## Repository layout

| Folder | Contents |
|---|---|
| [`book/`](book/) | The PDF books, one per language, and the script that builds them (`gerar_pdf.py`). |
| [`docs/`](docs/) | The interactive HTML edition, the Living book, served by GitHub Pages: one folder per language (`docs/en/`, `docs/pt/`, `docs/es/`, `docs/zh/`) and the shared assets (`docs/assets/`). |
| [`source/`](source/) | The scripts and data of every experiment, one copy per language: `source/en/module_N/`, `source/pt/modulo_N/`, `source/es/modulo_N/` and `source/zh/module_N/`, each with its `requirements.txt`. The model and keys go in `source/.env` (copy `source/.env.example`). |
| [`cover/`](cover/) | The covers of the four editions. |

`montar.py` refreshes the HTML pages: it copies the code from `source/` into the code figures and rebuilds the navigation, the language selector and the module list on the home page.

## Running the examples

You need Python 3.12 or newer and a key for one model provider (OpenAI, Anthropic, Google Gemini, Amazon Bedrock or a local Ollama).

```bash
git clone https://github.com/Busson/agent_harness_2027.git
cd agent_harness_2027/source/en
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp ../.env.example ../.env         # then set STRANDS_MODEL and your provider key
python -m module_1.minimal_agent
```

Always run from inside the language folder, in the format `python -m module_N.script_name`. The [environment chapter](https://busson.github.io/agent_harness_2027/docs/en/ambiente.html) has the details for each provider.

## Building

```bash
python montar.py                 # refresh the HTML pages in docs/ after changing source/
python book/gerar_pdf.py en      # build a PDF: pt, en, es or zh
```

The PDF build prints the Living book pages with Microsoft Edge in headless mode and needs `pypdf`.

## License and citation

The book is licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).

> Busson, A. (2026). *Agent Harness 2027: Orchestrating Advanced Artificial Intelligence Systems* (December 2026 edition). https://doi.org/10.5281/zenodo.25138515

```bibtex
@book{busson2026agentharness,
  author    = {Busson, A.},
  title     = {Agent Harness 2027: Orchestrating Advanced Artificial Intelligence Systems},
  edition   = {December 2026},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.25138515},
  url       = {https://doi.org/10.5281/zenodo.25138515}
}
```

Each edition has its own DOI, listed in the table above.

Strands Agents is an open-source project from AWS. Product names belong to their owners.
