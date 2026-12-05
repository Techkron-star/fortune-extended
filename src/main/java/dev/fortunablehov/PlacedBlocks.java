package dev.fortunablehov;

import it.unimi.dsi.fastutil.longs.LongOpenHashSet;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.saveddata.SavedData;

/** Posiciones de bloques fortunables colocados a mano: sin bonus, para evitar duplicacion infinita. */
// ponytail: no sigue bloques que caen (arena/grava) ni los movidos por otros mods; ampliar si se agregan a la lista.
class PlacedBlocks extends SavedData {
    final LongOpenHashSet positions;

    private PlacedBlocks(long[] saved) {
        positions = new LongOpenHashSet(saved);
    }

    static PlacedBlocks of(ServerLevel level) {
        return level.getDataStorage().computeIfAbsent(new SavedData.Factory<>(
                () -> new PlacedBlocks(new long[0]),
                (tag, registries) -> new PlacedBlocks(tag.getLongArray("positions"))),
                "fortunablehov_placed");
    }

    @Override
    public CompoundTag save(CompoundTag tag, HolderLookup.Provider registries) {
        tag.putLongArray("positions", positions.toLongArray());
        return tag;
    }
}
