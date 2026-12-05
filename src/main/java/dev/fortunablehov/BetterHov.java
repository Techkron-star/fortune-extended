package dev.fortunablehov;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.npc.Villager;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.MerchantMenu;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.trading.MerchantOffer;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.neoforge.event.entity.player.PlayerContainerEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;

/**
 * Aumenta el resultado de cada oferta mientras la ventana esta abierta y lo restaura al cerrar.
 * El evento Open ocurre antes de que el servidor envie las ofertas, asi que el cliente ya ve la cantidad nueva.
 */
// ponytail: un crash con la ventana abierta tras un autoguardado dejaria la cantidad aumentada; la version completa usaria un mixin en MerchantOffer.
class BetterHov {
    private record Original(ItemStack stack, int count) {}

    private static final Map<UUID, List<Original>> BOOSTED = new HashMap<>();

    @SubscribeEvent
    public static void onOpen(PlayerContainerEvent.Open event) {
        if (!Config.HOV_ENABLED.get() || !(event.getContainer() instanceof MerchantMenu)
                || !(event.getEntity() instanceof ServerPlayer player)) return;
        MobEffectInstance hero = player.getEffect(MobEffects.HERO_OF_THE_VILLAGE);
        if (hero == null) return;
        var villagers = player.level().getEntitiesOfClass(Villager.class,
                player.getBoundingBox().inflate(16), v -> v.getTradingPlayer() == player);
        if (villagers.isEmpty()) return;

        int percent = Config.HOV_PERCENT.get() * (hero.getAmplifier() + 1);
        restore(player);
        List<Original> originals = new ArrayList<>();
        for (MerchantOffer offer : villagers.get(0).getOffers()) {
            ItemStack result = offer.getResult();
            int count = result.getCount();
            int boosted = Math.min(result.getMaxStackSize(), count + (count * percent + 99) / 100);
            if (boosted > count) {
                originals.add(new Original(result, count));
                result.setCount(boosted);
            }
        }
        BOOSTED.put(player.getUUID(), originals);
    }

    @SubscribeEvent
    public static void onClose(PlayerContainerEvent.Close event) {
        if (event.getContainer() instanceof MerchantMenu) restore(event.getEntity());
    }

    @SubscribeEvent
    public static void onLogout(PlayerEvent.PlayerLoggedOutEvent event) {
        restore(event.getEntity());
    }

    private static void restore(Player player) {
        List<Original> originals = BOOSTED.remove(player.getUUID());
        if (originals != null) originals.forEach(o -> o.stack().setCount(o.count()));
    }
}
