#!/usr/bin/env python3
"""Render the current main menu through the compiled ARM screenshot renderer."""
import argparse
from pathlib import Path
import subprocess
import sys

from add_transition_screens import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--oem', type=Path)
    inputs.add_argument('--firmware', type=Path)
    parser.add_argument('--output', type=Path,
                        default=ROOT / 'docs/images/main-menu-preview.png')
    args = parser.parse_args()
    source = ['--oem', str(args.oem)] if args.oem else ['--firmware', str(args.firmware)]
    subprocess.run([sys.executable, str(ROOT / 'tools/render_menu_panel_screenshots.py'),
                    *source, '--main-preview-output', str(args.output)], check=True)


if __name__ == '__main__':
    main()
