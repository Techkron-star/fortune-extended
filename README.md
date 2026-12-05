# Fortunable + Better HOV (NeoForge 1.21.1)

## Fortunable
Elige que bloques extra reciben Fortuna en `config/fortunablehov-common.toml`
(o desde Mods > Fortunable + Better HOV > Config):

    [fortunable]
    blocks = ["minecraft:ancient_debris", "#minecraft:logs", "minecraft:glowstone"]

- Multiplicador igual al de los minerales: entre x1 y x(nivel + 1). Silk Touch lo desactiva.
- Hay que romper el bloque con una herramienta que tenga Fortuna.
- Los bloques colocados a mano no dan bonus (anti-duplicacion). Solo se registran los que ya estaban
  en la lista al colocarlos.
- Cultivos (trigo, zanahoria, etc.): solo maduros.
- Bloques con inventario o datos (shulkers, cofres) se ignoran.
- No agregues bloques que ya usan Fortuna: el bonus se acumula.

## Better HOV
Con Heroe de la Aldea, el aldeano ademas te entrega mas: +20% por nivel (configurable),
redondeado hacia arriba y limitado al stack maximo. Herramientas, libros y demas no apilables no cambian.

    [betterHov]
    enabled = true
    percentPerLevel = 20

## Compilar
Sube la carpeta a un repo de GitHub: la Action `build` genera el .jar (artefacto `fortunable-hov`).
En local, con JDK 21 y Gradle 8.14: `gradle build` -> `build/libs/`.
Instalalo en cliente y servidor.
