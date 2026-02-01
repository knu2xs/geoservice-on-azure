"""Useful utility functions for geoservice_on_azure."""

from ._logging import get_logger

# set up module-level logger
logger = get_logger("geoservice_on_azure.utils", level="DEBUG", add_stream_handler=False)
