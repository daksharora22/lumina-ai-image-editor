"""Week 2 prompt-handling demonstration for Lumina.

Run:
    python week2_prompt_handling.py --list
    python week2_prompt_handling.py --preset "Golden hour"
    python week2_prompt_handling.py --prompt "Replace the background with a snowy mountain."
"""

from __future__ import annotations

import argparse

from lumina.prompts import EDIT_PRESETS, build_edit_prompt, preset_prompt


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect the prompts sent to Gemini image editing.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--list", action="store_true", help="List all available editing presets.")
    group.add_argument("--preset", choices=sorted(EDIT_PRESETS), help="Print a wrapped preset prompt.")
    group.add_argument("--prompt", help="Print a wrapped custom natural-language prompt.")
    args = parser.parse_args()

    if args.list:
        for label, preset in EDIT_PRESETS.items():
            print(f"{label}: {preset['description']}")
        return

    prompt = preset_prompt(args.preset) if args.preset else build_edit_prompt(args.prompt)
    print(prompt)


if __name__ == "__main__":
    main()
