"""Custom JSON encoder for handling UUID and Decimal objects."""

import json
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any


class CustomJSONEncoder(json.JSONEncoder):
    """Custom JSON encoder that handles UUID, Decimal, and datetime objects."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, uuid.UUID):
            return str(obj)
        elif isinstance(obj, Decimal):
            return float(obj)
        elif isinstance(obj, datetime | date):
            return obj.isoformat()
        return super().default(obj)


def safe_json_dumps(obj: Any, **kwargs: Any) -> str:
    """Safe JSON dumps using custom encoder."""
    return json.dumps(obj, cls=CustomJSONEncoder, **kwargs)


def safe_json_loads(s: str, **kwargs: Any) -> Any:
    """Safe JSON loads (standard json.loads)."""
    return json.loads(s, **kwargs)
