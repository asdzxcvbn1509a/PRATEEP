using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace Prateep.EditorTools
{
    public enum Col { None, Mesh, Box, ConvexMesh }

    /// <summary>Scene-construction helpers shared by all builders.</summary>
    public static class Kit
    {
        public const int LogicLayer = ProjectSetup.LogicLayer;

        // ------------------------------------------------------------------------------ hierarchy
        public static Transform Group(string name, Transform parent = null)
        {
            var go = new GameObject(name);
            if (parent != null) go.transform.SetParent(parent, false);
            return go.transform;
        }

        public static GameObject Empty(string name, Vector3 pos, Transform parent = null, float rotY = 0f)
        {
            var go = new GameObject(name);
            if (parent != null) go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localRotation = Quaternion.Euler(0f, rotY, 0f);
            return go;
        }

        /// <summary>Instantiate a Blender model (FBX) and add colliders to every mesh part.</summary>
        public static GameObject Model(string model, Vector3 pos, Transform parent = null, float rotY = 0f,
                                       Col col = Col.Mesh, float scale = 1f, string name = null, bool isStatic = true)
        {
            var src = ModelPipeline.Model(model);
            if (src == null) throw new Exception("Missing model " + model);
            var go = (GameObject)PrefabUtility.InstantiatePrefab(src);
            go.name = name ?? model;
            if (parent != null) go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localRotation = Quaternion.Euler(0f, rotY, 0f);
            go.transform.localScale = Vector3.one * scale;
            AddColliders(go, col);
            if (isStatic) SetStatic(go);
            return go;
        }

        public static void AddColliders(GameObject go, Col col)
        {
            if (col == Col.None) return;
            foreach (var mf in go.GetComponentsInChildren<MeshFilter>(true))
            {
                switch (col)
                {
                    case Col.Mesh:
                        mf.gameObject.AddComponent<MeshCollider>().sharedMesh = mf.sharedMesh;
                        break;
                    case Col.ConvexMesh:
                        var mc = mf.gameObject.AddComponent<MeshCollider>();
                        mc.sharedMesh = mf.sharedMesh;
                        mc.convex = true;
                        break;
                    case Col.Box:
                        mf.gameObject.AddComponent<BoxCollider>();
                        break;
                }
            }
        }

        /// <summary>
        /// Static batching merges static renderers into one combined mesh when the scene loads; after that, moving a
        /// transform moves only its collider and the visible mesh stays put (the Stage 2 floodgate opened for physics
        /// but still looked shut; the Stage 3 doors and bell, the gongs and the floating decor were frozen the same way).
        /// Clears the static flags on everything that moves at runtime and everything under it. Run on every built
        /// scene; PlayMode StaticBatchingTests checks the result.
        /// </summary>
        public static int UnstaticMovers()
        {
            const FindObjectsInactive all = FindObjectsInactive.Include;
            const FindObjectsSortMode any = FindObjectsSortMode.None;
            var movers = new HashSet<Transform>();
            foreach (var c in Object.FindObjectsByType<Animation>(all, any)) movers.Add(c.transform);
            foreach (var c in Object.FindObjectsByType<Rigidbody>(all, any)) movers.Add(c.transform);
            foreach (var c in Object.FindObjectsByType<LookAtTarget>(all, any)) movers.Add(c.transform);
            foreach (var c in Object.FindObjectsByType<CameraFacing>(all, any)) movers.Add(c.transform);
            foreach (var c in Object.FindObjectsByType<Respawnable>(all, any)) movers.Add(c.transform);
            foreach (var c in Object.FindObjectsByType<HitAndSetTransform>(all, any))
                if (!c.onSelf && c.target != null) movers.Add(c.target);
            int cleared = 0;
            foreach (var root in movers)
                foreach (var t in root.GetComponentsInChildren<Transform>(true))
                {
                    if (GameObjectUtility.GetStaticEditorFlags(t.gameObject) == 0) continue;
                    GameObjectUtility.SetStaticEditorFlags(t.gameObject, 0);
                    cleared++;
                }
            return cleared;
        }

        public static void SetStatic(GameObject go)
        {
            foreach (var t in go.GetComponentsInChildren<Transform>(true))
                GameObjectUtility.SetStaticEditorFlags(t.gameObject,
                    StaticEditorFlags.BatchingStatic | StaticEditorFlags.OccluderStatic | StaticEditorFlags.OccludeeStatic |
                    StaticEditorFlags.ReflectionProbeStatic);
        }

        public static void SetMaterial(GameObject go, string material)
        {
            var m = MaterialLibrary.Get(material);
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                r.sharedMaterials = Enumerable.Repeat(m, r.sharedMaterials.Length).ToArray();
        }

        /// <summary>Replace one named slot material (e.g. "LanternPaper") on all renderers.</summary>
        public static void SwapMaterial(GameObject go, string from, string to)
        {
            var m = MaterialLibrary.Get(to);
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                r.sharedMaterials = r.sharedMaterials.Select(x => x != null && x.name == from ? m : x).ToArray();
        }

        public static Transform Child(GameObject go, string name) =>
            go.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == name);

        // ------------------------------------------------------------------------------ triggers & logic
        public static GameObject Trigger(string name, Vector3 center, Vector3 size, Transform parent = null, bool logic = false)
        {
            var go = Empty(name, center, parent);
            var bc = go.AddComponent<BoxCollider>();
            bc.isTrigger = true;
            bc.size = size;
            if (logic) go.layer = LogicLayer;
            return go;
        }

        public static GameObject Solid(string name, Vector3 center, Vector3 size, Transform parent = null, bool logic = false,
                                       PhysicsMaterial pm = null)
        {
            var go = Empty(name, center, parent);
            var bc = go.AddComponent<BoxCollider>();
            bc.size = size;
            if (pm != null) bc.sharedMaterial = pm;
            if (logic) go.layer = LogicLayer;
            return go;
        }

        public static T Add<T>(GameObject go, Action<T> init = null) where T : Component
        {
            var c = go.AddComponent<T>();
            init?.Invoke(c);
            return c;
        }

        // class-script helpers (fields are public on the class scripts) ------------------------------
        public static HitAndShowHide ShowHide(GameObject on, string objectName, GameObject target, bool show,
                                              bool trigger = true, bool cancelOnExit = false) =>
            Add<HitAndShowHide>(on, c =>
            {
                c.checkType = trigger ? HitAndShowHide.CheckType.Trigger : HitAndShowHide.CheckType.Collision;
                c.objectName = objectName;
                c.target = target;
                c.action = show ? HitAndShowHide.ShowHide.Show : HitAndShowHide.ShowHide.Hide;
                c.cancelOnExit = cancelOnExit;
            });

        public static HitAndPlayAnimation PlayAnim(GameObject on, string objectName, Animation target, string enter,
                                                   string exit = "", bool trigger = true) =>
            Add<HitAndPlayAnimation>(on, c =>
            {
                c.checkType = trigger ? HitAndPlayAnimation.CheckType.Trigger : HitAndPlayAnimation.CheckType.Collision;
                c.objectName = objectName;
                c.target = target;
                c.enterAnimName = enter;
                c.exitAnimName = exit;
            });

        public static HitAndClone Clone(GameObject on, string objectName, GameObject prefab, Transform start,
                                        Transform parent = null, bool repeat = false, float interval = 1f,
                                        bool cancelWhenExit = false, bool trigger = true) =>
            Add<HitAndClone>(on, c =>
            {
                c.checkType = trigger ? HitAndClone.CheckType.Trigger : HitAndClone.CheckType.Collision;
                c.objectName = objectName;
                c.sourcePrefab = prefab.transform;
                c.startPosition = start;
                c.cloneParent = parent;
                c.useRepeating = repeat;
                c.interval = interval;
                c.cancelWhenExit = cancelWhenExit;
            });

        public static HitAndDestroy DestroyHit(GameObject on, string objectName, GameObject target, bool destroyOther = false,
                                               bool trigger = true) =>
            Add<HitAndDestroy>(on, c =>
            {
                c.checkType = trigger ? HitAndDestroy.CheckType.Trigger : HitAndDestroy.CheckType.Collision;
                c.objectName = objectName;
                c.destroySelf = destroyOther;
                c.target = destroyOther ? null : target;
            });

        public static HitAndSetTransform SetTransform(GameObject on, string objectName, Transform target, bool onSelf,
                                                      Vector3 position, Vector3 rotation, bool world = true,
                                                      bool trigger = true) =>
            Add<HitAndSetTransform>(on, c =>
            {
                c.checkType = trigger ? HitAndSetTransform.CheckType.Trigger : HitAndSetTransform.CheckType.Collision;
                c.objectName = objectName;
                c.target = onSelf ? null : target;
                c.onSelf = onSelf;
                c.position = position;
                c.rotation = rotation;
                c.scale = target != null && !onSelf ? target.localScale : Vector3.one;
                c.space = world ? HitAndSetTransform.Space.World : HitAndSetTransform.Space.Local;
            });

        public static HitAndLoadScene LoadScene(GameObject on, string objectName, string scene, bool trigger = true) =>
            Add<HitAndLoadScene>(on, c =>
            {
                c.checkType = trigger ? HitAndLoadScene.CheckType.Trigger : HitAndLoadScene.CheckType.Collision;
                c.objectName = objectName;
                c.loadSceneName = scene;
            });

        public static Animation LegacyAnim(GameObject on, bool playAutomatically, params string[] clips)
        {
            if (!on.TryGetComponent<Animation>(out var anim)) anim = on.AddComponent<Animation>();
            var list = clips.Select(n => n == "Spin" ? AnimationLibrary.ClassSpin : AnimationLibrary.Get(n))
                            .Where(c => c != null).ToArray();
            AnimationUtility.SetAnimationClips(anim, list);
            anim.clip = list.Length > 0 ? list[0] : null;
            anim.playAutomatically = playAutomatically;
            anim.animatePhysics = true;
            anim.cullingType = AnimationCullingType.AlwaysAnimate;
            return anim;
        }

        public static Rigidbody Kinematic(GameObject go)
        {
            if (!go.TryGetComponent<Rigidbody>(out var rb)) rb = go.AddComponent<Rigidbody>();
            rb.isKinematic = true;
            rb.useGravity = false;
            rb.interpolation = RigidbodyInterpolation.None;
            return rb;
        }

        /// <summary>One-shot FX spawner (class HitAndClone): plays particles + sound at `at` when touched.</summary>
        public static HitAndClone Fx(GameObject on, string objectName, string fx, Transform at, bool trigger = true) =>
            Clone(on, objectName, FXLibrary.Get(fx), at, null, false, 1f, false, trigger);

        // ------------------------------------------------------------------------------ lights
        public static Light Point(string name, Vector3 pos, Transform parent, string hex, float intensity, float range,
                                  bool flicker = false)
        {
            var go = Empty(name, pos, parent);
            var l = go.AddComponent<Light>();
            l.type = LightType.Point;
            l.color = MaterialLibrary.Hex(hex);
            l.intensity = intensity;
            l.range = range;
            l.shadows = LightShadows.None;
            if (flicker) go.AddComponent<LightFlicker>();
            return l;
        }

        // ------------------------------------------------------------------------------ environment
        public class Look
        {
            public string sky = "Sky_Dawn";
            public string sunHex = "#FFE2C0";
            public float sunIntensity = 1.6f;
            public Vector3 sunEuler = new Vector3(32f, 150f, 0f);
            public string ambientSky = "#BFD8F0", ambientEquator = "#F0C8B0", ambientGround = "#8A7A6A";
            public float ambientIntensity = 1f;
            public string fogHex = "#F2D2C0";
            public float fogStart = 40f, fogEnd = 180f;
            public float bloomIntensity = 0.8f, bloomThreshold = 1.0f;
            public float postExposure = 0f, contrast = 8f, saturation = 10f;
            public string colorFilter = "#FFFFFF";
            public float vignette = 0.25f;
            public float temperature = 0f, tint = 0f;
            public string shadowsHex = "#FFFFFF", highlightsHex = "#FFFFFF";
            public float splitBalance = 0f;
        }

        public static Light Environment(Look look, string profileName)
        {
            RenderSettings.skybox = MaterialLibrary.Get(look.sky);
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = MaterialLibrary.Hex(look.ambientSky) * look.ambientIntensity;
            RenderSettings.ambientEquatorColor = MaterialLibrary.Hex(look.ambientEquator) * look.ambientIntensity;
            RenderSettings.ambientGroundColor = MaterialLibrary.Hex(look.ambientGround) * look.ambientIntensity;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.Linear;
            RenderSettings.fogColor = MaterialLibrary.Hex(look.fogHex);
            RenderSettings.fogStartDistance = look.fogStart;
            RenderSettings.fogEndDistance = look.fogEnd;
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Skybox;
            RenderSettings.reflectionIntensity = 1f;

            var sunGo = new GameObject("Sun");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = MaterialLibrary.Hex(look.sunHex);
            sun.intensity = look.sunIntensity;
            sun.shadows = LightShadows.Soft;
            sun.shadowStrength = 0.85f;
            sunGo.transform.rotation = Quaternion.Euler(look.sunEuler);
            RenderSettings.sun = sun;

            var volGo = new GameObject("PostProcess");
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            vol.sharedProfile = Profile(profileName, look);
            return sun;
        }

        public static VolumeProfile Profile(string name, Look look)
        {
            var path = $"{ProjectSetup.SettingsDir}/Volume_{name}.asset";
            var old = AssetDatabase.LoadAssetAtPath<VolumeProfile>(path);
            if (old != null) AssetDatabase.DeleteAsset(path);
            var p = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(p, path);
            var bloom = p.Add<Bloom>(true);
            bloom.intensity.Override(look.bloomIntensity);
            bloom.threshold.Override(look.bloomThreshold);
            bloom.scatter.Override(0.72f);
            bloom.highQualityFiltering.Override(true);
            var tone = p.Add<Tonemapping>(true);
            tone.mode.Override(TonemappingMode.ACES);
            var ca = p.Add<ColorAdjustments>(true);
            ca.postExposure.Override(look.postExposure);
            ca.contrast.Override(look.contrast);
            ca.saturation.Override(look.saturation);
            ca.colorFilter.Override(MaterialLibrary.Hex(look.colorFilter));
            var wb = p.Add<WhiteBalance>(true);
            wb.temperature.Override(look.temperature);
            wb.tint.Override(look.tint);
            var st = p.Add<SplitToning>(true);
            st.shadows.Override(MaterialLibrary.Hex(look.shadowsHex));
            st.highlights.Override(MaterialLibrary.Hex(look.highlightsHex));
            st.balance.Override(look.splitBalance);
            var vig = p.Add<Vignette>(true);
            vig.intensity.Override(look.vignette);
            vig.smoothness.Override(0.45f);
            foreach (var c in p.components)
                AssetDatabase.AddObjectToAsset(c, p);
            EditorUtility.SetDirty(p);
            AssetDatabase.SaveAssets();
            return p;
        }

        // ------------------------------------------------------------------------------ camera
        public static Camera MainCamera(Transform player, Vector3 offset, Vector3 startPos)
        {
            var go = new GameObject("Main Camera");
            go.tag = "MainCamera";
            var cam = go.AddComponent<Camera>();
            cam.fieldOfView = 50f;
            cam.nearClipPlane = 0.3f;
            cam.farClipPlane = 600f;
            cam.cullingMask = ~((1 << ProjectSetup.LogicLayer) | (1 << ProjectSetup.MapOnlyLayer));
            var data = go.AddComponent<UniversalAdditionalCameraData>();
            data.renderPostProcessing = true;
            data.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
            data.antialiasingQuality = AntialiasingQuality.High;
            data.dithering = true;
            go.AddComponent<AudioListener>();
            go.transform.position = startPos;
            go.transform.rotation = Quaternion.LookRotation(player.position - startPos, Vector3.up);
            var follow = go.AddComponent<CameraFollow>();
            follow.target = player;
            follow.offset = offset;
            follow.useSmoothFollow = true;
            follow.smoothFollow = 4f;
            go.AddComponent<CameraZoneBlender>();
            return cam;
        }

        // ------------------------------------------------------------------------------ text
        public static TMPro.TextMeshPro WorldText(string text, Vector3 pos, Transform parent, float size, string hex,
                                                  float rotY = 180f, float width = 4f, float height = 2f)
        {
            var go = Empty("Text", pos, parent, rotY);
            var t = go.AddComponent<TMPro.TextMeshPro>();
            t.font = UIKit.Font;
            t.text = text;
            t.fontSize = size;
            t.color = MaterialLibrary.Hex(hex);
            t.alignment = TMPro.TextAlignmentOptions.Center;
            t.rectTransform.sizeDelta = new Vector2(width, height);
            t.textWrappingMode = TMPro.TextWrappingModes.NoWrap;
            t.enableAutoSizing = true;
            t.fontSizeMin = 0.5f;
            t.fontSizeMax = size;
            t.fontStyle = TMPro.FontStyles.Normal;
            return t;
        }

        public static void Sign(Transform parent, Vector3 pos, float rotY, string line1, string line2 = null)
        {
            var s = Model("Signboard", pos, parent, rotY, Col.Box);
            WorldText(line1, new Vector3(0f, 1.45f, 0.09f), s.transform, 4.4f, "#FFF2D8", 180f, 1.6f, 0.42f);
            if (!string.IsNullOrEmpty(line2))
                WorldText(line2, new Vector3(0f, 1.04f, 0.09f), s.transform, 3.0f, "#F4D9A8", 180f, 1.6f, 0.34f);
        }

        public static AudioSource Audio(GameObject on, string musicFile, float volume, bool loop = true)
        {
            var a = on.AddComponent<AudioSource>();
            a.clip = AssetDatabase.LoadAssetAtPath<AudioClip>($"Assets/_Game/Audio/Music/{musicFile}.wav");
            a.loop = loop;
            a.playOnAwake = false;
            a.volume = volume;
            a.spatialBlend = 0f;
            return a;
        }

        public static GameObject FxInstance(string fx, Vector3 pos, Transform parent)
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(FXLibrary.Get(fx));
            go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            return go;
        }
    }
}
