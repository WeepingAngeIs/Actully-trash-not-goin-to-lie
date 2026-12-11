// Editor-only. No custom script is placed on the uploaded avatar.
// Unity 2022.3.22f1; VRChat Avatars SDK 3.10.6.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace Nova.Editor
{
    /// <summary>Resolves Unity-assigned FBX IDs before serializing the VRChat prefab.</summary>
    public static class NovaAvatarSetup
    {
        public const string ModelPath = "Assets/Nova/Models/Nova.fbx";
        public const string PrefabPath = "Assets/Nova/Prefabs/Nova_VRChat.prefab";
        public const string ScenePath = "Assets/Nova/Scenes/Nova_VRChat.unity";
        private const string DescriptorType = "VRC.SDK3.Avatars.Components.VRCAvatarDescriptor";
        private const string PipelineType = "VRC.Core.PipelineManager";
        private const string PhysBoneType = "VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone";
        private static readonly string[] Visemes = {
            "vrc.v_sil", "vrc.v_pp", "vrc.v_ff", "vrc.v_th", "vrc.v_dd",
            "vrc.v_kk", "vrc.v_ch", "vrc.v_ss", "vrc.v_nn", "vrc.v_rr",
            "vrc.v_aa", "vrc.v_e", "vrc.v_ih", "vrc.v_oh", "vrc.v_ou"
        };

        [MenuItem("Nova/1 - Build VRChat Avatar and Scene")]
        public static void BuildMenu()
        {
            try
            {
                if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
                var prefab = BuildAvatar();
                BuildScene(prefab);
                Debug.Log("Nova: generated VRChat prefab and scene. Run Nova/2 - Validate, then use VRChat SDK Build & Test.");
                Selection.activeObject = prefab;
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                EditorUtility.DisplayDialog("Nova setup needs attention", e.Message, "OK");
            }
        }

        [MenuItem("Nova/2 - Validate Selected Avatar")]
        public static void ValidateMenu()
        {
            GameObject root = Selection.activeGameObject;
            var descriptor = FindType(DescriptorType);
            if (root != null && descriptor != null)
            {
                var component = root.GetComponentInParent(descriptor);
                if (component != null) root = component.gameObject;
            }
            if (root == null || descriptor == null || root.GetComponent(descriptor) == null)
                root = SceneManager.GetActiveScene().GetRootGameObjects().FirstOrDefault(x => descriptor != null && x.GetComponent(descriptor) != null);
            if (root == null)
            {
                EditorUtility.DisplayDialog("Nova validation", "Open Nova_VRChat and select the Nova avatar root after running the build menu.", "OK");
                return;
            }
            ValidationReport report = Validate(root);
            WriteReport(report);
            string text = report.passed
                ? "Import/setup checks passed. Next: VRChat SDK Builder → Build & Test. This check is not an in-client test."
                : string.Join("\n", report.errors);
            Debug.Log("Nova validation: " + JsonUtility.ToJson(report, true));
            EditorUtility.DisplayDialog("Nova validation", text, "OK");
        }

        /// <summary>Optional batch entry: -executeMethod Nova.Editor.NovaAvatarSetup.BuildAndValidate</summary>
        public static void BuildAndValidate()
        {
            try
            {
                GameObject prefab = BuildAvatar();
                BuildScene(prefab);
                GameObject root = SceneManager.GetActiveScene().GetRootGameObjects().First(x => x.name == "Nova");
                ValidationReport report = Validate(root);
                WriteReport(report);
                if (!report.passed) throw new InvalidOperationException(string.Join("\n", report.errors));
                if (Application.isBatchMode) EditorApplication.Exit(0);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                if (Application.isBatchMode) EditorApplication.Exit(1);
                else throw;
            }
        }

        private static GameObject BuildAvatar()
        {
            Type descriptorType = FindType(DescriptorType);
            if (descriptorType == null || FindType(PipelineType) == null)
                throw new InvalidOperationException("Restore the pinned VRChat Base and Avatars packages (3.10.6) using Creator Companion or the included official VPM resolver, wait for compilation, then run this menu again.");
            if (!File.Exists(ModelPath)) throw new FileNotFoundException("The generated Nova.fbx is missing.", ModelPath);
            ConfigureHumanoidImport();
            GameObject model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            Scene temporary = EditorSceneManager.NewPreviewScene();
            GameObject instance = null;
            try
            {
                instance = (GameObject)PrefabUtility.InstantiatePrefab(model, temporary);
                PrefabUtility.UnpackPrefabInstance(instance, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                instance.name = "Nova";
                instance.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                instance.transform.localScale = Vector3.one;
                Animator animator = instance.GetComponent<Animator>() ?? instance.AddComponent<Animator>();
                Avatar avatar = AssetDatabase.LoadAllAssetsAtPath(ModelPath).OfType<Avatar>().FirstOrDefault(x => x.isHuman);
                if (avatar == null || !avatar.isValid)
                    throw new InvalidOperationException("Nova.fbx did not import as a valid Humanoid. Select the FBX → Rig → Configure and inspect the mapping/T-pose before building.");
                animator.avatar = avatar;
                animator.applyRootMotion = false;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.runtimeAnimatorController = null;
                foreach (Animator child in instance.GetComponentsInChildren<Animator>(true))
                    if (child != animator) Object.DestroyImmediate(child);

                SkinnedMeshRenderer face = FindFace(instance);
                Materialize(instance);
                Component descriptor = instance.GetComponent(descriptorType) ?? instance.AddComponent(descriptorType);
                Component pipeline = instance.GetComponent(FindType(PipelineType)) ?? instance.AddComponent(FindType(PipelineType));
                // New source starts with no upload ID. Preserve a user-assigned ID on rebuild.
                string existingBlueprint = "";
                GameObject existingPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(PrefabPath);
                Component existingPipeline = existingPrefab != null ? existingPrefab.GetComponent(FindType(PipelineType)) : null;
                if (existingPipeline != null)
                    existingBlueprint = Require(new SerializedObject(existingPipeline), "blueprintId").stringValue;
                var pipelineData = new SerializedObject(pipeline);
                Require(pipelineData, "blueprintId").stringValue = existingBlueprint;
                pipelineData.ApplyModifiedPropertiesWithoutUndo();
                ConfigureDescriptor(instance, animator, face, descriptor);
                ConfigureExpressions(instance, face, descriptor);
                ConfigureSecondaryMotion(instance);
                foreach (Renderer renderer in instance.GetComponentsInChildren<Renderer>(true))
                {
                    renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                    renderer.receiveShadows = true;
                    renderer.lightProbeUsage = UnityEngine.Rendering.LightProbeUsage.BlendProbes;
                    renderer.reflectionProbeUsage = UnityEngine.Rendering.ReflectionProbeUsage.Simple;
                }
                Directory.CreateDirectory(Path.GetDirectoryName(PrefabPath));
                GameObject result = PrefabUtility.SaveAsPrefabAsset(instance, PrefabPath, out bool success);
                if (!success) throw new IOException("Unity could not save the Nova VRChat prefab.");
                AssetDatabase.SaveAssets();
                return result;
            }
            finally
            {
                if (instance != null) Object.DestroyImmediate(instance);
                EditorSceneManager.ClosePreviewScene(temporary);
            }
        }

        private static void ConfigureHumanoidImport()
        {
            ModelImporter importer = AssetImporter.GetAtPath(ModelPath) as ModelImporter;
            if (importer == null) throw new InvalidOperationException("Unity has not imported Nova.fbx yet. Wait for import to complete.");
            importer.animationType = ModelImporterAnimationType.Human;
            importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            importer.importAnimation = false;
            importer.importBlendShapes = true;
            importer.importCameras = false;
            importer.importLights = false;
            importer.optimizeGameObjects = false;
            importer.meshCompression = ModelImporterMeshCompression.Off;
            importer.isReadable = true;
            importer.skinWeights = ModelImporterSkinWeights.Standard;
            importer.globalScale = 1;
            importer.useFileScale = true;
            importer.preserveHierarchy = true;
            importer.SaveAndReimport();

            GameObject model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            Transform[] transforms = model.GetComponentsInChildren<Transform>(true);
            var byName = transforms.GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
            var human = new List<HumanBone>();
            foreach (string humanName in HumanTrait.BoneName)
            {
                string boneName = humanName.Replace(" ", "");
                if (!byName.ContainsKey(boneName)) continue;
                human.Add(new HumanBone { humanName = humanName, boneName = boneName, limit = new HumanLimit { useDefaultValues = true } });
            }
            HumanDescription description = importer.humanDescription;
            description.human = human.ToArray();
            description.skeleton = transforms.Select(t => new SkeletonBone {
                name = t.name, position = t.localPosition, rotation = t.localRotation, scale = t.localScale
            }).ToArray();
            description.upperArmTwist = 0.5f;
            description.lowerArmTwist = 0.5f;
            description.upperLegTwist = 0.5f;
            description.lowerLegTwist = 0.5f;
            description.armStretch = 0.05f;
            description.legStretch = 0.05f;
            description.feetSpacing = 0;
            description.hasTranslationDoF = false;
            importer.humanDescription = description;
            importer.SaveAndReimport();
        }

        private static void ConfigureDescriptor(GameObject root, Animator animator, SkinnedMeshRenderer face, Component descriptor)
        {
            var data = new SerializedObject(descriptor);
            Transform left = animator.GetBoneTransform(HumanBodyBones.LeftEye);
            Transform right = animator.GetBoneTransform(HumanBodyBones.RightEye);
            Transform head = animator.GetBoneTransform(HumanBodyBones.Head);
            Vector3 viewpoint = left != null && right != null
                ? root.transform.InverseTransformPoint((left.position + right.position) * 0.5f) + Vector3.forward * 0.035f
                : root.transform.InverseTransformPoint(head.position) + new Vector3(0, 0.075f, 0.085f);
            Require(data, "ViewPosition").vector3Value = viewpoint;
            Require(data, "lipSync").intValue = 3; // SDK LipSyncStyle.VisemeBlendShape
            Require(data, "VisemeSkinnedMesh").objectReferenceValue = face;
            var visemes = Require(data, "VisemeBlendShapes");
            visemes.arraySize = Visemes.Length;
            for (int i = 0; i < Visemes.Length; i++)
            {
                int index = ShapeIndex(face.sharedMesh, Visemes[i]);
                if (index < 0) throw new InvalidOperationException("Missing viseme: " + Visemes[i]);
                visemes.GetArrayElementAtIndex(i).stringValue = face.sharedMesh.GetBlendShapeName(index);
            }
            Require(data, "enableEyeLook").boolValue = true;
            var eyes = Require(data, "customEyeLookSettings");
            eyes.FindPropertyRelative("leftEye").objectReferenceValue = left;
            eyes.FindPropertyRelative("rightEye").objectReferenceValue = right;
            eyes.FindPropertyRelative("eyeMovement.confidence").floatValue = 0.35f;
            eyes.FindPropertyRelative("eyeMovement.excitement").floatValue = 0.25f;
            if (left != null && right != null)
            {
                SetEyePose(eyes, "eyesLookingStraight", left.localRotation, right.localRotation);
                SetEyePose(eyes, "eyesLookingUp", LocalEyeRotation(left, root.transform.right, -10), LocalEyeRotation(right, root.transform.right, -10));
                SetEyePose(eyes, "eyesLookingDown", LocalEyeRotation(left, root.transform.right, 12), LocalEyeRotation(right, root.transform.right, 12));
                SetEyePose(eyes, "eyesLookingLeft", LocalEyeRotation(left, root.transform.up, -12), LocalEyeRotation(right, root.transform.up, -12));
                SetEyePose(eyes, "eyesLookingRight", LocalEyeRotation(left, root.transform.up, 12), LocalEyeRotation(right, root.transform.up, 12));
            }
            int blink = ShapeIndex(face.sharedMesh, "Blink");
            if (blink < 0) throw new InvalidOperationException("NovaFace requires a combined Blink shape for VRChat automatic blinking.");
            eyes.FindPropertyRelative("eyelidType").intValue = 2; // SDK EyelidType.Blendshapes
            eyes.FindPropertyRelative("eyelidsSkinnedMesh").objectReferenceValue = face;
            var eyelids = eyes.FindPropertyRelative("eyelidsBlendshapes");
            eyelids.arraySize = 3;
            eyelids.GetArrayElementAtIndex(0).intValue = blink;
            eyelids.GetArrayElementAtIndex(1).intValue = -1;
            eyelids.GetArrayElementAtIndex(2).intValue = -1;
            Require(data, "autoFootsteps").boolValue = true;
            Require(data, "autoLocomotion").boolValue = true;
            data.ApplyModifiedPropertiesWithoutUndo();
        }

        private static void ConfigureExpressions(GameObject root, SkinnedMeshRenderer face, Component descriptor)
        {
            Type menuType = FindType("VRC.SDK3.Avatars.ScriptableObjects.VRCExpressionsMenu");
            Type parametersType = FindType("VRC.SDK3.Avatars.ScriptableObjects.VRCExpressionParameters");
            if (menuType == null || parametersType == null) throw new InvalidOperationException("VRChat expression types did not load.");
            string folder = "Assets/Nova/Animations";
            Directory.CreateDirectory(folder);
            string controllerPath = folder + "/Nova_FX.controller";
            // Rebuild these generated assets by explicit menu command only; preserve their GUIDs.
            AnimatorController controller = AssetDatabase.LoadAssetAtPath<AnimatorController>(controllerPath);
            if (controller == null) controller = AnimatorController.CreateAnimatorControllerAtPath(controllerPath);
            foreach (AnimatorControllerLayer layer in controller.layers)
                if (layer.stateMachine != null) Object.DestroyImmediate(layer.stateMachine, true);
            controller.layers = Array.Empty<AnimatorControllerLayer>();
            controller.parameters = Array.Empty<AnimatorControllerParameter>();
            string rendererPath = AnimationUtility.CalculateTransformPath(face.transform, root.transform);
            // Keep automatic descriptor blinking as the sole eyelid driver.
            // Source wink shapes remain editable, but exposing them as held FX toggles
            // would add their closure to Blink on the same vertices.
            var expressions = new[] {
                new Expression("Smile", "NovaSmile", "Smile")
            }.Where(x => ShapeIndex(face.sharedMesh, x.shape) >= 0).ToArray();
            foreach (Expression expression in expressions)
            {
                string actualShape = face.sharedMesh.GetBlendShapeName(ShapeIndex(face.sharedMesh, expression.shape));
                AnimationClip off = WriteExpressionClip(folder, expression.parameter + "_Off", rendererPath, actualShape, 0);
                AnimationClip on = WriteExpressionClip(folder, expression.parameter + "_On", rendererPath, actualShape, 100);
                controller.AddParameter(expression.parameter, AnimatorControllerParameterType.Bool);
                var machine = new AnimatorStateMachine { name = expression.label };
                AssetDatabase.AddObjectToAsset(machine, controller);
                var layer = new AnimatorControllerLayer { name = expression.label, stateMachine = machine, defaultWeight = 1, blendingMode = AnimatorLayerBlendingMode.Override };
                controller.AddLayer(layer);
                AnimatorState offState = machine.AddState("Off"); offState.motion = off; offState.writeDefaultValues = false;
                AnimatorState onState = machine.AddState("On"); onState.motion = on; onState.writeDefaultValues = false;
                machine.defaultState = offState;
                AnimatorStateTransition enter = offState.AddTransition(onState);
                enter.hasExitTime = false; enter.duration = 0.12f;
                enter.AddCondition(AnimatorConditionMode.If, 0, expression.parameter);
                AnimatorStateTransition leave = onState.AddTransition(offState);
                leave.hasExitTime = false; leave.duration = 0.12f;
                leave.AddCondition(AnimatorConditionMode.IfNot, 0, expression.parameter);
            }
            ScriptableObject menu = GetOrCreateScriptable(menuType, folder + "/Nova_Expressions.asset");
            var menuData = new SerializedObject(menu);
            var controls = Require(menuData, "controls"); controls.arraySize = expressions.Length;
            for (int i = 0; i < expressions.Length; i++)
            {
                var control = controls.GetArrayElementAtIndex(i);
                control.FindPropertyRelative("name").stringValue = expressions[i].label;
                SetEnum(control.FindPropertyRelative("type"), "Toggle");
                control.FindPropertyRelative("parameter.name").stringValue = expressions[i].parameter;
                control.FindPropertyRelative("value").floatValue = 1;
            }
            menuData.ApplyModifiedPropertiesWithoutUndo();
            ScriptableObject parameters = GetOrCreateScriptable(parametersType, folder + "/Nova_Parameters.asset");
            var parameterData = new SerializedObject(parameters);
            var entries = Require(parameterData, "parameters"); entries.arraySize = expressions.Length;
            for (int i = 0; i < expressions.Length; i++)
            {
                var entry = entries.GetArrayElementAtIndex(i);
                entry.FindPropertyRelative("name").stringValue = expressions[i].parameter;
                SetEnum(entry.FindPropertyRelative("valueType"), "Bool");
                entry.FindPropertyRelative("defaultValue").floatValue = 0;
                entry.FindPropertyRelative("saved").boolValue = false;
                var synced = entry.FindPropertyRelative("networkSynced"); if (synced != null) synced.boolValue = true;
            }
            parameterData.ApplyModifiedPropertiesWithoutUndo();
            var descriptorData = new SerializedObject(descriptor);
            Require(descriptorData, "customExpressions").boolValue = true;
            Require(descriptorData, "expressionsMenu").objectReferenceValue = menu;
            Require(descriptorData, "expressionParameters").objectReferenceValue = parameters;
            Require(descriptorData, "customizeAnimationLayers").boolValue = true;
            var baseLayers = Require(descriptorData, "baseAnimationLayers"); baseLayers.arraySize = 5;
            int[] layerTypes = { 0, 2, 3, 4, 5 };
            for (int i = 0; i < layerTypes.Length; i++)
            {
                var layer = baseLayers.GetArrayElementAtIndex(i);
                layer.FindPropertyRelative("type").intValue = layerTypes[i];
                layer.FindPropertyRelative("isDefault").boolValue = i != 4;
                layer.FindPropertyRelative("animatorController").objectReferenceValue = i == 4 ? controller : null;
                layer.FindPropertyRelative("mask").objectReferenceValue = null;
            }
            var special = Require(descriptorData, "specialAnimationLayers"); special.arraySize = 3;
            for (int i = 0; i < 3; i++)
            {
                var layer = special.GetArrayElementAtIndex(i);
                layer.FindPropertyRelative("type").intValue = 6 + i;
                layer.FindPropertyRelative("isDefault").boolValue = true;
                layer.FindPropertyRelative("animatorController").objectReferenceValue = null;
                layer.FindPropertyRelative("mask").objectReferenceValue = null;
            }
            descriptorData.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(controller);
        }

        private static void ConfigureSecondaryMotion(GameObject root)
        {
            Type type = FindType(PhysBoneType);
            if (type == null) throw new InvalidOperationException("VRChat PhysBone component did not load.");
            Transform tail = FindTransform(root, "Tail01", "Tail1", "Tail_01", "Tail");
            Transform left = FindTransform(root, "LeftEar", "EarLeft", "Ear.L");
            Transform right = FindTransform(root, "RightEar", "EarRight", "Ear.R");
            AddPhysBone(tail, type, 0.45f, 0.2f, 0.5f, 0.04f, 35);
            AddPhysBone(left, type, 0.8f, 0.1f, 0.75f, 0.018f, 15);
            AddPhysBone(right, type, 0.8f, 0.1f, 0.75f, 0.018f, 15);
        }

        private static void AddPhysBone(Transform target, Type type, float pull, float spring, float stiffness, float radius, float angle)
        {
            if (target == null) return;
            Component component = target.gameObject.GetComponent(type) ?? target.gameObject.AddComponent(type);
            var data = new SerializedObject(component);
            Require(data, "rootTransform").objectReferenceValue = target;
            Require(data, "pull").floatValue = pull;
            Require(data, "spring").floatValue = spring;
            Require(data, "stiffness").floatValue = stiffness;
            Require(data, "gravity").floatValue = 0;
            Require(data, "radius").floatValue = radius;
            SetEnum(Require(data, "limitType"), "Angle");
            Require(data, "maxAngleX").floatValue = angle;
            Require(data, "maxAngleZ").floatValue = angle;
            Require(data, "maxStretch").floatValue = 0;
            Require(data, "maxSquish").floatValue = 0;
            Require(data, "allowGrabbing").intValue = 0;
            Require(data, "allowPosing").intValue = 0;
            Require(data, "allowCollision").intValue = 0;
            if (target.childCount == 0) Require(data, "endpointPosition").vector3Value = new Vector3(0, 0.08f, 0);
            data.ApplyModifiedPropertiesWithoutUndo();
        }

        private static void Materialize(GameObject root)
        {
            string folder = "Assets/Nova/Materials";
            Directory.CreateDirectory(folder);
            Shader shader = Shader.Find("VRChat/Mobile/Toon Standard") ?? Shader.Find("Standard");
            var remaps = new Dictionary<Material, Material>();
            foreach (Renderer renderer in root.GetComponentsInChildren<Renderer>(true))
            {
                var materials = renderer.sharedMaterials;
                for (int i = 0; i < materials.Length; i++)
                {
                    Material source = materials[i];
                    if (source == null) continue;
                    if (!remaps.TryGetValue(source, out Material material))
                    {
                        string sourceName = SafeName(source.name);
                        string materialName = sourceName.StartsWith("Nova_", StringComparison.Ordinal)
                            ? sourceName + "_VRChat" : "Nova_" + sourceName + "_VRChat";
                        string path = folder + "/" + materialName + ".mat";
                        material = AssetDatabase.LoadAssetAtPath<Material>(path);
                        if (material == null)
                        {
                            Color color = source.HasProperty("_Color") ? source.color : Color.white;
                            Texture texture = source.HasProperty("_MainTex") ? source.mainTexture : null;
                            if (source.name.Contains("Nova_ToonAtlas"))
                                texture = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Nova/Textures/Nova_Palette.png") ?? texture;
                            material = new Material(source) { name = materialName, shader = shader };
                            if (material.HasProperty("_Color")) material.color = color;
                            if (material.HasProperty("_MainTex")) material.mainTexture = texture;
                            if (material.HasProperty("_Glossiness")) material.SetFloat("_Glossiness", 0.25f);
                            if (material.HasProperty("_Ramp")) material.SetTexture("_Ramp", AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Nova/Textures/Nova_ShadowRamp.png"));
                            if (material.HasProperty("_ShadowAlbedo")) material.SetFloat("_ShadowAlbedo", 0.45f);
                            if (material.HasProperty("_MinBrightness")) material.SetFloat("_MinBrightness", 0.035f);
                            if (material.HasProperty("_GlossStrength")) material.SetFloat("_GlossStrength", 0.22f);
                            if (material.HasProperty("_Reflectance")) material.SetFloat("_Reflectance", 0.28f);
                            AssetDatabase.CreateAsset(material, path);
                        }
                        remaps.Add(source, material);
                    }
                    materials[i] = material;
                }
                renderer.sharedMaterials = materials;
            }
        }

        private static void BuildScene(GameObject prefab)
        {
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.88f, 0.86f, 0.94f);
            RenderSettings.ambientEquatorColor = new Color(0.68f, 0.64f, 0.74f);
            RenderSettings.ambientGroundColor = new Color(0.48f, 0.44f, 0.52f);
            GameObject avatar = (GameObject)PrefabUtility.InstantiatePrefab(prefab, scene);
            avatar.name = "Nova";
            Bounds bounds = AvatarBounds(avatar);
            float height = bounds.size.y;
            Vector3 target = new Vector3(0, bounds.min.y + height * 0.54f, 0);
            GameObject studio = new GameObject("Studio - excluded from avatar upload");
            Camera camera = new GameObject("Preview Camera").AddComponent<Camera>();
            camera.transform.SetParent(studio.transform);
            camera.transform.position = target + new Vector3(height * 1.0f, height * 0.15f, height * 1.9f);
            camera.transform.LookAt(target);
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0.97f, 0.91f, 0.95f);
            camera.fieldOfView = 32;
            camera.nearClipPlane = 0.05f;
            camera.farClipPlane = 50;
            camera.tag = "MainCamera";
            MakeLight(studio.transform, "Soft Key", new Vector3(30, -30, 0), new Color(1, 0.9f, 0.92f), 1.1f);
            MakeLight(studio.transform, "Cool Fill", new Vector3(20, 150, 0), new Color(0.8f, 0.88f, 1), 0.5f);
            GameObject floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.name = "Studio Floor"; floor.transform.SetParent(studio.transform);
            floor.transform.position = new Vector3(0, bounds.min.y - 0.015f, 0);
            Object.DestroyImmediate(floor.GetComponent<Collider>());
            Material floorMaterial = AssetDatabase.LoadAssetAtPath<Material>("Assets/Nova/Materials/StudioFloor.mat");
            if (floorMaterial != null) floor.GetComponent<Renderer>().sharedMaterial = floorMaterial;
            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath));
            EditorSceneManager.SaveScene(scene, ScenePath);
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
        }

        private static void MakeLight(Transform parent, string name, Vector3 rotation, Color color, float intensity)
        {
            Light light = new GameObject(name).AddComponent<Light>();
            light.transform.SetParent(parent); light.transform.rotation = Quaternion.Euler(rotation);
            light.type = LightType.Directional; light.color = color; light.intensity = intensity;
            light.shadows = LightShadows.Soft;
        }

        private static ValidationReport Validate(GameObject root)
        {
            var report = new ValidationReport { unityVersion = Application.unityVersion, checkedUtc = DateTime.UtcNow.ToString("o"), stage = "Unity import and serialized setup only; VRChat client test still required" };
            var errors = new List<string>();
            var warnings = new List<string>();
            Animator animator = root.GetComponent<Animator>();
            if (animator == null || animator.avatar == null || !animator.avatar.isHuman || !animator.avatar.isValid)
                errors.Add("Root Animator has no valid Humanoid avatar.");
            else
            {
                foreach (HumanBodyBones bone in new[] { HumanBodyBones.Hips, HumanBodyBones.Spine, HumanBodyBones.Chest, HumanBodyBones.Head,
                    HumanBodyBones.LeftUpperArm, HumanBodyBones.LeftLowerArm, HumanBodyBones.LeftHand,
                    HumanBodyBones.RightUpperArm, HumanBodyBones.RightLowerArm, HumanBodyBones.RightHand,
                    HumanBodyBones.LeftUpperLeg, HumanBodyBones.LeftLowerLeg, HumanBodyBones.LeftFoot,
                    HumanBodyBones.RightUpperLeg, HumanBodyBones.RightLowerLeg, HumanBodyBones.RightFoot })
                    if (animator.GetBoneTransform(bone) == null) errors.Add("Unmapped Humanoid bone: " + bone);
            }
            Type descriptor = FindType(DescriptorType);
            Component component = descriptor != null ? root.GetComponent(descriptor) : null;
            if (component == null) errors.Add("VRChat Avatar Descriptor is missing.");
            else
            {
                var data = new SerializedObject(component);
                var face = Require(data, "VisemeSkinnedMesh").objectReferenceValue as SkinnedMeshRenderer;
                if (face == null) errors.Add("Descriptor has no lip-sync renderer.");
                else foreach (string shape in Visemes.Concat(new[] { "Blink", "Smile" }))
                    if (ShapeIndex(face.sharedMesh, shape) < 0) errors.Add("Missing shape: " + shape);
                if (Require(data, "expressionsMenu").objectReferenceValue == null) errors.Add("Expression menu is missing.");
            }
            foreach (Transform transform in root.GetComponentsInChildren<Transform>(true))
                if (GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(transform.gameObject) != 0) errors.Add("Missing script: " + transform.name);
            foreach (SkinnedMeshRenderer renderer in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (renderer.sharedMesh == null) { errors.Add("Missing mesh: " + renderer.name); continue; }
                report.skinnedMeshes++;
                report.triangles += renderer.sharedMesh.triangles.Length / 3;
                report.materialSlots += renderer.sharedMaterials.Length;
                if (renderer.bones.Any(bone => bone == null)) errors.Add("Missing skin bone: " + renderer.name);
                if (renderer.sharedMaterials.Any(material => material == null)) errors.Add("Missing material: " + renderer.name);
            }
            report.heightMeters = AvatarBounds(root).size.y;
            if (report.heightMeters < 0.5f || report.heightMeters > 2.5f) errors.Add("Unexpected avatar scale: " + report.heightMeters + " m.");
            if (report.triangles > 70000) warnings.Add("More than 70,000 triangles: review SDK performance rank.");
            if (report.materialSlots > 16) warnings.Add("More than 16 material slots: review SDK performance rank and atlas opportunities.");
            warnings.Add("Review shoulder/hip deformation, eye look limits, PhysBone motion, lip sync and clipping in VRChat Build & Test.");
            warnings.Add("This source project targets PC. No Quest/Android compatibility or performance rank has been certified.");
            report.errors = errors.ToArray(); report.warnings = warnings.ToArray(); report.passed = errors.Count == 0;
            return report;
        }

        private static void WriteReport(ValidationReport report)
        {
            Directory.CreateDirectory("Validation");
            File.WriteAllText("Validation/UnityValidation.json", JsonUtility.ToJson(report, true) + "\n");
        }

        private static SkinnedMeshRenderer FindFace(GameObject root)
        {
            var renderers = root.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            var result = renderers.FirstOrDefault(x => x.name == "NovaFace" && ShapeIndex(x.sharedMesh, "vrc.v_aa") >= 0)
                ?? renderers.FirstOrDefault(x => ShapeIndex(x.sharedMesh, "vrc.v_aa") >= 0);
            if (result == null) throw new InvalidOperationException("No skinned face with VRChat visemes was found.");
            return result;
        }

        private static int ShapeIndex(Mesh mesh, string name)
        {
            if (mesh == null) return -1;
            for (int i = 0; i < mesh.blendShapeCount; i++)
            {
                string actual = mesh.GetBlendShapeName(i);
                if (actual == name || actual.EndsWith("." + name, StringComparison.Ordinal)) return i;
            }
            return -1;
        }

        private static Bounds AvatarBounds(GameObject root)
        {
            Renderer[] renderers = root.GetComponentsInChildren<Renderer>(true);
            Bounds bounds = new Bounds(root.transform.position, Vector3.zero);
            if (renderers.Length > 0) bounds = renderers[0].bounds;
            foreach (Renderer renderer in renderers.Skip(1)) bounds.Encapsulate(renderer.bounds);
            return bounds;
        }

        private static Transform FindTransform(GameObject root, params string[] names) => root.GetComponentsInChildren<Transform>(true).FirstOrDefault(x => names.Contains(x.name));
        private static Type FindType(string fullName) => AppDomain.CurrentDomain.GetAssemblies().Select(assembly => assembly.GetType(fullName, false)).FirstOrDefault(type => type != null);
        private static SerializedProperty Require(SerializedObject data, string name) => data.FindProperty(name) ?? throw new InvalidOperationException("SDK schema mismatch: " + name);
        private static string SafeName(string name) => new string(name.Select(c => char.IsLetterOrDigit(c) || c == '_' || c == '-' ? c : '_').ToArray());

        private static void SetEnum(SerializedProperty property, string enumName)
        {
            if (property == null) throw new InvalidOperationException("SDK enum property missing: " + enumName);
            int index = Array.IndexOf(property.enumNames, enumName);
            if (index < 0) throw new InvalidOperationException("SDK enum value missing: " + enumName);
            property.enumValueIndex = index;
        }

        private static Quaternion LocalEyeRotation(Transform eye, Vector3 worldAxis, float degrees) => Quaternion.Inverse(eye.parent.rotation) * Quaternion.AngleAxis(degrees, worldAxis) * eye.rotation;
        private static void SetEyePose(SerializedProperty eyes, string name, Quaternion left, Quaternion right)
        {
            var pose = eyes.FindPropertyRelative(name);
            pose.FindPropertyRelative("linked").boolValue = false;
            pose.FindPropertyRelative("left").quaternionValue = left;
            pose.FindPropertyRelative("right").quaternionValue = right;
        }

        private static ScriptableObject GetOrCreateScriptable(Type type, string path)
        {
            ScriptableObject result = AssetDatabase.LoadAssetAtPath(path, type) as ScriptableObject;
            if (result != null) return result;
            result = ScriptableObject.CreateInstance(type); AssetDatabase.CreateAsset(result, path); return result;
        }

        private static AnimationClip WriteExpressionClip(string folder, string name, string path, string shape, float value)
        {
            string assetPath = folder + "/" + name + ".anim";
            AnimationClip clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(assetPath);
            if (clip == null) { clip = new AnimationClip { name = name, frameRate = 60 }; AssetDatabase.CreateAsset(clip, assetPath); }
            clip.ClearCurves();
            AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve(path, typeof(SkinnedMeshRenderer), "blendShape." + shape), AnimationCurve.Constant(0, 1f / 60f, value));
            EditorUtility.SetDirty(clip); return clip;
        }

        private readonly struct Expression
        {
            public readonly string label, parameter, shape;
            public Expression(string label, string parameter, string shape) { this.label = label; this.parameter = parameter; this.shape = shape; }
        }

        [Serializable]
        public sealed class ValidationReport
        {
            public string unityVersion, checkedUtc, stage;
            public bool passed;
            public int triangles, skinnedMeshes, materialSlots;
            public float heightMeters;
            public string[] errors, warnings;
        }
    }
}
