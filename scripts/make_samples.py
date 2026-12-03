"""產生測試資料 data/samples/。可重複執行，內容固定。"""
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data" / "samples"

SIMPLE = {
    "item.craftcore.copper_gear": "Copper Gear",
    "item.craftcore.iron_plate": "Iron Plate",
    "block.craftcore.steam_boiler": "Steam Boiler",
    "block.craftcore.coal_generator": "Coal Generator",
    "item.craftcore.wrench": "Wrench",
    "itemGroup.craftcore": "CraftCore",
}

HEAVY = {
    "tooltip.craftcore.energy": "Stored: %s / %s FE",
    "tooltip.craftcore.rate": "%1$s FE/t for %2$s ticks",
    "tooltip.craftcore.status": "§aRunning §7(%d%%)",
    "message.craftcore.welcome": "Welcome, {0}!\nYour machine is ready.",
    "gui.craftcore.progress": "Progress: %.1f%%",
    "book.craftcore.intro": "$(l)Steam Power$(/l) needs $(item)Water$().",
    "tooltip.craftcore.shift": "Hold §eShift§r for details",
    "message.craftcore.error": "Cannot place %s at %s, %s, %s",
}

EXTRA = {
    "item.craftcore.diamond_gear": "Diamond Gear",
    "item.craftcore.gold_wire": "Gold Wire",
    "block.craftcore.iron_furnace": "Iron Furnace",
    "block.craftcore.redstone_relay": "Redstone Relay",
    "item.craftcore.lapis_dust": "Lapis Dust",
    "item.craftcore.emerald_core": "Emerald Core",
    "item.craftcore.netherite_plate": "Netherite Plate",
    "block.craftcore.obsidian_vault": "Obsidian Vault",
}

REF_CN = {"item.craftcore.copper_gear": "铜齿轮", "item.craftcore.iron_plate": "铁板",
          "block.craftcore.steam_boiler": "蒸汽锅炉", "block.craftcore.coal_generator": "煤炭发电机"}


def w(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) if not isinstance(data, str) else data,
                    encoding="utf-8")


def jar(path: Path, files: dict[str, dict | str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, json.dumps(data, ensure_ascii=False) if isinstance(data, dict) else data)
        z.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\n")


HW3 = {
    "h01_ores_ingots": ["Iron Ingot", "Gold Ingot", "Copper Ingot", "Netherite Ingot", "Diamond", "Emerald", "Lapis Lazuli",
                        "Redstone Dust", "Coal", "Charcoal", "Amethyst Shard", "Raw Iron"],
    "h02_nether": ["Nether Quartz", "Blaze Rod", "Ghast Tear", "Magma Cream", "Nether Wart", "Soul Sand", "Netherrack",
                   "Glowstone Dust", "Nether Star", "Crimson Fungus", "Blaze Powder", "Wither Skeleton Skull"],
    "h03_end": ["Ender Pearl", "Eye of Ender", "End Stone", "Chorus Fruit", "Chorus Flower", "Shulker Shell", "Elytra",
                "End Crystal", "Dragon's Breath", "Purpur Block", "End Rod", "Dragon Egg"],
    "h04_redstone": ["Piston", "Sticky Piston", "Observer", "Hopper", "Dropper", "Dispenser", "Redstone Torch",
                     "Redstone Lamp", "Redstone Repeater", "Redstone Comparator", "Lever", "Daylight Detector"],
    "h05_tools": ["Diamond Sword", "Iron Pickaxe", "Golden Axe", "Stone Shovel", "Wooden Hoe", "Netherite Helmet",
                  "Iron Chestplate", "Diamond Leggings", "Golden Boots", "Bow", "Crossbow", "Shield"],
    "h06_food": ["Golden Apple", "Enchanted Golden Apple", "Cooked Beef", "Bread", "Pumpkin Pie", "Honey Bottle",
                 "Golden Carrot", "Baked Potato", "Cooked Salmon", "Mushroom Stew", "Cake", "Cookie"],
    "h07_mobs": ["Creeper", "Skeleton", "Enderman", "Zombie Villager", "Piglin", "Warden", "Wither", "Ender Dragon",
                 "Blaze", "Ghast", "Villager", "Iron Golem"],
    "h08_blocks": ["Cobblestone", "Obsidian", "Glowstone", "Sea Lantern", "Bookshelf", "Crying Obsidian",
                   "Mossy Cobblestone", "Deepslate", "Terracotta", "Amethyst Block", "Honeycomb Block", "Slime Block"],
    "h09_utility": ["Chest", "Barrel", "Furnace", "Blast Furnace", "Smoker", "Crafting Table", "Anvil", "Enchanting Table",
                    "Brewing Stand", "Cauldron", "Smithing Table", "Grindstone"],
    "h10_enchants": ["Sharpness", "Fortune", "Silk Touch", "Unbreaking", "Mending", "Looting", "Efficiency", "Protection",
                     "Fire Aspect", "Knockback", "Thorns", "Respiration"],
}

# 非原版名稱：自創詞（Quantum、Aether…）加上原版單字。測原版單字有沒有被譯成原版譯名，以及同一個自創詞是否一致
NONVANILLA = {
    "n01_quantum": ["Quantum Furnace", "Quantum Chest", "Quantum Anvil", "Quantum Hopper", "Quantum Piston", "Quantum Beacon",
                    "Quantum Lantern", "Quantum Torch", "Quantum Compass", "Quantum Clock", "Quantum Bucket", "Quantum Glowstone"],
    "n02_aether": ["Aether Diamond", "Aether Emerald", "Aether Obsidian", "Aether Glowstone", "Aether Coal", "Aether Copper",
                   "Aether Redstone", "Aether Lapis", "Aether Quartz", "Aether Amethyst", "Aether Flint", "Aether Clay"],
    "n03_rune": ["Rune Sword", "Rune Pickaxe", "Rune Shovel", "Rune Axe", "Rune Hoe", "Rune Helmet", "Rune Chestplate",
                 "Rune Leggings", "Rune Boots", "Rune Bow", "Rune Shield", "Rune Trident"],
    "n04_void": ["Void Creeper", "Void Zombie", "Void Skeleton", "Void Spider", "Void Enderman", "Void Villager", "Void Slime",
                 "Void Witch", "Void Cow", "Void Pig", "Void Sheep", "Void Chicken"],
    "n05_arcane": ["Arcane Furnace", "Arcane Chest", "Arcane Torch", "Arcane Lantern", "Arcane Diamond", "Arcane Emerald",
                   "Arcane Obsidian", "Arcane Anvil", "Arcane Beacon", "Arcane Glowstone", "Arcane Hopper", "Arcane Cauldron"],
}


def main():
    for name, words in NONVANILLA.items():
        w(ROOT / "nonvanilla" / name / "en_us.json",
          {f"entry.nonvan.{name[:3]}.{i:02d}": v for i, v in enumerate(words)})
    for name, words in HW3.items():
        w(ROOT / "hw3" / name / "en_us.json",
          {f"entry.hw3.{name[:3]}.{i:02d}": v for i, v in enumerate(words)})
    w(ROOT / "s01_simple" / "en_us.json", SIMPLE)
    w(ROOT / "s02_placeholders" / "en_us.json", HEAVY)
    jar(ROOT / "s03_single_jar" / "craftcore.jar", {"assets/craftcore/lang/en_us.json": {**SIMPLE, **HEAVY}})
    jar(ROOT / "s04_with_reference" / "craftcore.jar",
        {"assets/craftcore/lang/en_us.json": SIMPLE, "assets/craftcore/lang/zh_cn.json": REF_CN})
    jar(ROOT / "s05_modpack" / "mods" / "craftcore.jar", {"assets/craftcore/lang/en_us.json": {**SIMPLE, **HEAVY}})
    jar(ROOT / "s05_modpack" / "mods" / "metalworks.jar",
        {"assets/metalworks/lang/en_us.json": {"item.metalworks.iron_gear": "Iron Gear", "item.metalworks.copper_gear": "Copper Gear",
                                               "block.metalworks.iron_furnace": "Iron Furnace"}})
    jar(ROOT / "s05_modpack" / "mods" / "notamod.jar", {"data/readme.txt": "沒有語言檔的 jar"})
    w(ROOT / "s06_term_check" / "en_us.json", EXTRA)
    w(ROOT / "s07_broken_json" / "en_us.json", '{"a": "Ruby", "b": ')
    jar(ROOT / "s08_no_en_us" / "foreign.jar", {"assets/foreign/lang/zh_cn.json": {"a": "红"}})
    w(ROOT / "s09_empty" / "en_us.json", {})
    big = {f"item.bulk.item_{i:03d}": f"Bulk Item {i:03d}" for i in range(60)}
    big.update({f"tooltip.bulk.line_{i:02d}": f"Line {i}: %s of %s" for i in range(30)})
    w(ROOT / "s10_large" / "en_us.json", big)


if __name__ == "__main__":
    main()
