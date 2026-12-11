# Nova — Unity / VRChat project

Open this folder as a Unity project with **Unity 2022.3.22f1**. It targets a **PC VRChat avatar**, using the built-in render pipeline and pinned **VRChat Base + Avatars SDK 3.10.6**.

## Open the model

1. Add this folder to VRChat Creator Companion with **Add Existing Project**, or open it in the correct Unity Editor.
2. Restore the pinned packages. The included official VPM Resolver can offer to restore missing packages when Unity opens. Allow restoration and wait for import/compilation to finish.
3. Open **Assets/Nova/Scenes/Nova_Studio.unity**. This is an authored studio scene with the actual Nova FBX, camera, two lights, and floor. The FBX is a real skinned model; the studio scene is not a generated picture.
4. Choose **Nova → 1 - Build VRChat Avatar and Scene**. This resolves the actual IDs Unity assigns during FBX import and writes the configured avatar prefab and upload scene.
5. Choose **Nova → 2 - Validate Selected Avatar**, then use the VRChat SDK Builder's **Build & Test** before upload.

The explicit build menu produces:

| Asset | Purpose |
| --- | --- |
| `Assets/Nova/Prefabs/Nova_VRChat.prefab` | Humanoid avatar with descriptor, lip sync, eye look, expressions, and secondary motion |
| `Assets/Nova/Scenes/Nova_VRChat.unity` | Configured avatar instance with a separate studio camera/light rig |
| `Assets/Nova/Animations/Nova_FX.controller` | Smile layer, using a blendshape only |
| `Assets/Nova/Animations/Nova_Expressions.asset` | Smile toggle |
| `Assets/Nova/Animations/Nova_Parameters.asset` | One synchronized Bool parameter, default off |
| `Validation/UnityValidation.json` | Result of the local Unity import/setup check, created only when validation runs |

`Nova_Studio.unity` is already included. The configured prefab and `Nova_VRChat.unity` are created by the menu after import. FBX renderer and bone IDs depend on Unity's importer; they have deliberately not been guessed in a hand-authored descriptor.

## Avatar configuration

The import step maps the named humanoid skeleton, including fingers and eyes, to Unity's Human avatar. The descriptor uses the 15 standard VRChat visemes on the combined `NovaFace` skinned mesh. `Blink` drives automatic blinking. Separate left/right blink shapes remain available for editing, but the menu does not drive them: a held wink would add to automatic blink closure without a separate tracking-control setup. Eye look uses the actual eye bones and conservative initial rotation limits. Viewpoint starts between the eye bones with a small forward offset.

The builder adds restrained PhysBone motion to `EarLeft`, `EarRight`, and the `Tail01` chain. Grabbing, posing, stretching, and collision are initially disabled; these are starting values that still need an in-client motion check. All uploaded animation is built from native Unity and VRChat components. The setup script stays in an Editor folder and is not attached to Nova.

The source FBX uses one atlas material. Its preview uses Unity Standard; the configured prefab gets VRChat's supplied **Mobile/Toon Standard** shader and the included soft shadow ramp. The small palette texture uses point sampling, clamp, and no mipmaps to keep colors from bleeding between swatches. Choosing a mobile shader does not certify the full model for Quest/Android.

## What has and has not been validated

The `.blend` and exported mesh are generated and checked in Blender. The Unity YAML, stable GUID references, manifests, and setup source are authored here. **A Unity Editor and a VRChat client were not available in the build environment.** No native Unity import, humanoid calibration, SDK build, VRChat performance rank, or live-avatar test is claimed.

Before upload, check the shoulders, fingers, hips, knee bends, sitting pose, hoodie clipping, short hair silhouette, eye rotation limits, blink closure, and every viseme. In VRChat, test normal locomotion and hand gestures, speak, blink, toggle Smile, and check the tail/ear movement while turning and crouching. The studio lights and floor are separate scene objects and are not children of the avatar prefab.

The build menu recreates its generated prefab, expression clips, controller, menu, parameters, and upload scene. It preserves already-created material assets so later material edits survive. Save a copy before making manual changes to generated avatar setup. No account credentials, upload ID, or pipeline blueprint ID are included.

## Package and source notes

SDK packages are restored from VRChat, rather than redistributed in this repository. The official VPM Resolver is included with its license and dependency notices, as recommended by VRChat's source-control guidance. The target package versions were checked against the official listing on 3 December 2026.

- [VRChat's supported Unity version](https://creators.vrchat.com/sdk/upgrade/current-unity-version/)
- [VRChat SDK 3.10.6 release](https://creators.vrchat.com/releases/release-3-10-6/)
- [Official VRChat package listing](https://vrchat.github.io/packages/index.json)
- [VPM and source control](https://vcc.docs.vrchat.com/vpm/source-control/)
- [Official package resolver](https://vcc.docs.vrchat.com/vpm/resolver/)
- [Creating and testing a VRChat avatar](https://creators.vrchat.com/avatars/creating-your-first-avatar/)

An optional batch import/setup check is available after packages are restored:

```text
Unity.exe -batchmode -projectPath "<path>/Unity/NovaAvatar" -executeMethod Nova.Editor.NovaAvatarSetup.BuildAndValidate -logFile "<path>/nova-unity-validation.log"
```

This runs the same setup and import checks, exits nonzero on failure, and writes `Validation/UnityValidation.json`. It does not log in, upload, or launch VRChat.
