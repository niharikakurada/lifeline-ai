
"""Offline emergency reference catalogue for demonstration."""

import json
from pathlib import Path


CATALOGUE_PATH = (
    Path(__file__).resolve().parent.parent
    / "config"
    / "emergency_conditions.json"
)


def load_catalogue():
    """Load the local emergency reference catalogue."""
    with CATALOGUE_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def get_categories():
    """Return available concern categories."""
    catalogue = load_catalogue()
    return catalogue.get("categories", [])


def get_category_by_id(category_id):
    """Find a reference category by its ID."""
    for category in get_categories():
        if category["id"] == category_id:
            return category

    return None


def get_catalogue_status():
    """Return catalogue metadata."""
    catalogue = load_catalogue()

    return {
        "version": catalogue.get("version"),
        "status": catalogue.get("status"),
        "clinical_validation": catalogue.get(
            "clinical_validation", False
        ),
        "total_categories": len(
            catalogue.get("categories", [])
        ),
    }
