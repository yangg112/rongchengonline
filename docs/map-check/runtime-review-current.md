# Current browser runtime review

This checkpoint validates the existing v8 GLB slice in the local browser. It does not generate new Blender assets.

## Command

```powershell
$env:CHENGDU_PREVIEW_URL = 'http://127.0.0.1:5173/'
$env:CHENGDU_REVIEW_OUTPUT = 'outputs/chengdu-review-current'
$env:CHENGDU_BROWSER_CHANNEL = 'msedge'
node tools/capture-chengdu-review.mjs
```

## Results

| View | Startup | FPS / frame time | Draw calls | Required GLB | Status |
| --- | ---: | ---: | ---: | --- | --- |
| Tianfu Square | 2,299 ms | 60 / 16.7 ms | 25 | `tianfu.glb` | pass |
| Chunxi Road | 2,260 ms | 60 / 16.7 ms | 27 | `chunxi.glb` | pass |
| Taikoo Li | 2,278 ms | 60 / 16.7 ms | 40 | `taikoo-street.glb` | pass |
| Taikoo Li dusk | 2,166 ms | 60 / 16.7 ms | 40 | `taikoo-street.glb` | pass |
| Taikoo Li mobile viewport | 1,119 ms | 30 / 33.3 ms | 39 | `taikoo-street.glb` | pass |

The Taikoo Li street GLB audit reported a `21.27 × 10.89 × 22.34 m` envelope, 30 meshes, 16 material slots, 13 texture slots, and `LOD0`/`LOD1`/`LOD2`. The scale sandbox reported a 1.40 m rider and 1.80 m scooter. No page errors, console errors, asset errors, or unavailable-save banner were observed.

Screenshots and the full machine-readable report remain local in `outputs/chengdu-review-current/` and are not part of the committed package.

The current browser path is runtime-validated. Blender 5.2.2 LTS was later found at `E:\blender.exe`. An isolated rerun of the current Taikoo Li generator reproduced both shipped GLBs byte-for-byte, so it did not create a visual upgrade. See [the footprint-tag review](taikoo-footprint-tag-review.md).
