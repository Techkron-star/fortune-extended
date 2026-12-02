#!/usr/bin/env python3
"""Generate Fortune/Looting Expanded using a local Minecraft 1.21.1 data source."""

from __future__ import annotations

import argparse
import io
import json
import math
from pathlib import Path, PurePosixPath
import sys
import zipfile
from typing import Any, Iterable


PACK_METADATA = {
    "pack": {
        "pack_format": 48,
        "description": "Fortune/Looting Expanded - Minecraft 1.21.1",
    }
}
ENCHANTMENT_LEVELS = range(1, 4)
JACKPOT_CHANCE = 0.2
TABLE_ROOT = PurePosixPath("data/minecraft/loot_table")


class BuildError(Exception):
    """Raised when source data cannot be transformed without guessing."""


def _read_directory(source: Path) -> dict[str, bytes]:
    candidates = (source / TABLE_ROOT, source / "minecraft" / "loot_table")
    root = next((path for path in candidates if path.is_dir()), None)
    if root is None:
        raise BuildError(f"No data/minecraft/loot_table directory found in {source}")

    tables: dict[str, bytes] = {}
    for kind in ("blocks", "entities"):
        for path in sorted((root / kind).rglob("*.json")):
            relative = path.relative_to(root.parent.parent.parent).as_posix()
            tables[relative] = path.read_bytes()
    return tables


def _tables_in_zip(archive: zipfile.ZipFile) -> dict[str, bytes]:
    prefix = "data/minecraft/loot_table/"
    names = [
        name
        for name in archive.namelist()
        if name.startswith(prefix)
        and name.endswith(".json")
        and len(name.split("/")) > 3
        and name.split("/")[3] in ("blocks", "entities")
    ]
    return {name: archive.read(name) for name in names}


def _version_in_zip(archive: zipfile.ZipFile) -> str | None:
    try:
        data = json.loads(archive.read("version.json"))
    except (KeyError, json.JSONDecodeError):
        return None
    version = data.get("id")
    return version if isinstance(version, str) else None


def _read_archive(source: Path) -> dict[str, bytes]:
    try:
        archive = zipfile.ZipFile(source)
    except (OSError, zipfile.BadZipFile) as exc:
        raise BuildError(f"Could not read Minecraft jar/zip: {source}") from exc

    with archive:
        version = _version_in_zip(archive)
        if version and version != "1.21.1":
            raise BuildError(f"Expected Minecraft 1.21.1 data, found {version}")
        tables = _tables_in_zip(archive)
        if tables:
            return tables

        nested_jars = [
            name for name in archive.namelist()
            if name.lower().endswith(".jar")
        ]
        for name in nested_jars:
            try:
                nested_bytes = archive.read(name)
                with zipfile.ZipFile(io.BytesIO(nested_bytes)) as nested:
                    version = _version_in_zip(nested)
                    if version and version != "1.21.1":
                        continue
                    tables = _tables_in_zip(nested)
                    if tables:
                        return tables
            except (KeyError, zipfile.BadZipFile):
                continue

    raise BuildError(
        "No vanilla block/entity loot tables found; provide a 1.21.1 jar "
        "or extracted data directory."
    )


def read_vanilla_tables(source: Path) -> dict[str, bytes]:
    if not source.exists():
        raise BuildError(f"Input does not exist: {source}")
    return _read_directory(source) if source.is_dir() else _read_archive(source)


def _is_fortune_condition(condition: Any) -> bool:
    if isinstance(condition, list):
        return any(_is_fortune_condition(value) for value in condition)
    if not isinstance(condition, dict):
        return False
    if (
        condition.get("condition") == "minecraft:table_bonus"
        and condition.get("enchantment") == "minecraft:fortune"
    ):
        return True
    return any(_is_fortune_condition(value) for value in condition.values())


def _max_provider(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, dict):
        raise BuildError(f"Unsupported loot number provider: {value!r}")
    provider_type = value.get("type")
    if provider_type == "minecraft:uniform":
        maximum = value.get("max")
    elif provider_type == "minecraft:constant":
        maximum = value.get("value")
    else:
        raise BuildError(f"Unsupported loot number provider: {value!r}")
    if not isinstance(maximum, (int, float)):
        raise BuildError(f"Invalid maximum in loot number provider: {value!r}")
    return float(maximum)


def _max_count_after_limit(count: int, function: dict[str, Any]) -> int:
    limit = function.get("limit", {})
    minimum = limit.get("min")
    maximum = limit.get("max")
    if minimum is not None:
        count = max(count, math.floor(_max_provider(minimum)))
    if maximum is not None:
        count = min(count, math.floor(_max_provider(maximum)))
    return count


def _java_round(value: float) -> int:
    return math.floor(value + 0.5)


def _apply_bonus_maximum(count: int, function: dict[str, Any], level: int) -> int:
    formula = function.get("formula")
    parameters = function.get("parameters", {})
    if formula == "minecraft:ore_drops":
        return max(1, count + level)
    if formula == "minecraft:uniform_bonus_count":
        multiplier = parameters.get("bonusMultiplier", 1)
        if not isinstance(multiplier, (int, float)):
            raise BuildError(f"Invalid uniform bonus multiplier: {function!r}")
        return count + math.floor(level * multiplier)
    if formula == "minecraft:binomial_with_bonus_count":
        extra = parameters.get("extra", 1)
        if not isinstance(extra, (int, float)):
            raise BuildError(f"Invalid binomial bonus amount: {function!r}")
        return count + math.floor(level * extra)
    raise BuildError(f"Unsupported Fortune formula: {function!r}")


def maximum_count(functions: Iterable[dict[str, Any]], level: int) -> int:
    count = 1
    for function in functions:
        function_type = function.get("function")
        if function_type == "minecraft:set_count":
            amount = math.floor(_max_provider(function.get("count")))
            count = count + amount if function.get("add", False) else amount
        elif function_type == "minecraft:apply_bonus":
            count = _apply_bonus_maximum(count, function, level)
        elif function_type == "minecraft:enchanted_count_increase":
            count += _java_round(_max_provider(function.get("count", 1)) * level)
            limit = function.get("limit")
            if isinstance(limit, int) and limit > 0:
                count = min(count, limit)
        elif function_type == "minecraft:limit_count":
            count = _max_count_after_limit(count, function)
        elif function_type not in {
            "minecraft:explosion_decay",
            "minecraft:furnace_smelt",
            "minecraft:set_potion",
        }:
            raise BuildError(
                f"Cannot determine maximum for loot function {function_type!r}."
            )
        if count < 0:
            count = 0
    return count


def _has_enchantment_function(
    functions: Iterable[dict[str, Any]], function_type: str, enchantment: str
) -> bool:
    return any(
        function.get("function") == function_type
        and function.get("enchantment") == enchantment
        for function in functions
    )


def _enchantment_condition(kind: str, enchantment: str, level: int) -> dict[str, Any]:
    enchantment_match = {
        "enchantments": enchantment,
        "levels": {"min": level, "max": level},
    }
    if kind == "blocks":
        return {
            "condition": "minecraft:match_tool",
            "predicate": {
                "predicates": {"minecraft:enchantments": [enchantment_match]}
            },
        }
    return {
        "condition": "minecraft:entity_properties",
        "entity": "attacker",
        "predicate": {
            "equipment": {
                "mainhand": {
                    "predicates": {"minecraft:enchantments": [enchantment_match]}
                }
            }
        },
    }


def _constant_count_function(
    count: int, conditions: list[dict[str, Any]], *, add: bool
) -> dict[str, Any]:
    return {
        "function": "minecraft:set_count",
        "add": add,
        "count": {
            "type": "minecraft:uniform",
            "min": float(count),
            "max": float(count),
        },
        "conditions": conditions,
    }


def _entry_is_item(entry: dict[str, Any]) -> bool:
    return entry.get("type") == "minecraft:item"


def _transform_entry(
    entry: dict[str, Any],
    *,
    kind: str,
    later_functions: list[dict[str, Any]],
    moved_functions: list[dict[str, Any]],
    inherited_conditions: list[dict[str, Any]],
) -> int:
    own_functions = entry.get("functions", [])
    if not isinstance(own_functions, list):
        raise BuildError("Loot entry functions must be an array.")

    entry_conditions = entry.get("conditions", [])
    if not isinstance(entry_conditions, list):
        raise BuildError("Loot entry conditions must be an array.")
    conditions = inherited_conditions + entry_conditions

    if _entry_is_item(entry):
        functions = own_functions + later_functions
        fortune = (
            _has_enchantment_function(
                functions, "minecraft:apply_bonus", "minecraft:fortune"
            )
            or _is_fortune_condition(conditions)
            or any(
                _is_fortune_condition(function.get("conditions", []))
                for function in functions
            )
        )
        looting = _has_enchantment_function(
            functions,
            "minecraft:enchanted_count_increase",
            "minecraft:looting",
        )
        if not fortune and not looting:
            return 0

        additions: list[dict[str, Any]] = []
        targets = []
        if fortune:
            targets.append("minecraft:fortune")
        if looting:
            targets.append("minecraft:looting")

        for enchantment in targets:
            for level in ENCHANTMENT_LEVELS:
                enchantment_check = _enchantment_condition(
                    kind, enchantment, level
                )
                additions.append(
                    _constant_count_function(
                        level, [enchantment_check], add=True
                    )
                )

                vanilla_max = maximum_count(functions, level)
                jackpot_total = vanilla_max + math.ceil(vanilla_max * JACKPOT_CHANCE)
                jackpot_conditions = [
                    enchantment_check,
                    {
                        "condition": "minecraft:random_chance",
                        "chance": JACKPOT_CHANCE,
                    },
                ]
                additions.append(
                    _constant_count_function(
                        jackpot_total, jackpot_conditions, add=False
                    )
                )

        entry["functions"] = own_functions + moved_functions + additions
        return len(additions)

    children = entry.get("children")
    if isinstance(children, list):
        if own_functions and _leaf_entry_types(children) != {"minecraft:item"}:
            raise BuildError(
                "Cannot safely move functions through a group containing "
                "non-item entries."
            )
        total = 0
        child_later_functions = own_functions + later_functions
        child_moved_functions = own_functions + moved_functions
        child_conditions = conditions
        for child in children:
            if not isinstance(child, dict):
                raise BuildError("Loot entry children must be objects.")
            total += _transform_entry(
                child,
                kind=kind,
                later_functions=child_later_functions,
                moved_functions=child_moved_functions,
                inherited_conditions=child_conditions,
            )
        if own_functions:
            entry.pop("functions", None)
        return total

    return 0


def transform_table(data: dict[str, Any], kind: str) -> int:
    table_functions = data.get("functions", [])
    if not isinstance(table_functions, list):
        raise BuildError("Loot table functions must be an array.")
    changed = 0
    pools = data.get("pools", [])
    if not isinstance(pools, list):
        raise BuildError("Loot table pools must be an array.")

    for pool in pools:
        pool_functions = pool.get("functions", [])
        pool_conditions = pool.get("conditions", [])
        if not isinstance(pool_functions, list) or not isinstance(pool_conditions, list):
            raise BuildError("Loot pool functions and conditions must be arrays.")

        move_pool_functions = any(
            function.get("function") == "minecraft:apply_bonus"
            and function.get("enchantment") == "minecraft:fortune"
            for function in pool_functions
        )
        later_functions = pool_functions + table_functions
        moved_functions: list[dict[str, Any]] = []
        if move_pool_functions:
            leaf_types = _leaf_entry_types(pool.get("entries", []))
            if leaf_types != {"minecraft:item"}:
                raise BuildError(
                    "Cannot safely move Fortune pool functions through "
                    "non-item entries."
                )
            moved_functions = pool_functions
            later_functions = pool_functions + table_functions
        else:
            later_functions = pool_functions + table_functions

        entries = pool.get("entries", [])
        if not isinstance(entries, list):
            raise BuildError("Loot pool entries must be an array.")
        for entry in entries:
            if not isinstance(entry, dict):
                raise BuildError("Loot pool entries must be objects.")
            changed += _transform_entry(
                entry,
                kind=kind,
                later_functions=later_functions,
                moved_functions=moved_functions,
                inherited_conditions=pool_conditions,
            )

        if move_pool_functions:
            pool.pop("functions", None)

    if changed:
        return changed
    return 0


def _leaf_entry_types(entries: list[dict[str, Any]]) -> set[str]:
    result: set[str] = set()
    for entry in entries:
        children = entry.get("children")
        if isinstance(children, list):
            result.update(_leaf_entry_types(children))
        else:
            result.add(entry.get("type", ""))
    return result


def build_files(tables: dict[str, bytes]) -> dict[str, bytes]:
    output: dict[str, bytes] = {}
    transformed_tables = 0
    for path, content in sorted(tables.items()):
        relative = PurePosixPath(path)
        if not (
            len(relative.parts) >= 5
            and relative.parts[0:3] == ("data", "minecraft", "loot_table")
            and relative.parts[3] in ("blocks", "entities")
            and relative.suffix == ".json"
        ):
            continue
        try:
            data = json.loads(content)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise BuildError(f"Invalid vanilla JSON in {path}") from exc
        kind = relative.parts[3]
        changed = transform_table(data, kind)
        if changed:
            transformed_tables += 1
            output[relative.as_posix()] = (
                json.dumps(data, indent=2, ensure_ascii=False) + "\n"
            ).encode("utf-8")

    if not transformed_tables:
        raise BuildError("No Fortune/Looting-responsive block or entity tables found.")
    output["pack.mcmeta"] = (
        json.dumps(PACK_METADATA, indent=2, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    return output


def write_pack(output_path: Path, files: dict[str, bytes]) -> None:
    if output_path.suffix.lower() == ".zip":
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(
            output_path, "w", compression=zipfile.ZIP_DEFLATED
        ) as archive:
            for name, content in sorted(files.items()):
                archive.writestr(name, content)
        return

    if output_path.exists() and any(output_path.iterdir()):
        raise BuildError(
            f"Output directory is not empty; choose a fresh path: {output_path}"
        )
    output_path.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        destination = output_path.joinpath(*PurePosixPath(name).parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source",
        type=Path,
        help="Minecraft 1.21.1 client/server jar or extracted vanilla data directory",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".generated/fortune-looting-expanded.zip"),
        help="Output zip path or a fresh output directory",
    )
    args = parser.parse_args(argv)

    try:
        tables = read_vanilla_tables(args.source)
        files = build_files(tables)
        write_pack(args.output, files)
    except BuildError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    table_count = sum(path.endswith(".json") for path in files)
    print(f"Generated {args.output} with {table_count} vanilla loot-table overrides.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
