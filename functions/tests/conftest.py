"""Test configuration and fixtures for functions tests."""

import pytest
import sys
from pathlib import Path

# Add functions directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))
