"""Main module for geoservice_on_azure package."""

from .utils import get_logger

# configure module logging, the same logger as the package-level logger
logger = get_logger("geoservice_on_azure", level="DEBUG", add_stream_handler=False)

    