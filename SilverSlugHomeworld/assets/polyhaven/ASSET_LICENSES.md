# Poly Haven assets — Silver Slug Homeworld

Verified on 8 December 2026. This record covers only the third-party assets in
this directory. It does not change the license of Anya's original world design,
the scene-generation code, or other repository contents.

## License

The downloaded assets are **CC0 1.0 Universal**.

- Poly Haven license statement: <https://polyhaven.com/license>
- CC0 summary: <https://creativecommons.org/publicdomain/zero/1.0/>

Poly Haven permits use, modification and redistribution of these assets,
including embedding them in a shared project. Attribution is not required;
the artist credits below are retained for provenance. No website previews,
logos or gallery renders are included.

## Downloaded sources

| Asset | Creator | Source | Included data |
| --- | --- | --- | --- |
| Mud Forest | eye-candy.xyz | <https://polyhaven.com/a/mud_forest> | 1K diffuse, roughness and OpenGL normal JPEGs |
| Single Root | Jenelle van Heerden | <https://polyhaven.com/a/single_root> | 1K glTF, geometry buffer, diffuse, combined AO/roughness/metal and OpenGL normal JPEGs |

The upstream Mud Forest material represents a 2.3 m wide surface. Single Root
is listed as 1.8 m wide. These are source dimensions; placement and scaling in
the world are controlled by the scene builder.

`asset_manifest.json` records each download URL, byte count, SHA-256 and the
upstream MD5. All payload files matched the official API metadata. The complete
API file manifests used for verification are retained as
`mud_forest_files.json` and `single_root_files.json`. The Single Root glTF uses
relative paths, and all referenced files are included.

## Reviewed source without embedded asset data

**Island Tree 03** — Rico Cilliers (cleanup and processing), Rob Tuytel
(scanning and processing): <https://polyhaven.com/a/island_tree_03>.

This CC0 starter was reviewed for natural tree and bark character, but no mesh,
texture or preview image from it is included. Its published size is 8.5 m wide
and approximately five million triangles. The homeworld's large shelter arches
and giant trunk are original editable blockout geometry sized to the brief.

## Checks performed during acquisition

- Every downloaded asset payload matched official API byte count and MD5.
- SHA-256 was recorded for each payload.
- All six JPEG files passed a Pillow decode/verification check.
- glTF JSON parsed, the external geometry buffer matched its declared byte
  count, and all image references resolved to included local files.
- Triangle count was calculated from the glTF index accessors.

Scene import, packed-image portability and rendering are separate checks run
by the scene build; acquisition alone does not establish VRChat readiness.
