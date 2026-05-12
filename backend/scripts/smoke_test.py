import json
import sys

import requests

BASE = "http://127.0.0.1:8000"


def must(resp: requests.Response, name: str):
    if resp.status_code >= 400:
        print(f"{name} failed: {resp.status_code} {resp.text}")
        sys.exit(1)
    return resp.json()


def main() -> None:
    h = must(requests.get(f"{BASE}/health", timeout=10), "health")
    print("health:", h)

    project = must(
        requests.post(
            f"{BASE}/projects",
            json={"name": "smoke", "description": "smoke test"},
            timeout=20,
        ),
        "create project",
    )
    print("project:", json.dumps(project, indent=2))


if __name__ == "__main__":
    main()
