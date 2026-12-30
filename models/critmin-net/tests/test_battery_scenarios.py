"""The battery scenario set's design and its cost measure (scripts/battery_scenarios.py). No solver needed."""
import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


BS = _script("battery_scenarios")


def test_every_combination_is_run_once():
    names = [BS.name_of(s) for s in BS.runs()]
    assert len(names) == len(set(names)) == 288
    assert set(BS.AXES["persistence"]) == {"nooffsets", "fade2030", "kept"}
    assert BS.AXES["persistence"]["nooffsets"] == {"fit": False}      # no offsets: nothing to fade or keep


def test_floor_penalties_are_named_apart_from_what_a_run_costs():
    r = dict(resource_cost=1000.0, value=5000.0, floor_short={(("refine", "Li"), 2024): 2.0, (("cell", "cell"), 2025): 1.08})
    c = BS.costs(r)
    assert c["floor_penalty"] == pytest.approx(100 * 2 + 100 * 1)     # 1.08 a year on, at 8%
    assert c["floor_short"] == pytest.approx(3.08)
    assert (c["resource_cost"], c["value_served"]) == (1000.0, 5000.0)
    assert BS.costs(r, {"floor_penalty": 50.0})["floor_penalty"] == pytest.approx(150)
