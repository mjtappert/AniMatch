"""AnimeMatch's MediaFlo metadata adapter: offers each provider to MediaFlo as one of the plugin's SOURCES.

The provider code lives in providers/ (one module per source) and the pieces they share in shared/. MediaFlo loads
this file by path, so the two packages are loaded here under names of their own, which no other plugin's modules can
clash with.

Every registered provider is one of the plugin's SOURCES; MediaFlo knows each as "animematch.<key>" and calls its
client(host) with a host whose data_folder and memory are shared by the whole plugin.
"""

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _package(name, folder):
    """Load the package in `folder` as `name`, fresh each time this adapter is loaded."""
    for module in [module for module in sys.modules if module == name or module.startswith(name + ".")]:
        del sys.modules[module]
    spec = importlib.util.spec_from_file_location(name, folder / "__init__.py", submodule_search_locations=[str(folder)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_package("animematch_shared", HERE / "shared")
providers = _package("animematch_providers", HERE / "providers")

# Each provider class has the attributes MediaFlo reads from a source (NAME, KINDS, SITE, ATTRIBUTION, LOGO,
# LOGO_DARK, FIELDS, UNIQUE_ID, title_url, client), so the class itself is the entry.
SOURCES = dict(providers.PROVIDERS)
