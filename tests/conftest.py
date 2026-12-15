"""Test setup: no network, no real keys.

Environment variables take priority over .env, so these dummy values keep the suite
independent of whatever secrets exist on the machine running it.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["APP_API_KEY"] = "test-key"
os.environ["OPENAI_API_KEY"] = "sk-test-not-real"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGCHAIN_API_KEY"] = ""

# The app loads all_compounds.csv relative to the working directory.
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
