"""Start the local web app (this computer only).

Usage (from repo root):
    python -m ifcollab [--verbose]
    then open http://127.0.0.1:8000

The web page shows coaches only plain-language status. Every agent tool call, result, and labeling step is logged
here in the terminal (and kept in data/sessions/<id>/events.jsonl). --verbose logs full arguments and results.
"""

import argparse
import logging
import sys

import uvicorn

from ifcollab.config import WEB_DIR


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--verbose", action="store_true", help="log full tool arguments and results (DEBUG)")
    args = p.parse_args()
    if not (WEB_DIR / "index.html").is_file():
        sys.exit(f"The frontend is not built ({WEB_DIR} is missing). Run:\n"
                 "    npm --prefix web install && npm --prefix web run build")
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # the Ollama client logs every request otherwise
    uvicorn.run("ifcollab.api.server:app", host="127.0.0.1", port=args.port, log_config=None)


if __name__ == "__main__":
    main()
