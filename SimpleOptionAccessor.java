package dev.deadsky.client.mixin;

import net.minecraft.client.option.SimpleOption;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/**
 * Erlaubt es, den Wert einer Option ohne Bereichspruefung zu setzen
 * (noetig fuer Fullbright: die Helligkeit liegt dann ueber dem normalen Maximum von 1.0).
 */
@Mixin(SimpleOption.class)
public interface SimpleOptionAccessor<T> {
    @Accessor("value")
    void deadsky$setValue(T value);
}
