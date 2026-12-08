"""Lets pytest run these tests from any folder (the repository root too): they import propmodel from the toolkit."""
import os
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOL not in sys.path:
    sys.path.insert(0, TOOL)
