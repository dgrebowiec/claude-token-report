"""Test isolation: never read the owner's saved settings or port variable."""
import atexit
import os
import tempfile

_TMP = tempfile.TemporaryDirectory()
atexit.register(_TMP.cleanup)
os.environ["CLAUDE_TOKEN_REPORT_CONFIG"] = os.path.join(_TMP.name, "none", "settings.json")
os.environ.pop("CLAUDE_TOKEN_REPORT_PORT", None)
