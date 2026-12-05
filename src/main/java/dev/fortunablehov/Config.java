package dev.fortunablehov;

import java.util.List;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.tags.TagKey;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.neoforge.common.ModConfigSpec;

public class Config {
    private static final ModConfigSpec.Builder B = new ModConfigSpec.Builder();

    public static final ModConfigSpec.ConfigValue<List<? extends String>> BLOCKS = B
            .comment("Bloques extra afectados por Fortuna. IDs (\"minecraft:ancient_debris\") o tags (\"#minecraft:logs\").",
                    "No pongas bloques que ya usan Fortuna en vanilla (p. ej. minas de diamante): se acumularia.")
            .defineListAllowEmpty("fortunable.blocks",
                    () -> List.of("minecraft:ancient_debris", "#minecraft:logs"),
                    () -> "minecraft:stone",
                    o -> o instanceof String s && ResourceLocation.tryParse(s.startsWith("#") ? s.substring(1) : s) != null);

    public static final ModConfigSpec.BooleanValue HOV_ENABLED = B
            .comment("Heroe de la Aldea tambien aumenta lo que te entrega el aldeano.")
            .define("betterHov.enabled", true);

    public static final ModConfigSpec.IntValue HOV_PERCENT = B
            .comment("Porcentaje extra por nivel del efecto (redondeado hacia arriba, limitado al stack maximo).")
            .defineInRange("betterHov.percentPerLevel", 20, 1, 500);

    static final ModConfigSpec SPEC = B.build();

    static boolean isFortunable(BlockState state) {
        for (String entry : BLOCKS.get()) {
            boolean tag = entry.startsWith("#");
            ResourceLocation id = ResourceLocation.parse(tag ? entry.substring(1) : entry);
            if (tag ? state.is(TagKey.create(Registries.BLOCK, id))
                    : BuiltInRegistries.BLOCK.getKey(state.getBlock()).equals(id)) {
                return true;
            }
        }
        return false;
    }
}
