import argparse
from collections.abc import Collection

from .api import CliApi


def cli(
    inventory: str | None = None,
    limit: Collection[str] = [],
    connect: Collection[str] = [],
) -> CliApi:
    """
    Cli helper to setup the ``CliApi``
    :param inventory: The default inventory file name, can be override by the `ìnventory` argument.
    :param limit: Restrict the inventory to only a subset of hosts, further limited with `--limit` argument.
    :param connect: A subset of ``pyinfra.api.host.Host`` from which to retrieve facts but not included in default operations.
    """

    parser = argparse.ArgumentParser(prog="pyinfra-cli-api")
    if inventory:
        parser.add_argument("inventory", nargs="?", type=str, default=inventory, help="Inventory file")
    else:
        parser.add_argument("inventory", type=str, help="Inventory file, override the `inventory` parameter")

    parser.add_argument("--limit", nargs="*", type=str, default=[], help="Further restrict the target hosts by name and group name.")
    parser.add_argument("--tags", nargs="*", type=str, default=[], help="Restrict the operations.")
    parser.add_argument("--debug-inventory", action="store_true", help="Display the inventory.")
    parser.add_argument("-y", "--run-without-confirmation", action="store_true", help="Run without confirmation")
    args = parser.parse_args()

    state = CliApi(
        inventory=args.inventory,
        limit=limit,
        sub_limit=args.limit,
        connect=connect,
        debug_inventory=args.debug_inventory,
        run_without_confirmation=args.run_without_confirmation,
        tags=args.tags,
    )
    state.connect()
    return state
