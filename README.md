<div align="center">

# Agent Harness 2027

**Orchestrating Advanced Artificial Intelligence Systems**

A free, hands-on book on building AI agents with [Strands Agents](https://strandsagents.com/),<br>from a first agent to an evaluated, observable multi-agent system running in production.

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25138515.svg)](https://doi.org/10.5281/zenodo.25138515) [![License: CC BY 4.0](https://img.shields.io/badge/license-CC%20BY%204.0-1565c0.svg)](https://creativecommons.org/licenses/by/4.0/)

**[Read it online](https://busson.github.io/agent_harness_2027/)** · [Syllabus](#syllabus) · [Run the examples](#running-the-examples) · [Cite](#license-and-citation)

</div>

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://busson.github.io/agent_harness_2027/en/"><img src="docs/assets/capa.png" width="100%" alt="Agent Harness 2027, English edition"></a><br>
      <strong>English</strong><br>
      <a href="https://busson.github.io/agent_harness_2027/en/">Read online</a> · <a href="book/agent-harness-2027-en.pdf">PDF</a> · <a href="https://doi.org/10.5281/zenodo.25138515">DOI</a>
    </td>
    <td align="center" width="50%">
      <a href="https://busson.github.io/agent_harness_2027/pt/"><img src="docs/assets/capa-pt.png" width="100%" alt="Agent Harness 2027, Portuguese edition"></a><br>
      <strong>Português</strong><br>
      <a href="https://busson.github.io/agent_harness_2027/pt/">Ler online</a> · <a href="book/agent-harness-2027-pt-br.pdf">PDF</a> · <a href="https://doi.org/10.5281/zenodo.25137460">DOI</a>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://busson.github.io/agent_harness_2027/es/"><img src="docs/assets/capa-es.png" width="100%" alt="Agent Harness 2027, Spanish edition"></a><br>
      <strong>Español</strong><br>
      <a href="https://busson.github.io/agent_harness_2027/es/">Leer en línea</a> · <a href="book/agent-harness-2027-es.pdf">PDF</a> · <a href="https://doi.org/10.5281/zenodo.25138582">DOI</a>
    </td>
    <td align="center" width="50%">
      <a href="https://busson.github.io/agent_harness_2027/zh/"><img src="docs/assets/capa-zh.png" width="100%" alt="Agent Harness 2027, Simplified Chinese edition"></a><br>
      <strong>简体中文</strong><br>
      <a href="https://busson.github.io/agent_harness_2027/zh/">在线阅读</a> · <a href="book/agent-harness-2027-zh-hans.pdf">PDF</a> · <a href="https://doi.org/10.5281/zenodo.25138603">DOI</a>
    </td>
  </tr>
</table>

It is a *living book*: the HTML edition and the code in this repository keep being updated. The PDFs are a snapshot from December 2026.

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
| [`book/`](book/) | The PDF books, one per language. |
| [`docs/`](docs/) | The interactive HTML edition, the Living book, served by GitHub Pages: one folder per language (`docs/en/`, `docs/pt/`, `docs/es/`, `docs/zh/`) and the shared assets (`docs/assets/`). |
| [`source/`](source/) | The scripts and data of every experiment, one copy per language: `source/en/module_N/`, `source/pt/modulo_N/`, `source/es/modulo_N/` and `source/zh/module_N/`, each with its `requirements.txt`. The model and keys go in `source/.env` (copy `source/.env.example`). |
| [`cover/`](cover/) | The covers of the four editions. |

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

Always run from inside the language folder, in the format `python -m module_N.script_name`. The [environment chapter](https://busson.github.io/agent_harness_2027/en/ambiente.html) has the details for each provider.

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

Each edition has its own DOI, linked under its cover at the top of this page: [English](https://doi.org/10.5281/zenodo.25138515), [Portuguese](https://doi.org/10.5281/zenodo.25137460), [Spanish](https://doi.org/10.5281/zenodo.25138582), [Simplified Chinese](https://doi.org/10.5281/zenodo.25138603).

Strands Agents is an open-source project from AWS. Product names belong to their owners.
