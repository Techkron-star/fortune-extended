package dev.fortunablehov;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.enchantment.EnchantmentHelper;
import net.minecraft.world.item.enchantment.Enchantments;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.CropBlock;
import net.minecraft.world.level.block.piston.PistonStructureResolver;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.neoforge.event.level.BlockDropsEvent;
import net.neoforged.neoforge.event.level.BlockEvent;
import net.neoforged.neoforge.event.level.PistonEvent;

class Fortunable {
    @SubscribeEvent(priority = EventPriority.LOWEST)
    public static void onPlace(BlockEvent.EntityPlaceEvent event) {
        if (!(event.getLevel() instanceof ServerLevel level)) return;
        // Los cultivos no se marcan: solo dan bonus cuando estan maduros.
        if (event.getPlacedBlock().getBlock() instanceof CropBlock) return;
        if (!Config.isFortunable(event.getPlacedBlock())) return;
        PlacedBlocks data = PlacedBlocks.of(level);
        data.positions.add(event.getPos().asLong());
        data.setDirty();
    }

    @SubscribeEvent(priority = EventPriority.LOWEST)
    public static void onPiston(PistonEvent.Pre event) {
        if (!(event.getLevel() instanceof ServerLevel level)) return;
        if (!event.getPistonMoveType().isExtend && !event.getState().is(Blocks.STICKY_PISTON)) return;
        PistonStructureResolver resolver = event.getStructureHelper();
        if (resolver == null || !resolver.resolve()) return;
        PlacedBlocks data = PlacedBlocks.of(level);
        List<BlockPos> moved = new ArrayList<>();
        for (BlockPos pos : resolver.getToPush()) {
            if (data.positions.remove(pos.asLong())) moved.add(pos.relative(resolver.getPushDirection()));
        }
        moved.forEach(pos -> data.positions.add(pos.asLong()));
        if (!moved.isEmpty()) data.setDirty();
    }

    @SubscribeEvent
    public static void onDrops(BlockDropsEvent event) {
        ServerLevel level = event.getLevel();
        PlacedBlocks data = PlacedBlocks.of(level);
        if (data.positions.remove(event.getPos().asLong())) {
            data.setDirty();
            return;
        }
        // Con block entity (shulkers, etc.) multiplicar el drop duplicaria su contenido.
        if (event.getBlockEntity() != null || !Config.isFortunable(event.getState())) return;
        if (event.getState().getBlock() instanceof CropBlock crop && !crop.isMaxAge(event.getState())) return;

        ItemStack tool = event.getTool();
        var enchantments = level.registryAccess().lookupOrThrow(Registries.ENCHANTMENT);
        int fortune = EnchantmentHelper.getItemEnchantmentLevel(enchantments.getOrThrow(Enchantments.FORTUNE), tool);
        if (fortune <= 0
                || EnchantmentHelper.getItemEnchantmentLevel(enchantments.getOrThrow(Enchantments.SILK_TOUCH), tool) > 0) return;

        // Misma formula que los minerales vanilla: multiplicador entre x1 y x(fortuna + 1).
        int bonus = Math.max(0, level.random.nextInt(fortune + 2) - 1);
        if (bonus == 0) return;
        List<ItemEntity> extra = new ArrayList<>();
        for (ItemEntity drop : event.getDrops()) {
            ItemStack stack = drop.getItem();
            for (int left = stack.getCount() * bonus; left > 0; ) {
                int n = Math.min(left, stack.getMaxStackSize());
                ItemEntity copy = new ItemEntity(level, drop.getX(), drop.getY(), drop.getZ(), stack.copyWithCount(n));
                copy.setDefaultPickUpDelay();
                extra.add(copy);
                left -= n;
            }
        }
        event.getDrops().addAll(extra);
    }
}
