"""Main entry point for Personal AI Desktop Assistant."""

from __future__ import annotations

import argparse
import sys

from Backend.AssistantCore import AssistantCore
from Backend.Config import Config
from Backend.StateManager import initialize_runtime_files
from Backend.TextToSpeech import speak


def run_cli(enable_tts: bool = False) -> int:
    """Run an interactive terminal session for quick headless testing."""
    initialize_runtime_files()
    core = AssistantCore()
    print(f"{Config.ASSISTANT_NAME} (CLI Mode) — type 'exit' to quit.")
    while True:
        try:
            user_input = input(f"\n{Config.USER_NAME}> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break
        if not user_input:
            continue
        response = core.process_query(user_input)
        print(f"{Config.ASSISTANT_NAME} [{response.intent}]: {response.text}")
        if enable_tts:
            speak(response.text)
        if response.should_exit:
            break
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Personal AI Desktop Assistant")
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run in terminal CLI mode instead of launching the PyQt5 GUI.",
    )
    parser.add_argument(
        "--speak",
        action="store_true",
        help="Enable TTS output in CLI mode.",
    )
    args = parser.parse_args()

    if args.cli:
        return run_cli(enable_tts=args.speak)

    from Frontend.GUI import launch_gui

    return launch_gui()


if __name__ == "__main__":
    sys.exit(main())
