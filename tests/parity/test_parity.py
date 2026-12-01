"""py3 driver must behave exactly like the shipped py2.7 driver (master, 4.4.0).

Both run as real driver processes against the same emulated Rome (SSH or Telnet,
built from the captured outputs in tests/w2w_rome); every L1 response and the CLI
command stream the switch received must match.

Needs the baseline checked out and a py2.7 env with the 4.4.0 packages:
    git worktree add ../rome-master origin/master
    ROME_PY27=<py2.7 python>  (default .venv27)
Skipped when either is missing. Point ROME_PY3/ROME_SRC at an installed release
(Drivers/cloudshell-L1-w2w-rome) to test the zip instead of the repo.
"""

from __future__ import annotations

import os
import re
import sys

import pytest

from tests.parity.l1_harness import REPO, Run

PY27 = os.environ.get(
    "ROME_PY27", os.path.join(REPO, ".venv27", "Scripts", "python.exe")
)
BASELINE = os.environ.get("ROME_BASELINE", os.path.join(REPO, "..", "rome-master"))
NEW_PY = os.environ.get("ROME_PY3", sys.executable)
NEW_SRC = os.environ.get("ROME_SRC", REPO)

pytestmark = pytest.mark.skipif(
    not (os.path.isfile(PY27) and os.path.isdir(os.path.join(BASELINE, "w2w_rome"))),
    reason="py2.7 baseline driver not available",
)

ADDRESS = "127.0.0.1:A"  # host:matrix


def p(port: str) -> str:
    return f"{ADDRESS}/1/{port}"


SCENARIO = [
    ("Login", [("Address", ADDRESS), ("User", "admin"), ("Password", "wrong")]),
    ("Login", [("Address", ADDRESS), ("User", "admin"), ("Password", "admin")]),
    ("GetResourceDescription", [("Address", ADDRESS)]),
    ("GetStateId", []),
    ("SetStateId", [("StateId", "cs-sync-42")]),
    ("MapBidi", [("MapPort_A", p("003")), ("MapPort_B", p("004"))]),
    ("MapUni", [("SrcPort", p("005")), ("DstPort", p("006"))]),
    ("GetResourceDescription", [("Address", ADDRESS)]),
    (
        "MapBidi",
        [("MapPort_A", p("003")), ("MapPort_B", p("004"))],
    ),  # already connected
    ("MapBidi", [("MapPort_A", p("003")), ("MapPort_B", p("007"))]),  # 003 is busy
    ("MapClear", [("MapPort", p("003"))]),
    ("MapClearTo", [("SrcPort", p("005")), ("DstPort", p("006"))]),
    ("MapClear", [("MapPort", p("008"))]),  # not connected
    ("MapTap", [("SrcPort", p("001")), ("DstPort", p("002"))]),
    (
        "SetSpeedManual",
        [
            ("SrcPort", p("001")),
            ("DstPort", p("002")),
            ("Speed", "1"),
            ("Duplex", "full"),
        ],
    ),
    ("GetAttributeValue", [("Address", p("001")), ("Attribute", "Port Speed")]),
    (
        "SetAttributeValue",
        [("Address", p("001")), ("Attribute", "Port Speed"), ("Value", "1")],
    ),
    ("GetResourceDescription", [("Address", ADDRESS)]),
]
VARIANTS = {"ssh": [], "telnet": ["--telnet"]}
SCENARIOS = dict.fromkeys(VARIANTS, SCENARIO)


def _py2_log(log: str) -> str:
    """py2 errors are str(('Class', 'msg')); py3 drops the tuple dump."""
    m = re.fullmatch(r"\('\w+', '(.*)'\)", log)
    return m.group(1) if m else log


def _same(old: dict, new: dict) -> bool:
    return old == new or dict(old, Log=_py2_log(old.get("Log", ""))) == new


_cache: dict = {}


def results(which: str, variant: str):
    key = (which, variant)
    if key not in _cache:
        python, src = (PY27, BASELINE) if which == "old" else (NEW_PY, NEW_SRC)
        with Run(python, src, VARIANTS[variant]) as run:
            responses = [run.send(n, *prm) for n, prm in SCENARIOS[variant]]
            _cache[key] = (responses, run.switch_commands(), run.workdir)
    return _cache[key]


@pytest.mark.parametrize("variant", SCENARIOS)
def test_responses_match_py2_driver(variant):
    old, _, old_dir = results("old", variant)
    new, _, new_dir = results("new", variant)
    steps = SCENARIOS[variant]
    diffs = [
        f"step {i}: {steps[i][0]}\n  py2: {o}\n  py3: {n}"
        for i, (o, n) in enumerate(zip(old, new))
        if not _same(o, n)
    ]
    assert not diffs, f"logs: {old_dir} vs {new_dir}\n" + "\n".join(diffs)


@pytest.mark.parametrize("variant", SCENARIOS)
def test_switch_receives_same_commands(variant):
    _, old, _ = results("old", variant)
    _, new, _ = results("new", variant)
    assert new == old


def test_baseline_is_not_trivially_failing():
    """Guard: if the baseline itself fails everything, parity proves nothing."""
    old, cmds, _ = results("old", "ssh")
    assert [r["success"] for r in old[1:3]] == ["true", "true"]
    assert old[5]["success"] == "true"
    assert "connection create A3 to A4" in cmds
