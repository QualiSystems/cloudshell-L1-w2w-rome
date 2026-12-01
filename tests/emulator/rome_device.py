"""Wave2Wave Rome CLI emulator built from the captured outputs in tests/w2w_rome.

The port table starts as the captured matrix A "port show"; connect/disconnect
rewrite it with the same helpers the unit tests use, so state stays in the real
device format. Same interface as the MRV emulator's device for ssh_server.py.
"""

from __future__ import annotations

import copy
import random
import re

from tests.w2w_rome.base import PORT_SHOW_MATRIX_A, SHOW_BOARD
from tests.w2w_rome.test_connectivity import (
    CONNECTION_PENDING_EMPTY,
    set_port_connected,
    set_port_disconnected,
)

PROMPT_TEXT = "ROME[OPER]#"

random.seed(0)  # SubPort.table_view() draws a random Counter; keep runs comparable


def _body(captured: str) -> str:
    """Captured output without the echoed command line and the trailing prompt."""
    lines = captured.replace("\r\n", "\n").split("\n")
    if lines and lines[0].startswith("ROME["):
        lines = lines[1:]
    while lines and (not lines[-1].strip() or lines[-1].strip().startswith("ROME[")):
        lines.pop()
    return "\n".join(line.rstrip() for line in lines)


def _sub_ports(name: str) -> list[tuple[str, str]]:
    """'A3' -> [('E3', 'W3')]; 'E3' -> [('E3', None)]; 'W3' -> [(None, 'W3')]."""
    m = re.fullmatch(r"([A-Z])(\d+)", name)
    if not m:
        raise ValueError(name)
    letter, num = m.groups()
    if letter == "E":
        return [(f"E{num}", None)]
    if letter == "W":
        return [(None, f"W{num}")]
    return [(f"E{num}", f"W{num}")]


class RomeDevice:
    def __init__(self, password: str = "admin", **_):
        self.password = password
        self.state = {"port_show": _body(PORT_SHOW_MATRIX_A)}  # shared by sessions
        self.pending_password = False
        self.login_stage = None

    def new_session(self) -> RomeDevice:
        session = copy.copy(self)
        session.pending_password = False
        session.login_stage = None
        return session

    @property
    def secret_input(self) -> bool:
        return self.login_stage == "password"

    @property
    def prompt(self) -> str:
        if self.login_stage == "username":
            return "Username: "
        if self.login_stage == "password":
            return "Password: "
        return f"{PROMPT_TEXT} "

    def _set(self, fn, *args):
        self.state["port_show"] = fn(*args, self.state["port_show"])

    def handle(self, line: str) -> str:
        if self.login_stage == "username":
            self.login_stage = "password"
            return ""
        if self.login_stage == "password":
            self.login_stage = None if line == self.password else "username"
            return "" if self.login_stage is None else "Login incorrect"

        cmd = line.strip()
        if not cmd:
            return ""
        if cmd == "show board":
            return _body(SHOW_BOARD)
        if cmd == "port show":
            return self.state["port_show"]
        if cmd == "connection show pending":
            return _body(CONNECTION_PENDING_EMPTY)
        m = re.fullmatch(r"connection (create|disconnect) (\w+) (?:to|from) (\w+)", cmd)
        if not m:
            return "ERROR - unknown command"
        op, a, b = m.groups()
        (a_e, a_w), (b_e, b_w) = _sub_ports(a)[0], _sub_ports(b)[0]
        if a_w and b_w:  # logical ports: both directions
            pairs = [(a_e, b_w), (b_e, a_w)]
        else:
            pairs = [(a_e or b_e, a_w or b_w)]
        verb = "CONNECTING" if op == "create" else "DISCONNECTING"
        out = [
            f"OK - request added to pending queue ({a}-{b})",
            f"08-06-2019 09:01 {verb}...",
        ]
        for e, w in pairs:
            try:
                if op == "create":
                    self._set(set_port_connected, e, w)
                else:
                    self._set(set_port_disconnected, e)
            except ValueError as err:
                return f"ERROR - {err}"
            kind = "connect" if op == "create" else "disconnect"
            out.append(
                "08-06-2019 09:01 CONNECTION OPERATION SUCCEEDED:"
                f"{e}[1A{e}]<->{w}[1A{w}] OP:{kind}"
            )
        if op == "create":
            out.append(f"08-06-2019 09:01 Connection {a}<->{b} completed successfully")
        return "\n".join(out)
