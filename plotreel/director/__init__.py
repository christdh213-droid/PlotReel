"""Turns a story file into staged shots. Plain Python, no Blender."""
import sys
from pathlib import Path
_stage = str(Path(__file__).resolve().parents[1] / "stage")
if _stage not in sys.path:
    sys.path.append(_stage)                                 # town layout and timing helpers are shared with Blender
