# Grove scenery

Terrain Studio uses five shapes from [Quaternius, Ultimate Nature Pack](https://quaternius.com/packs/ultimatenature.html), released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Source GLBs are from [quaternius-showcase, pinned revision](https://github.com/trebeljahr/quaternius-showcase/tree/e47a86cdc6a7c57ea8c8e515602953da2e24c50e/public/glb/nature_pack). See the [pack license inventory](https://github.com/trebeljahr/quaternius-showcase/blob/e47a86cdc6a7c57ea8c8e515602953da2e24c50e/LICENSES.md).

| Source | Terrain Studio model |
| --- | --- |
| Rock_Snow_1 | Qsrk · SnowRock |
| Rock_Moss_6 | Qmrk · MossRock |
| Bush_Snow_2 | Qbsh · SnowBush |
| Flowers | Qflw · Wildflowers |
| TreeStump_Moss | Qlog · OldStump |

The conversion re-centres each mesh, sets its contact height, reprojects UVs, and packs one opaque MDX800 material using a shared generated BLP1 color atlas. Rebuild with `python tools/terrain_studio/build_grove.py` from the project root. Only rebuilding these assets needs the pinned GLBs. Normal map creation is offline.
