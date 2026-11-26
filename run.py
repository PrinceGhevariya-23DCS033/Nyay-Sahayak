import os
import sys


# Use the backend environment even when this file is started with a different
# Python interpreter from the project root.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
VENV_PYTHON = os.path.join(BACKEND_DIR, ".venv", "Scripts", "python.exe")

if os.path.isfile(VENV_PYTHON) and os.path.normcase(sys.executable) != os.path.normcase(VENV_PYTHON):
    os.execv(VENV_PYTHON, [VENV_PYTHON, __file__, *sys.argv[1:]])

# Get project directory
# Add backend folder to Python path
sys.path.insert(0, BACKEND_DIR)

# Apply platform compatibility patch
import backend.platform_compat

# Import FastAPI app
from app.main import app

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        reload=False
    )