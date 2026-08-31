import os
import sys

# Ensure the backend service root is importable (Vercel sets this; shim for local checks).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.main import app

__all__ = ["app"]
