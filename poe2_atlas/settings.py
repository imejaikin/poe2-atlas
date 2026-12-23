"""Explicit local configuration. Importing the package never creates files."""
import os
from pathlib import Path


def location(key: str, default: Path) -> Path:
    value = os.environ.get(key)
    if not value:
        return default
    result = Path(value).expanduser()
    if not result.is_absolute():
        raise ValueError(f"{key} must be an absolute path")
    return result.resolve()


HOME = location("ATLAS_HOME", Path.home() / ".poe2-atlas")
POB = location("ATLAS_POB", HOME / "pob")
GRAPHICS = location("ATLAS_GRAPHICS", POB / "_SimpleGraphic.def.lua")
BUILD = location("ATLAS_BUILD", HOME / "build.xml")
DEMO = Path(__file__).with_name("demo.xml")
