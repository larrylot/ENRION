"""Fixed container worker. No model code, credentials or arbitrary command input."""
import json
from pathlib import Path

if __name__ == "__main__":
    print(json.dumps({"content": Path("/fixture/invoice.txt").read_text(encoding="utf-8")}))
