import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from tools.build_datapack import (
    BuildError,
    build_files,
    maximum_count,
    read_vanilla_tables,
    transform_table,
)


def set_count(maximum):
    return {
        "function": "minecraft:set_count",
        "count": {
            "type": "minecraft:uniform",
            "min": 1.0,
            "max": float(maximum),
        },
    }


class MaximumCountTests(unittest.TestCase):
    def test_fortune_maxima_follow_vanilla_formulas(self):
        self.assertEqual(
            maximum_count(
                [
                    set_count(1),
                    {
                        "function": "minecraft:apply_bonus",
                        "enchantment": "minecraft:fortune",
                        "formula": "minecraft:ore_drops",
                    },
                ],
                3,
            ),
            4,
        )
        self.assertEqual(
            maximum_count(
                [
                    set_count(4),
                    {
                        "function": "minecraft:apply_bonus",
                        "enchantment": "minecraft:fortune",
                        "formula": "minecraft:uniform_bonus_count",
                        "parameters": {"bonusMultiplier": 2},
                    },
                ],
                3,
            ),
            10,
        )

    def test_looting_maximum_respects_limit_count(self):
        self.assertEqual(
            maximum_count(
                [
                    set_count(2),
                    {
                        "function": "minecraft:enchanted_count_increase",
                        "enchantment": "minecraft:looting",
                        "count": {
                            "type": "minecraft:uniform",
                            "min": 0.0,
                            "max": 1.0,
                        },
                    },
                    {"function": "minecraft:limit_count", "limit": {"max": 4.0}},
                ],
                3,
            ),
            4,
        )

    def test_looting_maximum_uses_vanilla_rounding_and_function_limit(self):
        self.assertEqual(
            maximum_count(
                [
                    set_count(2),
                    {
                        "function": "minecraft:enchanted_count_increase",
                        "enchantment": "minecraft:looting",
                        "count": {
                            "type": "minecraft:uniform",
                            "min": 0.0,
                            "max": 1.5,
                        },
                        "limit": 5,
                    },
                ],
                1,
            ),
            4,
        )
        self.assertEqual(
            maximum_count(
                [
                    set_count(2),
                    {
                        "function": "minecraft:enchanted_count_increase",
                        "enchantment": "minecraft:looting",
                        "count": 1.0,
                        "limit": 4,
                    },
                ],
                3,
            ),
            4,
        )

    def test_unsupported_number_provider_fails_explicitly(self):
        with self.assertRaises(BuildError):
            maximum_count(
                [
                    {
                        "function": "minecraft:set_count",
                        "count": {"type": "minecraft:score", "target": "this"},
                    }
                ],
                1,
            )


class DatapackBuildTests(unittest.TestCase):
    def test_builds_fortune_and_looting_overrides(self):
        tables = {
            "data/minecraft/loot_table/blocks/coal_ore.json": json.dumps(
                {
                    "type": "minecraft:block",
                    "pools": [
                        {
                            "entries": [
                                {
                                    "type": "minecraft:item",
                                    "name": "minecraft:coal",
                                    "functions": [
                                        set_count(1),
                                        {
                                            "function": "minecraft:apply_bonus",
                                            "enchantment": "minecraft:fortune",
                                            "formula": "minecraft:ore_drops",
                                        },
                                    ],
                                }
                            ]
                        }
                    ],
                }
            ).encode()
        }
        files = build_files(tables)
        table = json.loads(
            files["data/minecraft/loot_table/blocks/coal_ore.json"]
        )
        functions = table["pools"][0]["entries"][0]["functions"]
        guaranteed = [
            function
            for function in functions
            if function.get("function") == "minecraft:set_count"
            and function.get("add") is True
        ]
        jackpots = [
            function
            for function in functions
            if function.get("function") == "minecraft:set_count"
            and any(
                condition.get("condition") == "minecraft:random_chance"
                for condition in function.get("conditions", [])
            )
        ]
        self.assertEqual(
            [function["count"]["min"] for function in guaranteed], [1.0, 2.0, 3.0]
        )
        self.assertEqual(
            [function["count"]["min"] for function in jackpots], [3.0, 4.0, 5.0]
        )
        self.assertIn("pack.mcmeta", files)

    def test_looting_adds_per_level_guarantee_and_jackpot(self):
        table = {
            "pools": [
                {
                    "entries": [
                        {
                            "type": "minecraft:item",
                            "name": "minecraft:rotten_flesh",
                            "functions": [
                                set_count(2),
                                {
                                    "function": "minecraft:enchanted_count_increase",
                                    "enchantment": "minecraft:looting",
                                    "count": 1.0,
                                },
                            ],
                        }
                    ]
                }
            ]
        }
        count = transform_table(table, "entities")
        functions = table["pools"][0]["entries"][0]["functions"]
        jackpots = [
            function
            for function in functions
            if any(
                condition.get("condition") == "minecraft:random_chance"
                for condition in function.get("conditions", [])
            )
        ]
        self.assertEqual(count, 6)
        self.assertEqual(
            [function["count"]["min"] for function in jackpots], [4.0, 5.0, 6.0]
        )
        self.assertEqual(
            jackpots[0]["conditions"][0]["entity"], "attacker"
        )

    def test_moves_fortune_pool_functions_before_the_jackpot(self):
        table = {
            "pools": [
                {
                    "functions": [
                        {
                            "function": "minecraft:apply_bonus",
                            "enchantment": "minecraft:fortune",
                            "formula": "minecraft:uniform_bonus_count",
                            "parameters": {"bonusMultiplier": 1},
                        }
                    ],
                    "entries": [
                        {
                            "type": "minecraft:item",
                            "name": "minecraft:sweet_berries",
                            "functions": [set_count(3)],
                        }
                    ],
                }
            ]
        }
        transform_table(table, "blocks")
        pool = table["pools"][0]
        self.assertNotIn("functions", pool)
        functions = pool["entries"][0]["functions"]
        self.assertEqual(
            [function.get("function") for function in functions[:2]],
            ["minecraft:set_count", "minecraft:apply_bonus"],
        )
        self.assertTrue(
            all(
                function.get("function") == "minecraft:set_count"
                for function in functions[2:]
            )
        )

    def test_fortune_dependent_drop_chance_gets_guarantee(self):
        table = {
            "pools": [
                {
                    "entries": [
                        {
                            "type": "minecraft:item",
                            "name": "minecraft:apple",
                            "conditions": [
                                {
                                    "condition": "minecraft:table_bonus",
                                    "enchantment": "minecraft:fortune",
                                    "chances": [0.01, 0.02, 0.03, 0.04],
                                }
                            ],
                        }
                    ]
                }
            ]
        }
        transform_table(table, "blocks")
        functions = table["pools"][0]["entries"][0]["functions"]
        self.assertEqual(len(functions), 6)
        self.assertEqual(
            [function["count"]["min"] for function in functions[::2]],
            [1.0, 2.0, 3.0],
        )

    def test_reads_zip_with_nested_server_jar(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            table_path = "data/minecraft/loot_table/entities/zombie.json"
            nested_bytes = io.BytesIO()
            with zipfile.ZipFile(nested_bytes, "w") as nested:
                nested.writestr("version.json", json.dumps({"id": "1.21.1"}))
                nested.writestr(table_path, "{}")
            outer = root / "server.jar"
            with zipfile.ZipFile(outer, "w") as archive:
                archive.writestr(
                    "META-INF/versions/1.21.1/server-1.21.1.jar",
                    nested_bytes.getvalue(),
                )
            self.assertEqual(
                read_vanilla_tables(outer),
                {table_path: b"{}"},
            )


if __name__ == "__main__":
    unittest.main()
