import inspect
import logging
import sys

from collections.abc import Callable, Collection, Iterable
from rich.prompt import Confirm

from pyinfra import logger
from pyinfra.context import ctx_host, ctx_state

from pyinfra.api import Config, Inventory, State
from pyinfra.api.connect import connect_all, disconnect_all
from pyinfra.api.host import Host
from pyinfra.api.operations import run_ops
from pyinfra.api.output import set_echo, set_formatter
from pyinfra.api.state import StateStage

from pyinfra_cli.cli import _get_inventory_pattern_matches
from pyinfra_cli.console import console, echo, format_text
from pyinfra_cli.inventory import make_inventory_from_files
from pyinfra_cli.log import LogHandler, LogFormatter
from pyinfra_cli.prints import (
    print_inventory,
    print_meta,
    print_results,
)


def _setup_logging(global_log_level, pyinfra_log_level):
    set_formatter(format_text)
    set_echo(echo)

    logging.basicConfig(level=global_log_level)

    handler = LogHandler()
    formatter = LogFormatter()
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.propagate = False
    logger.setLevel(pyinfra_log_level)


def _host_limit(inventory: Inventory, limit: Collection[Host] | None, patterns: Collection[str], connect: Collection[str], option_name: str):
    if patterns:
        hosts = _get_inventory_pattern_matches(inventory, [*patterns, *connect], option_name)
        return list(set(limit) & set(hosts)) if isinstance(limit, Collection) else hosts
    else:
        return limit


class CliApi:
    _connect: set[str]
    _run_without_confirmation: bool
    _tags: set[str]

    state: State

    def __init__(
        self,
        inventory: str,
        limit: Collection[str] = [],
        sub_limit: Collection[str] = [],
        connect: Collection[str] = [],
        debug_inventory: bool = False,
        run_without_confirmation: bool = False,
        tags: Collection[str] = [],
        global_log_level=logging.WARN,
        pyinfra_log_level=logging.INFO,
    ):
        """
        Load the inventory and initialize the internal ``pyinfra.state``

        :param inventory: The inventory file name
        :param limit: Restrict the inventory to only a subset of hosts
        :param sub_limit: Restrict the inventory to only a subset of hosts (applied after `limit`)
        :param connect: A subset of ``pyinfra.api.host.Host`` from which to retrieve states but not included in default operations.
        :param tags: Allow to filter operations.
        """

        self._connect = set(connect)
        self._run_without_confirmation = run_without_confirmation
        self._tags = set(tags)

        _setup_logging(global_log_level, pyinfra_log_level)

        logger.info(f"--> Loading inventory from: {inventory}")
        py_inventory = make_inventory_from_files(inventory)
        config = Config()

        initial_limit = _host_limit(py_inventory, None, limit, connect, "deploy-limit")
        initial_limit = _host_limit(py_inventory, initial_limit, sub_limit, connect, "--limit")

        self.state = State(inventory=py_inventory, config=config, initial_limit=initial_limit)

        if debug_inventory:
            print_inventory(self.state)

    def _disconnect(self):
        if self.state.initialised:
            logger.info("--> Disconnecting from hosts...")
            # Triggers any executor disconnect requirements
            disconnect_all(self.state)

    def connect(self):
        """
        Connect to the hosts to gather facts
        """
        try:
            logger.info("--> Connecting to hosts...")
            self.state.set_stage(StateStage.Connect)
            connect_all(self.state)

            logger.info("--> Preparing operation files...")
            self.state.set_stage(StateStage.Prepare)
        except:
            self._disconnect()
            raise

    def get_active_hosts(self) -> Iterable[Host]:
        """
        Return the list of ``pyinfra.api.host.Host`` on which operations will apply.
        """
        return filter(lambda h: h.name not in self._connect, self.state.inventory.get_active_hosts())

    def get_host(self, name: str) -> Host:
        return self.state.inventory.get_host(name)

    def add_op(self, op_func: Callable, *args, **kwargs):
        """
        Prepare & add an operation to ``pyinfra.state`` by executing it on all hosts.

        :param op_func (function): the operation function from one of the modules, ie ``server.user``
        :param host (Collection[Host]): Override the default operation target to only those specific hosts.
        :param tags (Collection[str]): The tags relevant to this operation, operation will be ignored if no tags match.
        :param args: passed to the operation function
        :param kwargs: passed to the operation function. If ``Callable``, invoked with the ``pyinfra.api.host.Host`` as parameter.
        """

        hosts = kwargs.pop("host", self.get_active_hosts())
        tags = kwargs.pop("tags", [])

        if self._tags and tags and not (self._tags & set(tags)):
            return {}

        with ctx_state.use(self.state):
            results = {}
            for op_host in hosts:
                with ctx_host.use(op_host):
                    resolved_args = kwargs.copy()
                    for key, value in resolved_args.items():
                        if inspect.isfunction(value):
                            resolved_args[key] = value(op_host)

                    results[op_host] = op_func(*args, **resolved_args)

        return results

    def run(self):
        """
        Compute change then if applicable run them and display the results.
        """
        try:
            if self.state.get_op_order():
                logger.info("--> Detected changes:")
                print_meta(self.state)
            else:
                logger.info("--> No change to apply")
                sys.exit(0)

            if not self._run_without_confirmation:
                if not self._do_confirm():
                    sys.exit(0)

            logger.info("--> Beginning operation run...")
            self.state.set_stage(StateStage.Execute)
            run_ops(self.state)

            logger.info("--> Results:")
            self.state.set_stage(StateStage.Disconnect)
            print_results(self.state)

        finally:
            self._disconnect()

    def _do_confirm(self) -> bool:
        console.print()
        console.print("    Detected changes displayed above, skip this step with -y")
        warning_count = self.state.get_warning_counter()
        if warning_count > 0:
            console.print(
                f"    {warning_count} warnings shown during change detection, see above",
                style="yellow",
            )
        return Confirm.ask("    Execute?", console=console, default=True)
