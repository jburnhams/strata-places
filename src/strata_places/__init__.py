"""strata-places: browse journeys and places from a location history."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("strata-places")  # pyproject.toml is the one place the version lives
except PackageNotFoundError:
    __version__ = "0+unknown"  # running from a source tree that was never installed
