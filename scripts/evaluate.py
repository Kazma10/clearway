"""Evaluate one prompt version on one dataset, next to the keyword baseline.

    python scripts/evaluate.py --prompt v1 --dataset synthetic

Writes a timestamped report to reports/. Answers already in cache/ are reused, so running this
twice gives the same numbers, and no API key is needed if everything is cached.
"""

import argparse
import re
import subprocess
from datetime import UTC, datetime

from clearway.baseline import BASELINE_RULES_VERSION
from clearway.data import GOLD_PATH, REPO_ROOT, dataset_version, file_hash, load_gold, load_notes
from clearway.evaluate.report import RunInfo, build_report
from clearway.evaluate.runner import CachedOnlyClient, run_baseline, run_llm
from clearway.extract.interface import AnthropicClient, build_client
from clearway.extract.pipeline import available_prompts, load_prompt

REPORTS_DIR = REPO_ROOT / "reports"


def code_version() -> str:
    """The current git commit, and whether the code has been changed since."""

    def git(*arguments: str) -> str:
        return subprocess.run(
            ["git", *arguments], cwd=REPO_ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()

    try:
        commit = git("rev-parse", "--short", "HEAD")
        changed = git("status", "--porcelain", "--", "clearway", "scripts", "requirements.txt")
    except (OSError, subprocess.CalledProcessError):
        return "unknown (not a git checkout)"
    return f"{commit} (with uncommitted changes)" if changed else commit


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate barrier detection.")
    parser.add_argument("--prompt", default="v1", choices=available_prompts())
    parser.add_argument("--dataset", default="synthetic", help="folder name inside data/")
    parser.add_argument("--provider", default="anthropic")
    parser.add_argument("--model", default=AnthropicClient.DEFAULT_MODEL)
    parser.add_argument(
        "--seed",
        type=int,
        default=0,
        help="which set of LLM answers to use: a new seed asks the LLM again from scratch",
    )
    args = parser.parse_args()

    notes = load_notes(args.dataset)
    gold = load_gold()
    prompt = load_prompt(args.prompt)
    try:
        client = build_client(args.provider, args.model)
    except RuntimeError as error:
        client = CachedOnlyClient(args.model, str(error))

    print(f"Running {len(notes)} notes with {args.model} and prompt {args.prompt}...")
    llm_results, new_calls = run_llm(notes, client, prompt, args.seed)
    baseline_results = run_baseline(notes)

    info = RunInfo(
        command=(
            f"python scripts/evaluate.py --prompt {args.prompt} --dataset {args.dataset} "
            f"--provider {args.provider} --model {args.model} --seed {args.seed}"
        ),
        model_version=args.model,
        prompt_version=f"{prompt.version} (sha256:{prompt.fingerprint})",
        dataset_version=dataset_version(args.dataset),
        gold_version=f"sha256:{file_hash(GOLD_PATH)}",
        baseline_version=BASELINE_RULES_VERSION,
        seed=args.seed,
        code_version=code_version(),
        new_llm_calls=new_calls,
    )
    now = datetime.now(UTC)
    report = build_report(info, llm_results, baseline_results, gold, now)

    REPORTS_DIR.mkdir(exist_ok=True)
    safe_model = re.sub(r"[^A-Za-z0-9.-]", "-", args.model)
    path = REPORTS_DIR / f"{now:%Y%m%d-%H%M%S}_{args.dataset}_{args.prompt}_{safe_model}.md"
    path.write_text(report, encoding="utf-8")

    # Show the headline table in the terminal too.
    print(report.split("## Results")[1].split("- **Span validity**")[0].strip())
    print(f"\nFull report: {path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
