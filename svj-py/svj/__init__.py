"""
SVJ — Standard Vehicle JSON parser and toolkit.

Load, validate, query, and export SVJ vehicle dynamics files.
"""

__version__ = "0.4.0"

# The specification version this library implements. The package has its own version (semantic: a 0.x minor for new
# features, a patch for fixes); the two move independently. A test keeps SPEC_VERSION equal to the schema's newest version.
SPEC_VERSION = "0.122.1"

from svj.vehicle import Vehicle, canonical_station, is_station, station_axle
from svj.loader import load, loads
from svj.validator import validate

__all__ = ["Vehicle", "load", "loads", "validate", "canonical_station", "is_station", "station_axle", "__version__", "SPEC_VERSION"]
