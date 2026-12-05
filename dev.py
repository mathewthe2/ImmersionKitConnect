import importlib
import pkgutil
import sys

import immersionkitconnect


def reload_addon():
    package = immersionkitconnect

    # Find all loaded submodules belonging to the add-on
    modules = [
        name
        for name in sys.modules
        if name.startswith(package.__name__ + ".")
    ]

    # Reload deepest modules first
    modules.sort(
        key=lambda name: name.count("."),
        reverse=True,
    )

    for name in modules:
        importlib.reload(sys.modules[name])

    # Reload the root package
    importlib.reload(package)

    print("ImmersionKit Connect reloaded!")