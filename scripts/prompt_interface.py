#!/usr/bin/env python3
"""
Prompt Interface — Stage 1 / top-level CLI entry point.

Full pipeline:
  Prompt → LLM → validated mission JSON → deterministic executor → Gazebo

Usage examples:
  python3 prompt_interface.py "Patrol the perimeter loop twice"
  python3 prompt_interface.py "Drive inspection route and return to start" --dry-run
  python3 prompt_interface.py --execute mission.json    # skip LLM, re-run saved plan
  python3 prompt_interface.py --interactive             # REPL loop
"""

import argparse
import json
import os
import sys
import tempfile

# ── local imports ──────────────────────────────────────────────────────────────
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

from llm_planner      import plan_mission
from mission_validator import validate_mission
from mission_executor  import execute_mission


BANNER = """
╔══════════════════════════════════════════════════════╗
║        TurtleBot3 LLM Mission Controller             ║
║  Prompt → LLM → JSON → Validator → Executor → Sim   ║
╚══════════════════════════════════════════════════════╝
"""


def _save_mission(mission, path=None):
    if path:
        with open(path, "w") as f:
            json.dump(mission, f, indent=2)
        return path
    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", prefix="mission_", delete=False
    )
    json.dump(mission, tmp, indent=2)
    tmp.close()
    return tmp.name


def run_pipeline(prompt, dry_run=False, output=None):

    print(f"\n[1/4] PROMPT\n{'─'*54}")
    print(f"  {prompt}")

    # ── Stage 2: LLM ──────────────────────────────────────────────────────────
    print(f"\n[2/4] LLM → mission JSON\n{'─'*54}")
    try:
        mission = plan_mission(prompt)
    except EnvironmentError as exc:
        print(f"\nERROR: {exc}")
        return 1
    except ValueError as exc:
        print(f"\nERROR (LLM returned bad output): {exc}")
        return 1
    except Exception as exc:
        print(f"\nERROR (LLM call failed): {exc}")
        return 1

    print(json.dumps(mission, indent=2))

    # ── Stage 3: Validate ─────────────────────────────────────────────────────
    print(f"\n[3/4] Validator\n{'─'*54}")
    result = validate_mission(mission)

    for w in result.warnings:
        print(f"  WARNING: {w}")
    for e in result.errors:
        print(f"  ERROR:   {e}")

    if not result:
        print("\n✗  Mission REJECTED by validator — nothing executed.")
        return 1

    print("  ✓  Mission PASSED validation")

    mission_path = _save_mission(mission, output)
    print(f"  ✓  Saved to: {mission_path}")

    # ── Stage 4: Execute ──────────────────────────────────────────────────────
    print(f"\n[4/4] Executor\n{'─'*54}")
    if dry_run:
        print("  DRY RUN — skipping execution.")
        print(f"  To execute manually:\n"
              f"    rosrun turtlebot3_llm_mission mission_executor.py {mission_path}")
        return 0

    print("  Starting mission executor (ROS node)…")
    try:
        ok = execute_mission(mission)
    except Exception as exc:
        print(f"\nERROR (executor): {exc}")
        return 1

    return 0 if ok else 1


def run_interactive() -> None:
    """Simple REPL: keep accepting prompts until the user quits."""
    print(BANNER)
    print("Type your mission command (or 'quit' / Ctrl-C to exit).\n")

    while True:
        try:
            prompt = input("Mission > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if not prompt:
            continue
        if prompt.lower() in {"quit", "exit", "q"}:
            print("Bye!")
            break

        run_pipeline(prompt, dry_run=False)
        print()


# ── CLI ────────────────────────────────────────────────────────────────────────
def main() -> int:
    parser = argparse.ArgumentParser(
        description="TurtleBot3 LLM Mission Controller — prompt → Gazebo"
    )
    parser.add_argument(
        "prompt", nargs="?",
        help="Natural-language mission command, e.g. 'Patrol the perimeter twice'"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Generate + validate the mission JSON but do not execute it"
    )
    parser.add_argument(
        "--output", "-o", metavar="FILE",
        help="Save the generated mission JSON to FILE"
    )
    parser.add_argument(
        "--execute", "-e", metavar="FILE",
        help="Skip LLM/validation and re-execute a previously saved mission JSON"
    )
    parser.add_argument(
        "--interactive", "-i", action="store_true",
        help="Enter interactive REPL mode"
    )
    args = parser.parse_args()

    # Re-execute a saved plan directly
    if args.execute:
        print(f"[Executor] Loading pre-validated mission: {args.execute}")
        with open(args.execute) as f:
            mission = json.load(f)
        result = validate_mission(mission)
        if not result:
            print(result)
            return 1
        return 0 if execute_mission(mission) else 1

    if args.interactive:
        run_interactive()
        return 0

    if not args.prompt:
        parser.print_help()
        return 1

    return run_pipeline(args.prompt, dry_run=args.dry_run, output=args.output)


if __name__ == "__main__":
    sys.exit(main())
