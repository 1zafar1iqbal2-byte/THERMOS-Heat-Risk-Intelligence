import os
import sys

# Ensure the backend service root (parent of api/) is importable on Vercel.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app

__all__ = ["app"]
