# Nova revision 01 — validation

## Result

The editable Blender model and its single-mesh FBX export have been created, rendered and checked. **The FBX roundtrip passes.** The Unity project has passed static structure checks. Native Unity import and a VRChat client test remain pending because those applications were unavailable in this environment.

## Measured export

| Property | Result |
| --- | --- |
| Triangles | 66,434 |
| Mesh vertices | 34,778 |
| Skinned meshes | 1 (`NovaFace`) |
| Material slots | 1 (`Nova_ToonAtlas`) |
| Palette | 256 × 256 PNG, embedded in FBX and supplied separately for Unity |
| Skeleton bones | 63 |
| Largest per-vertex bone influence count | 3 |
| Height from sole to ear tips | 1.76893 m |
| Facial shape keys beyond Basis | 19: 15 visemes, three blink variants, Smile |

Triangle count alone is not a VRChat performance rating. The SDK must calculate the complete avatar rating after native import and setup.

## Checks that ran

### Blender 4.3.2

The source was generated and saved as an actual `.blend`, then exported to FBX and GLB. The FBX was imported into an empty Blender scene to check the file that will enter Unity, rather than relying only on the source scene.

The roundtrip confirms one mesh and one armature; all expected humanoid, finger, eye, ear and tail bones; normalized weights on every vertex; finite coordinates; no zero-area geometry or UV triangles; the complete shape-key set; nonzero geometry changes for every speaking viseme and expression; the expected scale; and a resolved embedded palette image.

`vrc.v_sil` intentionally matches the neutral face. The other visemes deform the mouth. `Blink` closes both eyes; the separate `BlinkLeft` and `BlinkRight` shapes remain available for later controlled expression work. Only automatic Blink and the Smile toggle are configured by the Unity builder, avoiding additive automatic-blink/held-wink overlap.

Machine-readable evidence:

- [FBX roundtrip result](fbx_validation.json)
- [Source and export mesh manifest](mesh_manifest.json)
- [Deliverable hashes](SHA256SUMS.txt)

### Visual review

Actual Blender renders cover front, true side, back, three-quarter, portrait and a combined Blink/AA facial check. A separate render imports the FBX back into the studio to verify the exported atlas appearance. These are geometry renders rather than generated concept illustrations.

The review corrected a raised-arm pose sign, strengthened scalp clearance under the crown, softened the hoodie silhouette, centered the initial gaze, broadened the ears, exposed the choker cleanly, removed four redundant mouth-corner triangles, and replaced collapsed UVs on joined surfaces with valid atlas islands. The final export retains the reference's pink outfit colors.

### Unity project files

The shipped `Nova_Studio.unity` parses as 18 YAML records, with no dangling local scene references or missing referenced authored asset GUIDs. The 41 asset metadata GUIDs are unique. Package manifests parse, and the Python build sources parse. The setup helper received a static integration review for the actual bone names, mesh name and shape-key contract. Its descriptor fields were checked against the official SDK 3.10.6 source/sample schema.

See [static Unity report](unity_static_validation.json). This is not a C# compilation or Unity import result.

## Remaining native check

Open `Unity/NovaAvatar` using Unity 2022.3.22f1, restore the pinned VRChat packages, and run **Nova → 1 - Build VRChat Avatar and Scene** followed by **Nova → 2 - Validate Selected Avatar**. Then use the SDK's **Build & Test**.

That is where to verify the imported Humanoid calibration, clothing during crouching/sitting, hand gestures, eye look, lip sync, the Smile control and ear/tail PhysBones. The authored first revision has been reviewed in static and relaxed poses; it is not yet a finished in-client fitting. The off-shoulder sleeve rims, angular ear fur and repeated hair locks are still editable art-polish areas.

No native Unity Editor run, SDK build, VRChat performance rating, Quest/Android certification or avatar upload is claimed.
