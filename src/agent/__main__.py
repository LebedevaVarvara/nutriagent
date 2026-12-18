import os

from agent.cli import run_agent


def _load_dotenv() -> None:
    if not os.path.exists(".env"):
        return
    try:
        with open(".env", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except OSError:
        pass


if __name__ == "__main__":
    _load_dotenv()
    run_agent()
