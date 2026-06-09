import os
import pytest
from unittest.mock import patch

def test_factory_returns_kiwi():
    with patch.dict(os.environ, {"FLIGHT_PROVIDER": "kiwi", "KIWI_API_KEY": "test"}):
        import importlib
        import provider.factory as f
        importlib.reload(f)
        p = f.get_provider()
        assert p.name == "kiwi"

def test_factory_returns_duffel():
    with patch.dict(os.environ, {"FLIGHT_PROVIDER": "duffel", "DUFFEL_ACCESS_TOKEN": "test"}):
        import importlib
        import provider.factory as f
        importlib.reload(f)
        p = f.get_provider()
        assert p.name == "duffel"

def test_factory_raises_for_unknown():
    with patch.dict(os.environ, {"FLIGHT_PROVIDER": "unknown"}):
        import importlib
        import provider.factory as f
        importlib.reload(f)
        with pytest.raises(ValueError, match="Unknown FLIGHT_PROVIDER"):
            f.get_provider()
