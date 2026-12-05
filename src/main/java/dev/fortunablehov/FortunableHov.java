package dev.fortunablehov;

import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.config.ModConfig;
import net.neoforged.neoforge.common.NeoForge;

@Mod(FortunableHov.ID)
public class FortunableHov {
    public static final String ID = "fortunablehov";

    public FortunableHov(ModContainer container) {
        container.registerConfig(ModConfig.Type.COMMON, Config.SPEC);
        NeoForge.EVENT_BUS.register(Fortunable.class);
        NeoForge.EVENT_BUS.register(BetterHov.class);
    }
}
