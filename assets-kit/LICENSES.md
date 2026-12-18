# Asset source and license register

Checked on 2026-12-18. This file records assets that are actually present and separates them from sources that are only candidates. Full URLs, intended use, access status, and credential needs are in [`../data-sources-manifest.json`](../data-sources-manifest.json).

## Imported assets

| Asset | Author / source | License | Local path and use |
| --- | --- | --- | --- |
| Chengdu road, water, park, block, footprint, and landmark data | © OpenStreetMap contributors, delivered by OpenFreeMap / OpenMapTiles | ODbL-1.0 for the OSM database; provider terms apply to tile service | Locked inputs in `work/osm-v8/` and transformed game-coordinate layers in `data/processed/chengdu-core-v8/`. Keep attribution in map UI and data exports. The tile property `render_height` is a rendering field, not verified building-height survey data. |
| Noto Sans SC 500 subset | Noto CJK project contributors, distributed through `@fontsource/noto-sans-sc` 5.2.6 | SIL Open Font License 1.1 | `apps/client/public/assets/fonts/noto-sans-sc-500.woff2`; OFL copy is kept with the font package and `work/NotoSansSC-OFL.txt`. |
| Grey Roof 01 1K material maps | Rob Tuytel, Poly Haven | CC0 | `assets-kit/materials/polyhaven/grey_roof_01/`. Used in the local-only Taikoo exterior study as a generic grey roof surface, never as evidence that a specific building uses this exact material. Source page `https://polyhaven.com/a/grey_roof_01`, license `https://polyhaven.com/license`. |
| Project-authored Blender geometry, materials, scripts, and GLBs | RongchengOnline project | Original project work. No third-party asset license is claimed. | Builder scripts under `scripts/blender/`; generated public GLBs under `apps/client/public/assets/models/`; local study outputs remain under ignored `outputs/`. |

The four imported Poly Haven files are 1K JPG maps. SHA-256 values are recorded in `data-sources-manifest.json` to make the imported files auditable.

## Private reference material

The user-provided GeoTIFF and street-photo packages remain under `references/private/` or their original external local paths. Their creators and redistribution licenses have not been independently established. They are for local geometric and visual analysis only. Do not commit, publish, upload to a third-party generator, bundle, or use as game textures.

## Candidate sources not imported

Potential providers such as ambientCG, Kenney, Quaternius, Poly Pizza, Wikimedia Commons, Sketchfab, Mapillary, KartaView, Tencent Maps, Baidu Maps, Amap, Tianditu, Chengdu GIS, GlobalBuildingAtlas, building-height portals, and AI model services are listed in `data-sources-manifest.json`. Candidate status is not a license grant. Verify the exact dataset or asset, author, commercial-use rights, attribution, and redistribution terms before importing. No paid assets or paid service usage is authorized.

## OSM attribution

Public-facing map and derived database attribution must retain:

> © OpenStreetMap contributors · OpenMapTiles / OpenFreeMap · ODbL

OSM copyright and license information is available at <https://www.openstreetmap.org/copyright>.
