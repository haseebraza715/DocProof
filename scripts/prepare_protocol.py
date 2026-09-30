"""Render comparable prompts and their information inventory. No model client."""

import argparse
import difflib
import hashlib
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent.parent / "agent-doc-eval/protocols/v2"
    protocol = json.loads((source / "protocol.json").read_text())
    hashes = {}
    for benchmark in protocol["benchmarks"]:
        facts = json.loads((source / benchmark / "facts.json").read_text())
        task = (source / benchmark / "task.txt").read_text()
        out = args.out_dir / benchmark
        out.mkdir(parents=True, exist_ok=True)
        raw_doc = "\n\n".join(f"{key}. {text}" for key, text in facts.items())
        opt_doc = json.dumps(facts, indent=2)
        # Each condition must recover the exact same ordered ID/text inventory.
        recovered_raw = dict(part.split(". ", 1) for part in raw_doc.split("\n\n"))
        if list(recovered_raw.items()) != list(facts.items()) or json.loads(opt_doc) != facts:
            raise RuntimeError("Documentation information differs between conditions")
        prefix = protocol["instruction"] + "\n\nTASK:\n" + task + "\nDOCUMENTATION:\n"
        prompts = {"RAW": prefix + raw_doc + "\n", "OPT": prefix + opt_doc + "\n"}
        for condition, text in prompts.items():
            (out / f"{condition}.txt").write_text(text)
            hashes[f"{benchmark}/{condition}"] = hashlib.sha256(text.encode()).hexdigest()
        diff = "".join(difflib.unified_diff(
            prompts["RAW"].splitlines(keepends=True), prompts["OPT"].splitlines(keepends=True),
            fromfile="RAW.txt", tofile="OPT.txt",
        ))
        (out / "prompt.diff").write_text(diff)
        lines = ["# Information inventory", "", "Both conditions contain each fact below verbatim, in the same order.",
                 "Task, instruction, system prompt, scorer and proposed model settings are shared.", "",
                 "| Fact | RAW | OPT | Content |", "|---|---|---|---|"]
        lines.extend(f"| {key} | present | present | {text} |" for key, text in facts.items())
        (out / "inventory.md").write_text("\n".join(lines) + "\n")
        print(f"{benchmark}: {len(facts)} equal facts; common task/instruction; documentation-only diff")
    (args.out_dir / "prompt-sha256.json").write_text(json.dumps(hashes, indent=2) + "\n")


if __name__ == "__main__":
    main()
