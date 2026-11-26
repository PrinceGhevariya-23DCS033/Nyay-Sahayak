# Compatibility patch for SQLAlchemy / platform.machine() crash on Windows
# Place this at the top of run.py or import before sqlalchemy
import platform
import subprocess

# Monkey-patch to avoid subprocess crash in platform.machine()
_original_machine = platform.machine

def _safe_machine():
    try:
        return _original_machine()
    except Exception:
        # Fallback for Windows environments where 'ver' command fails
        import os
        # Try environment or default to x86_64
        return os.environ.get("PROCESSOR_ARCHITECTURE", "AMD64").lower()

platform.machine = _safe_machine

def patch_platform():
    """Call this to apply the platform monkey-patch."""
    pass  # Already applied on import
