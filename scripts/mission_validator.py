#!/usr/bin/env python3
"""
Mission Validator 
"""

import json
import math
import os
import sys

try:
    import jsonschema
    from jsonschema import validate, ValidationError
except ImportError:
    sys.exit("ERROR: jsonschema not installed.  Run:  pip3 install jsonschema")

# ── paths ──────────────────────────────────────────────────────────────────────
_HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(_HERE, "..", "schema", "mission_schema.json")

# ── TurtleBot3 Burger hard limits (from ROBOTIS spec) ─────────────────────────
TB3_MAX_LINEAR  = 0.26   # m/s
TB3_MAX_ANGULAR = 1.82   # rad/s

# ── map / safety constants ─────────────────────────────────────────────────────
MAP_RADIUS          = 10.0   # absolute coordinate bound (metres from origin)
SAFE_RADIUS         = 4.5    # warn if outside this (soft)
MIN_SPACING         = 0.10   # metres — reject duplicate/near-duplicate waypoints
MAX_LOOPS           = 10
MAX_WAYPOINTS       = 20


class ValidationResult:

    def __init__(self, valid, errors=None, warnings=None):
        self.valid    = valid
        self.errors   = errors   or []
        self.warnings = warnings or []

    def __bool__(self):
        return self.valid

    def __str__(self):
        lines = ["VALID" if self.valid else "INVALID"]
        for e in self.errors:
            lines.append(f"  ERROR:   {e}")
        for w in self.warnings:
            lines.append(f"  WARNING: {w}")
        return "\n".join(lines)


def _load_schema() -> dict:
    try:
        with open(SCHEMA_PATH) as f:
            return json.load(f)
    except FileNotFoundError:
        raise FileNotFoundError(f"Schema not found at: {SCHEMA_PATH}")


def validate_mission(mission: dict) -> ValidationResult:
   
    errors   = []
    warnings = []

    # ── 1. JSON schema ─────────────────────────────────────────────────────────
    try:
        schema = _load_schema()
        validate(instance=mission, schema=schema)
    except ValidationError as exc:
        errors.append(f"Schema: {exc.message}  (path: {list(exc.path)})")
        return ValidationResult(False, errors, warnings)

    # ── 2. Speed limits ────────────────────────────────────────────────────────
    lin = mission.get("max_linear_speed",  TB3_MAX_LINEAR)
    ang = mission.get("max_angular_speed", TB3_MAX_ANGULAR)

    if lin > TB3_MAX_LINEAR:
        errors.append(
            f"max_linear_speed {lin:.3f} m/s exceeds TurtleBot3 limit ({TB3_MAX_LINEAR} m/s)"
        )
    if ang > TB3_MAX_ANGULAR:
        errors.append(
            f"max_angular_speed {ang:.3f} rad/s exceeds TurtleBot3 limit ({TB3_MAX_ANGULAR} rad/s)"
        )

    # ── 3. Waypoint geometry ───────────────────────────────────────────────────
    waypoints = mission.get("waypoints", [])

    for i, wp in enumerate(waypoints):
        x, y = wp["x"], wp["y"]
        theta = wp.get("theta", 0.0)
        label = wp.get("label", f"wp{i}")

        # Hard bound
        if abs(x) > MAP_RADIUS or abs(y) > MAP_RADIUS:
            errors.append(
                f"Waypoint '{label}' ({x}, {y}) exceeds map bound ±{MAP_RADIUS} m"
            )
        # Soft bound (warn only)
        elif abs(x) > SAFE_RADIUS or abs(y) > SAFE_RADIUS:
            warnings.append(
                f"Waypoint '{label}' ({x}, {y}) is outside the recommended safe zone "
                f"(±{SAFE_RADIUS} m) — ensure the Gazebo world is large enough"
            )

        # Theta sanity (schema already enforces range, but belt-and-suspenders)
        if not (-math.pi - 1e-6 <= theta <= math.pi + 1e-6):
            errors.append(
                f"Waypoint '{label}' theta={theta:.4f} is outside [-π, π]"
            )

    # ── 4. Minimum spacing between consecutive waypoints ──────────────────────
    for i in range(len(waypoints) - 1):
        a, b = waypoints[i], waypoints[i + 1]
        dist = math.hypot(b["x"] - a["x"], b["y"] - a["y"])
        if dist < MIN_SPACING:
            la = a.get("label", f"wp{i}")
            lb = b.get("label", f"wp{i+1}")
            errors.append(
                f"Waypoints '{la}' and '{lb}' are {dist:.3f} m apart "
                f"(minimum {MIN_SPACING} m)"
            )

    # ── 5. Loop / count sanity ─────────────────────────────────────────────────
    loops = mission.get("loops", 1)
    if not (1 <= loops <= MAX_LOOPS):
        errors.append(f"loops={loops} is outside allowed range [1, {MAX_LOOPS}]")

    if len(waypoints) > MAX_WAYPOINTS:
        errors.append(
            f"{len(waypoints)} waypoints exceeds maximum ({MAX_WAYPOINTS})"
        )

    return ValidationResult(len(errors) == 0, errors, warnings)


# ── CLI helper ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: mission_validator.py <mission.json>")
        sys.exit(1)

    with open(sys.argv[1]) as f:
        data = json.load(f)

    result = validate_mission(data)
    print(result)
    sys.exit(0 if result.valid else 1)
