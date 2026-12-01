import logging
from unittest.mock import Mock

from w2w_rome.cli.rome_cli_handler import RomeCliHandler


def test_cli_session_logs_to_driver_log():
    # without a logger cli 6 logs to "cloudshell_cli", which no driver file handler sees
    handler = RomeCliHandler()
    handler._cli = Mock()
    handler._session_types = ["SSH"]  # as in w2w_rome_runtime_config.yml
    handler._ports = {"SSH": 22}
    handler.define_session_attributes("10.0.0.1", "admin", "admin")

    handler.default_mode_service()

    args = handler._cli.get_session.call_args.args
    assert len(args) == 3, f"no logger passed to CLI.get_session: {args}"
    assert isinstance(args[2], logging.Logger)
    assert args[2].name.startswith("cloudshell.")
