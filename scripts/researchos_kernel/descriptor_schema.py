"""The subset of JSON Schema the v2 descriptor contract declares. One owner for the descriptor shape."""

from __future__ import annotations

import json
import re


def violations(value, schema: dict, where: str = "") -> list:
    """What ``value`` breaks of ``schema``, one line each; empty when it fits."""
    at = f" at {where}" if where else ""
    if "const" in schema and value != schema["const"]:
        return [f"{where or 'value'} must be {schema['const']!r}"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{where or 'value'} must be one of {sorted(schema['enum'])}"]
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            return [f"expected an object{at}"]
        found = []
        properties = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                found.append(f"missing {key}{at}")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    found.append(f"unknown field {key}{at}")
        for key, item in value.items():
            if key in properties:
                found.extend(violations(item, properties[key], f"{where}.{key}" if where else key))
        return found
    if kind == "array":
        if not isinstance(value, list):
            return [f"expected a list{at}"]
        found = []
        if len(value) < int(schema.get("minItems", 0)):
            found.append(f"{where or 'value'} needs at least {schema['minItems']} item(s)")
        if schema.get("uniqueItems") and len(value) != len({json.dumps(item, sort_keys=True) for item in value}):
            found.append(f"{where or 'value'} must not repeat a value")
        for index, item in enumerate(value):
            found.extend(violations(item, schema.get("items", {}), f"{where}[{index}]"))
        return found
    if kind == "string":
        if not isinstance(value, str):
            return [f"expected a string{at}"]
        if len(value) < int(schema.get("minLength", 0)):
            return [f"{where or 'value'} must not be empty"]
        if "pattern" in schema and not re.match(schema["pattern"], value):
            return [f"{where or 'value'} must match {schema['pattern']}"]
        return []
    if kind == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            return [f"expected an integer{at}"]
        if "minimum" in schema and value < schema["minimum"]:
            return [f"{where or 'value'} must be at least {schema['minimum']}"]
        return []
    if kind == "boolean" and not isinstance(value, bool):
        return [f"expected a boolean{at}"]
    return []
