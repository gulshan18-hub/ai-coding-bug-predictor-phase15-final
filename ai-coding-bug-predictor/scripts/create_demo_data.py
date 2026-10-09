"""Generates the bundled demo repository (spec section 19): a small, real
git repo with a realistic commit history — three authors, a mix of
feature and bug-fix commits, spanning about six months — so the app has
something to analyze without the user providing their own, and so Phase
6's labeling pipeline has real history to learn from.

Deliberately uses the git CLI via subprocess rather than GitPython: this
is a one-off generation utility, not part of the analysis pipeline, so it
has no reason to share GitPython's object model with the rest of the app.
It also means this script runs — and was verified — without GitPython
installed at all, in an environment identical to the one it was written in.

Idempotent: wipes and rebuilds the output directory every run.

Usage:
    python scripts/create_demo_data.py [--output PATH]
"""
import argparse
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_OUTPUT = Path(__file__).resolve().parent.parent / "demo_repo"

# --- file content at each version, oldest to newest ---------------------

INIT_PY = ""

MODELS_V1 = '''"""Data models for the inventory tracker."""
from dataclasses import dataclass


@dataclass
class Item:
    name: str
    quantity: int
'''

MODELS_V2 = '''"""Data models for the inventory tracker."""
from dataclasses import dataclass


@dataclass
class Item:
    """A single inventory item."""

    name: str
    quantity: int

    def is_low_stock(self, threshold: int = 5) -> bool:
        """Return True if quantity is at or below the given threshold."""
        return self.quantity <= threshold
'''

MODELS_V3 = '''"""Data models for the inventory tracker."""
from dataclasses import dataclass


@dataclass
class Item:
    """A single inventory item."""

    name: str
    quantity: int
    priority: str = "normal"

    def is_low_stock(self, threshold: int = 5) -> bool:
        """Return True if quantity is at or below the given threshold."""
        return self.quantity <= threshold
'''

STORAGE_V1 = '''"""JSON-backed storage for inventory items."""
import json

from .models import Item


class Storage:
    def __init__(self, path="inventory.json"):
        self.path = path
        self.items = {}

    def add(self, item):
        self.items[item.name] = item

    def get(self, name):
        return self.items.get(name)

    def save(self):
        with open(self.path, "w") as f:
            json.dump({name: vars(item) for name, item in self.items.items()}, f)

    def load(self):
        with open(self.path) as f:
            data = json.load(f)
        for name, fields in data.items():
            self.items[name] = Item(**fields)
'''

STORAGE_V2 = '''"""JSON-backed storage for inventory items."""
import json

from .models import Item


class Storage:
    def __init__(self, path="inventory.json"):
        self.path = path
        self.items = {}

    def add(self, item):
        self.items[item.name] = item

    def add_bulk(self, items):
        for item in items:
            self.add(item)

    def get(self, name):
        return self.items.get(name)

    def remove(self, name):
        if name in self.items:
            del self.items[name]
            return True
        return False

    def _normalize(self, name):
        if not name:
            return ""
        return name.strip().lower()

    def save(self):
        with open(self.path, "w") as f:
            json.dump({name: vars(item) for name, item in self.items.items()}, f)

    def load(self):
        with open(self.path) as f:
            data = json.load(f)
        for name, fields in data.items():
            self.items[name] = Item(**fields)
'''

STORAGE_V3 = '''"""JSON-backed storage for inventory items."""
import json

from .models import Item


class Storage:
    def __init__(self, path="inventory.json"):
        self.path = path
        self.items = {}

    def add(self, item):
        self.items[item.name] = item

    def add_bulk(self, items):
        for item in items:
            self.add(item)

    def get(self, name):
        return self.items.get(name)

    def remove(self, name):
        if name in self.items:
            del self.items[name]
            return True
        return False

    def _normalize(self, name):
        if not name:
            return ""
        return name.strip().lower()

    def search(self, query, case_sensitive=False):
        results = []
        for name, item in self.items.items():
            if case_sensitive:
                if query in name:
                    results.append(item)
            else:
                if query.lower() in name.lower():
                    results.append(item)
        return results

    def save(self):
        with open(self.path, "w") as f:
            json.dump({name: vars(item) for name, item in self.items.items()}, f)

    def load(self):
        with open(self.path) as f:
            data = json.load(f)
        for name, fields in data.items():
            self.items[name] = Item(**fields)
'''

STORAGE_V4 = '''"""JSON-backed storage for inventory items."""
import json

from .models import Item


class Storage:
    def __init__(self, path="inventory.json"):
        self.path = path
        self.items = {}

    def add(self, item):
        self.items[item.name] = item

    def add_bulk(self, items):
        for item in items:
            self.add(item)

    def get(self, name):
        return self.items.get(name)

    def remove(self, name):
        if name in self.items:
            del self.items[name]
            return True
        return False

    def _normalize(self, name):
        if not name:
            return ""
        return name.strip().lower()

    def search(self, query, case_sensitive=False):
        results = []
        for name, item in self.items.items():
            if case_sensitive:
                if query in name:
                    results.append(item)
            else:
                if query.lower() in name.lower():
                    results.append(item)
        return results

    def save(self):
        with open(self.path, "w") as f:
            json.dump({name: vars(item) for name, item in self.items.items()}, f)

    def load(self):
        try:
            with open(self.path) as f:
                data = json.load(f)
        except FileNotFoundError:
            data = {}
        for name, fields in data.items():
            self.items[name] = Item(**fields)
'''

STORAGE_V5 = '''"""JSON-backed storage for inventory items."""
import json

from .models import Item

_PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}


class Storage:
    def __init__(self, path="inventory.json"):
        self.path = path
        self.items = {}

    def add(self, item):
        self.items[item.name] = item

    def add_bulk(self, items):
        for item in items:
            self.add(item)

    def get(self, name):
        return self.items.get(name)

    def remove(self, name):
        if name in self.items:
            del self.items[name]
            return True
        return False

    def _normalize(self, name):
        if not name:
            return ""
        return name.strip().lower()

    def search(self, query, case_sensitive=False):
        results = []
        for name, item in self.items.items():
            if case_sensitive:
                if query in name:
                    results.append(item)
            else:
                if query.lower() in name.lower():
                    results.append(item)
        return results

    def sort_by_priority(self):
        return sorted(self.items.values(), key=lambda item: _PRIORITY_ORDER[item.priority])

    def save(self):
        with open(self.path, "w") as f:
            json.dump({name: vars(item) for name, item in self.items.items()}, f)

    def load(self):
        try:
            with open(self.path) as f:
                data = json.load(f)
        except FileNotFoundError:
            data = {}
        for name, fields in data.items():
            self.items[name] = Item(**fields)
'''

STORAGE_V6 = '''"""JSON-backed storage for inventory items."""
import json

from .models import Item

_PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}


class Storage:
    def __init__(self, path="inventory.json"):
        self.path = path
        self.items = {}

    def add(self, item):
        self.items[item.name] = item

    def add_bulk(self, items):
        for item in items:
            self.add(item)

    def get(self, name):
        return self.items.get(name)

    def remove(self, name):
        if name in self.items:
            del self.items[name]
            return True
        return False

    def _normalize(self, name):
        if not name:
            return ""
        return name.strip().lower()

    def search(self, query, case_sensitive=False):
        results = []
        for name, item in self.items.items():
            if case_sensitive:
                if query in name:
                    results.append(item)
            else:
                if query.lower() in name.lower():
                    results.append(item)
        return results

    def sort_by_priority(self):
        return sorted(
            self.items.values(),
            key=lambda item: _PRIORITY_ORDER.get(item.priority, len(_PRIORITY_ORDER)),
        )

    def save(self):
        with open(self.path, "w") as f:
            json.dump({name: vars(item) for name, item in self.items.items()}, f)

    def load(self):
        try:
            with open(self.path) as f:
                data = json.load(f)
        except FileNotFoundError:
            data = {}
        for name, fields in data.items():
            self.items[name] = Item(**fields)
'''

VALIDATORS_V1 = '''"""Input validation helpers."""


def validate_name(name):
    if len(name) > 0:
        return True
    return False
'''

VALIDATORS_V2 = '''"""Input validation helpers."""


def validate_name(name):
    if name and name.strip():
        return True
    return False
'''

VALIDATORS_V3 = '''"""Input validation helpers."""

VALID_PRIORITIES = {"low", "normal", "high"}


def validate_name(name):
    if name and name.strip():
        return True
    return False


def validate_priority(priority):
    return priority in VALID_PRIORITIES
'''

CLI_V1 = '''"""Command-line entry point for the inventory tracker."""
from .models import Item
from .storage import Storage


def main():
    storage = Storage()
    storage.load()
    while True:
        raw = input("Add item (name,quantity) or 'quit': ")
        if raw == "quit":
            break
        name, quantity = raw.split(",")
        storage.add(Item(name=name, quantity=int(quantity)))
    storage.save()


if __name__ == "__main__":
    main()
'''

CLI_V2 = '''"""Command-line entry point for the inventory tracker."""
from .models import Item
from .storage import Storage


def main():
    storage = Storage()
    storage.load()
    while True:
        raw = input("Add item (name,quantity) or 'quit': ")
        if not raw or raw == "quit":
            break
        try:
            name, quantity = raw.split(",")
            storage.add(Item(name=name, quantity=int(quantity)))
        except ValueError:
            print("Invalid input — expected 'name,quantity'")
    storage.save()


if __name__ == "__main__":
    main()
'''

DEMO_README = """# Inventory tracker (demo repository)

A small, intentionally imperfect Python project generated by
`scripts/create_demo_data.py`, used as the built-in "Analyze Demo
Repository" target. Its commit history includes real feature work and
real bug-fix commits across a handful of files, which is what the
bug-risk model trains and demos against.

Regenerate with: `python scripts/create_demo_data.py`
"""

# --- commit plan, oldest to newest ---------------------------------------

COMMITS = [
    dict(days_ago=170, author="Alice Chen", email="alice@example.com",
         message="initial commit",
         writes={"inventory/__init__.py": INIT_PY, "inventory/models.py": MODELS_V1}),
    dict(days_ago=160, author="Alice Chen", email="alice@example.com",
         message="add basic storage", writes={"inventory/storage.py": STORAGE_V1}),
    dict(days_ago=150, author="Bob Singh", email="bob@example.com",
         message="add cli entry point", writes={"inventory/cli.py": CLI_V1}),
    dict(days_ago=140, author="Alice Chen", email="alice@example.com",
         message="add input validation", writes={"inventory/validators.py": VALIDATORS_V1}),
    dict(days_ago=125, author="Bob Singh", email="bob@example.com",
         message="feature: support bulk add and remove", writes={"inventory/storage.py": STORAGE_V2}),
    dict(days_ago=115, author="Alice Chen", email="alice@example.com",
         message="fix: validator allowed empty names", writes={"inventory/validators.py": VALIDATORS_V2}),
    dict(days_ago=100, author="Carol Diaz", email="carol@example.com",
         message="feature: add search by tag", writes={"inventory/storage.py": STORAGE_V3}),
    dict(days_ago=85, author="Alice Chen", email="alice@example.com",
         message="fix: crash when storage file missing", writes={"inventory/storage.py": STORAGE_V4}),
    dict(days_ago=70, author="Carol Diaz", email="carol@example.com",
         message="add docstrings to models", writes={"inventory/models.py": MODELS_V2}),
    dict(days_ago=55, author="Bob Singh", email="bob@example.com",
         message="fix: cli crashed on empty input", writes={"inventory/cli.py": CLI_V2}),
    dict(days_ago=40, author="Alice Chen", email="alice@example.com",
         message="feature: add priority field and sorting",
         writes={"inventory/models.py": MODELS_V3, "inventory/storage.py": STORAGE_V5}),
    dict(days_ago=25, author="Carol Diaz", email="carol@example.com",
         message="fix: priority validation missing", writes={"inventory/validators.py": VALIDATORS_V3}),
    dict(days_ago=10, author="Bob Singh", email="bob@example.com",
         message="fix: sort crashed on missing priority", writes={"inventory/storage.py": STORAGE_V6}),
    dict(days_ago=3, author="Carol Diaz", email="carol@example.com",
         message="docs: add README", writes={"README.md": DEMO_README}),
]


def _run(args, cwd, env=None):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True, env=env)


def build_demo_repo(output_dir: Path) -> None:
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    _run(["git", "init", "-q"], cwd=output_dir)
    _run(["git", "config", "user.name", "Demo Bot"], cwd=output_dir)
    _run(["git", "config", "user.email", "demo@example.com"], cwd=output_dir)

    for commit in COMMITS:
        for relative_path, content in commit["writes"].items():
            file_path = output_dir / relative_path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content)
            _run(["git", "add", relative_path], cwd=output_dir)

        date = (datetime.now(timezone.utc) - timedelta(days=commit["days_ago"])).strftime("%Y-%m-%dT%H:%M:%S%z")
        env = {
            **os.environ,
            "GIT_AUTHOR_NAME": commit["author"], "GIT_AUTHOR_EMAIL": commit["email"], "GIT_AUTHOR_DATE": date,
            "GIT_COMMITTER_NAME": commit["author"], "GIT_COMMITTER_EMAIL": commit["email"], "GIT_COMMITTER_DATE": date,
        }
        _run(["git", "commit", "-q", "-m", commit["message"]], cwd=output_dir, env=env)

    print(f"Demo repo built at {output_dir} — {len(COMMITS)} commits.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    build_demo_repo(args.output)
