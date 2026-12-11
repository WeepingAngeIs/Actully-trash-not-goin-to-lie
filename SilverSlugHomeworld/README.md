# Silver Slug Homeworld — first editable blockout

Anya's rainy root nest: one giant spreading tree above a swamp ocean, three
open approaches, three curled leaf beds and heavy reflective silver slime.
The lighting is cool blue throughout. This is an editable Blender world draft.

![Wide view](renders/SilverSlug_Wide.png)

![Eye-level view](renders/SilverSlug_EyeLevel.png)

## Open and edit

Open **SilverSlugHomeworld_Blockout_v001.blend** in Blender 4.3.2 or newer.
All six texture images are packed into the file. There are no linked libraries
or required add-ons. The main tree, arches, slime, floor and plants are native
meshes and curves arranged in named collections. Root source centerlines and
route guides are retained in `90_LAYOUT_GUIDES_NOT_RENDERED`.

Select `WORLD_CONTROLS | Lighting_On / Rain_On` in `00_README_AND_CONTROLS`.
Under Object Custom Properties, set **Lighting_On** to 0 or 1 to switch all
five lights **and World illumination** together. `Rain_On` controls the static
rain/ripple geometry. The `09_MIST` collection is independent. All lamps also
live together in `10_LIGHTING_TOGGLE`; hiding that collection alone leaves the
World background on, so use the property for a complete lighting switch.

The two named cameras are saved in `11_CAMERAS`. The eye camera is measured
1.65 m above the modeled landing, not simply 1.65 m above the world origin.

## Layout and scale

- **1 Blender unit = 1 meter.**
- Hero crown top: **46.791 m above the nominal water datum**. Full hero extent,
  including root tips below water: **47.602 m high**, approximately **71.006 ×
  46.379 m** in plan. Distant jungle is excluded from these measurements.
- Nest layout target: roughly **14 × 12 m** before beds and roots.
- Three sleeping leaves: **4.4 × 3.0 m** each, plus curled edges and pillows.
- Intended route widths: **2.6 m shore arrival**, **2.4 m lagoon side**, and
  **2.4 m jungle side**. The independent audit tests a 2.0 m inner corridor.
- The ocean is a 3 km visual horizon surface, not a finished gameplay boundary.

The layout follows the inspected generated references **Silver Slug - Extra
Slimy Nest** and **Silver Slug - Rainy Morning**: open water to the left of the
wide composition, a sheltered shoreline approach under large roots, leaf beds,
and abundant cool silver slime. The reference images are not embedded or
redistributed here. The latest written brief controls the absence of warm lights.

## Assets and provenance

Poly Haven **Mud Forest** supplies the wet soil maps. **Single Root** supplies
four small root accents; the main shelter arches are original geometry fitted
to the nest. **Island Tree 03** was reviewed but is not embedded. The CC0 asset
credits, official source URLs, checksums and acquisition checks are in
[`assets/polyhaven/ASSET_LICENSES.md`](assets/polyhaven/ASSET_LICENSES.md) and
[`asset_manifest.json`](assets/polyhaven/asset_manifest.json). The CC0 statement
applies to those third-party assets, not to a blanket relicensing of this project.

## Checks actually run

Blender 4.3.2 reopened the saved scene and evaluated geometry and drivers.
[`checks/independent_audit.json`](checks/independent_audit.json) records **2,079
samples** across three **2 m wide × 2 m tall** corridors. No sampled floor gaps,
submerged floor, overhead obstructions or body points inside solid trunk/root
geometry remained. Minimum sampled overhead clearances are **8.685 m shore**,
**4.090 m lagoon**, and **5.699 m jungle**. Low floor slime is treated as intended
wet walking surface; overhead slime remains an obstacle.

The audit also verifies meter scale, packed images, no linked libraries, the
actual eye-camera height and a full off/on cycle for lamps and World. This is
sampled static geometry evidence, not continuous collision or navigation proof.

Both final PNGs are direct **1600 × 1000 Cycles CPU renders at 128 samples**.
No image-generation substitute or paint-over is used. This Blender build lacks
OpenImageDenoise, so denoising is disabled and some render grain remains.
[`checks/render_receipt.json`](checks/render_receipt.json) identifies the exact
input scene hash, output hashes and actual render durations. A small EEVEE
preview was also rendered during review; delivered views use Cycles. No Unity
import, VRChat test/upload, collision setup, LOD pass, baking,
platform performance test or merge was performed.

## Rebuild

From this folder, with Blender on PATH:

```sh
blender -b --python build_world.py -- --no-render
blender -b SilverSlugHomeworld_Blockout_v001.blend --python render_views.py
blender -b SilverSlugHomeworld_Blockout_v001.blend --python checks/inspect_blockout.py
```

The builder is deterministic, uses the included local assets, requires no
network and writes only inside this folder. Rebuilding overwrites this draft;
make a copy first to preserve manual edits. The render and inspection scripts
do not rewrite the input `.blend`.

## Scope

All new work is in `SilverSlugHomeworld/` on the explicitly authorized public
branch `codex/nova-vrchat-avatar-20261203`. Nova's existing Blender and Unity
files, the main branch and VRChat are untouched. The short `ASTRA_HANDOFF.txt`
pins the exact scene/render commit and identifies the remaining production work.
