# Fortune/Looting Expanded

Generador de datapack vanilla para Minecraft 1.21.1. Crea overrides de las loot tables vanilla de bloques y mobs que ya responden a Fortune o Looting.

## Cambios

- Cada drop afectado por Fortune o Looting recibe un bonus garantizado de `+1`, `+2` o `+3` objetos con los niveles I, II o III; se conserva el bonus aleatorio vanilla.
- Cada stack generado afectado tiene una tirada de jackpot independiente del 20%. Si sale, sustituye la cantidad normal por el máximo vanilla de ese drop para el nivel actual, más `ceil(20%)` de ese máximo.
- También se incluyen los drops cuya probabilidad vanilla depende de Fortune.

El jackpot se calcula por stack generado: si una loot table hace varias tiradas, cada una puede activar el jackpot. Solo se modifican loot tables vanilla; no se incluyen bloques ni mobs de mods.

## Generar el datapack

El repositorio no redistribuye archivos de loot tables vanilla. Genera el datapack usando tu propio jar de Minecraft 1.21.1:

```bash
python3 tools/build_datapack.py /ruta/al/1.21.1.jar
```

El ZIP generado queda en `.generated/fortune-looting-expanded.zip`. Puedes indicar otra ruta:

```bash
python3 tools/build_datapack.py /ruta/al/1.21.1.jar --output /ruta/fortune-looting-expanded.zip
```

El script también acepta un directorio con los datos vanilla extraídos y `data/minecraft/loot_table/`. Si el jar de servidor es el bundle oficial, busca automáticamente el jar de versión interno.

## Instalar

Copia el ZIP generado en `datapacks` dentro de la carpeta del mundo y ejecuta `/reload` o vuelve a abrir el mundo. Funciona en Minecraft vanilla 1.21.1 y NeoForge 1.21.1.

Como el datapack sobrescribe algunas loot tables `minecraft`, ponlo por encima de otros datapacks que sustituyan las mismas tablas. No afecta contenido de mods.

## Desarrollo

Ejecuta las pruebas con:

```bash
python3 -m unittest discover -s tests -v
```
