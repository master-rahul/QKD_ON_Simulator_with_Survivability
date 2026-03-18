# src/core/utils/path_loader.py

import json
import os


def load_paths(filename="./paths/all_simple_paths.json"):
    """
    Load precomputed simple paths from JSON file.

    Expected JSON format:
    {
        "0-1": [[0,1], [0,4,1]],
        "1-3": [[1,3], [1,0,3]]
    }

    Returns:
        dict[(int, int)] -> list[list[int]]
    """

    if not os.path.exists(filename):
        raise FileNotFoundError(f"Path file not found: {filename}")

    with open(filename, "r") as f:
        raw = json.load(f)

    path_dict = {}

    for key, paths in raw.items():
        try:
            src, dst = map(int, key.split("-"))
        except ValueError:
            raise ValueError(f"Invalid key format in path file: {key}")

        # Defensive copy to avoid accidental mutation
        path_dict[(src, dst)] = [list(p) for p in paths]

    return path_dict