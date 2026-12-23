import sys
from pathlib import Path

# Add project root directory to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import uvicorn
from src.config import HOST, PORT

if __name__ == "__main__":
    print(f"\n========================================================")
    print(f" 🚀 ANPR Sentry: Overaged Vehicle Enforcement System")
    print(f" 🌐 Dashboard: http://localhost:{PORT}")
    print(f" 📄 API Docs:  http://localhost:{PORT}/docs")
    print(f"========================================================\n")
    uvicorn.run("src.main:app", host=HOST, port=PORT, reload=True)
