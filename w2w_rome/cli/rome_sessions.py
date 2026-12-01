from __future__ import annotations

from typing import TYPE_CHECKING

from cloudshell.cli.session.ssh_session import SSHSession
from cloudshell.cli.session.telnet_session import TelnetSession

if TYPE_CHECKING:
    from logging import Logger

# cli 6 passes logger to all of these; the 2023 port dropped it and broke every session


class RomeTelnetSession(TelnetSession):
    def __init__(
        self, host: str, username: str, password: str, *args, **kwargs
    ) -> None:
        super().__init__(host, username, password, *args, **kwargs)
        self.full_buffer = ""

    def _receive(self, timeout: float | int, logger: Logger) -> str:
        data = super()._receive(timeout, logger)
        self.full_buffer += data
        return data

    def _connect_actions(self, prompt: str, logger: Logger) -> None:
        action_map = {
            r"[Ll]ogin:|[Uu]ser:|[Uu]sername:": lambda s, lg: s.send_line(
                s.username, lg
            ),
            r"[Pp]assword:": lambda s, lg: s.send_line(s.password, lg),
        }
        error_map = {r"[Ii]nvalid": "Username or Password invalid"}
        self.hardware_expect(
            None,
            expected_string=prompt,
            timeout=self._timeout,
            logger=logger,
            action_map=action_map,
            error_map=error_map,
        )
        self._on_session_start(logger)


class RomeSSHSession(SSHSession):
    def __init__(
        self, host: str, username: str, password: str, *args, **kwargs
    ) -> None:
        super().__init__(host, username, password, *args, **kwargs)
        self.full_buffer = ""

    def _receive(self, timeout: float | int, logger: Logger) -> str:
        data = super()._receive(timeout, logger)
        self.full_buffer += data
        return data
