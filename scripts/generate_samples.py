"""Produce the two sample runs.

    python -m scripts.generate_samples              # live Adzuna (needs .env)
    python -m scripts.generate_samples --synthetic  # offline, clearly labelled fixtures
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import shutil
import tempfile
from pathlib import Path

from agent.graph import (build_graph, get_values, pending_interrupt, stream_run)
from config.settings import BASE_DIR, load_settings
from samples.synthetic_data import SyntheticJobClient
from services.adzuna_service import SETUP_HELP
from services.llm_service import LLMService
from utils.export import SYNTHETIC_BANNER

SAMPLES = {
    "clear_request": ({"text": "Data Analyst, Bangalore"}, []),
    "ambiguous_request": ({"text": "Engineer, Texas"},
                          [{"role": "software", "location": "Austin"}]),
}


def run_sample(name: str, graph, source: str, target: Path) -> None:
    form, scripted = SAMPLES[name]
    remaining = list(scripted)
    thread_id = f"sample-{name}"
    list(stream_run(graph, thread_id, form=form))
    transcript = []
    while (payload := pending_interrupt(graph, thread_id)) is not None:
        answers = remaining.pop(0) if remaining else {}
        transcript.append({"questions": payload["questions"], "answers": answers})
        list(stream_run(graph, thread_id, answers=answers))
    values = get_values(graph, thread_id)
    if values.get("fatal_error"):
        raise SystemExit(f"{name}: {values['fatal_error']}")
    target.mkdir(parents=True, exist_ok=True)
    for path in values["export_paths"].values():
        shutil.copy(path, target / Path(path).name)
    label = SYNTHETIC_BANNER if source == "synthetic" else "Generated from the live Adzuna API."
    lines = [f"# Sample run: {name.replace('_', ' ')}", f"**{label}**",
             f"Input: `{form['text']}` · thread_id: `{thread_id}`", "## Clarification"]
    if not transcript:
        lines.append("None needed.")
    for turn in transcript:
        lines += [f"- Q: {q['question']}\n  - A: {turn['answers'].get(q['field'], '(no answer)')}"
                  for q in turn["questions"]]
    lines += ["## Final search plan",
              f"```json\n{json.dumps(values['search_plan'], indent=2)}\n```", "## Search log",
              "\n".join(f"- {line}" for line in values["run_notes"]),
              "## Outputs", "- [report.md](report.md)\n- [report.json](report.json)"]
    (target / "run_notes.md").write_text("\n\n".join(lines) + "\n", encoding="utf-8")
    print(f"{name}: wrote {target}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()
    settings = load_settings()
    client, llm = None, None
    if args.synthetic:
        client, llm = SyntheticJobClient(), LLMService(None)
    elif not settings.has_adzuna:
        raise SystemExit(f"{SETUP_HELP}\nFor an offline demonstration add --synthetic.")
    with tempfile.TemporaryDirectory() as temp:
        graph = build_graph(dataclasses.replace(settings, output_dir=Path(temp)),
                            client=client, llm=llm)
        for name in SAMPLES:
            run_sample(name, graph, "synthetic" if args.synthetic else "live",
                       BASE_DIR / "samples" / name)


if __name__ == "__main__":
    main()
