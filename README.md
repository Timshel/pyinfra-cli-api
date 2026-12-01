[![PyPI version](https://img.shields.io/pypi/v/pyinfra-cli-api.svg?color=blue)](https://pypi.org/project/pyinfra-cli-api)
[![pdoc](https://img.shields.io/badge/pdoc-pdoc.svg)](https://timshel.github.io/pyinfra-cli-api)

A library helper to use [pyinfra-cli](https://docs.pyinfra.com/en/3.x/cli.html) but with additional features.

Coming from `Ansible` I missed :

- Restricting hosts at the `playbook`/`deploy` level.
- Running an operation on a specific/different host (`delegate_to`)
- Tags support to filter operations

The idea is to initialize the `cli` in the `deploy` allowwing to directly pass some configurations.

```python
from pyinfra.operations import files
from pyinfra_cli_api import cli

state = cli(
    inventory="inventory.py"
)

state.add_op(
    files.directory,
    tags=["setup"],
    name=f"Create basedir {basedir}",
    path=basedir,
    mode="755",
    present=True,
)

state.run()
```

Can then be run with:

``` bash
> python deploy.py --help
usage: pyinfra_cli_api [-h] [--limit [LIMIT ...]] [--tags [TAGS ...]] [--debug-inventory] [-y] [inventory]

positional arguments:
  inventory             Inventory file, override the `inventory` parameter

options:
  -h, --help            show this help message and exit
  --limit [LIMIT ...]   Further restrict the target hosts by name and group name.
  --tags [TAGS ...]     Restrict the operations.
  --debug-inventory     Display the inventory.
  -y, --yes             Run without confirmation
```

## Restricting hosts at the `playbook`/`deploy` level.

A limit parameter can be passed on initialization.

```python
from pyinfra_cli_api import cli

state = cli(
    limit=["dedi-nginx"]
)
```

The cli still support the `--limit` parameter to further restrict it if needed.

## Running an operation on a specific/different host (`delegate_to`)

A separate `connect` parameter can be specified to retrieve the host facts (host need to be defined in the inventory).
When adding an operation the host can be specified instead of the default one defined by the `limit`.

```python
from pyinfra.operations import files
from pyinfra_cli_api import cli

state = cli(
    limit=["nginx"],
    connect=["@local"],
)

local = state.get_host("@local")

state.add_op(
    files.download,
    tags=["setup"],
    name="Download Ketesa",
    src=f"https://github.com/etkecc/ketesa/releases/download/{ketesa_version}/ketesa.tar.gz",
    dest=f"{local_tmp}/ketesa-{ketesa_version}.tar.gz",
    host=[local],
)
```

## Tags support to filter operations

When adding an operation tags can be defined. If the `--tags` cli parameter is used then only operations with a matching tag will be considered.
