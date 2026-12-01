using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace Prateep.EditorTools
{
    /// <summary>
    /// Data export for the all-CG Blender trailer: everything Blender needs to rebuild a scene.
    /// Runs in Edit mode on purpose: in Play mode static batching replaces MeshFilter.sharedMesh with a combined mesh.
    /// Writes ../Trailer/data/&lt;Scene&gt;/layout.json, meshes.json and meshes.bin (Unity space, left-handed, Y up).
    /// Ids are hierarchy sibling-index paths, so TrailerRecorder (Play mode) can match the same objects.
    /// </summary>
    public static class TrailerExport
    {
        public const string OutRoot = "../Trailer/data";

        public static void ExportAll()
        {
            foreach (var s in new[] { SceneNames.Stage1, SceneNames.Stage2, SceneNames.Stage3, SceneNames.Ending })
                Export(s);
        }

        // ------------------------------------------------------------------------------------- ids
        public static string IdOf(Transform t)
        {
            var parts = new List<int>();
            for (; t != null; t = t.parent) parts.Add(t.GetSiblingIndex());
            parts.Reverse();
            return string.Join("/", parts);
        }

        public static string PathOf(Transform t)
        {
            var parts = new List<string>();
            for (; t != null; t = t.parent) parts.Add(t.name);
            parts.Reverse();
            return string.Join("/", parts);
        }

        public static string MeshKey(Mesh m)
        {
            var p = AssetDatabase.GetAssetPath(m);
            return string.IsNullOrEmpty(p) ? "inst:" + m.name + ":" + m.vertexCount : p + "#" + m.name;
        }

        public static string MatName(Material m) => m == null ? "" : m.name.Replace(" (Instance)", "");

        static bool Skip(GameObject go) =>
            go.layer == ProjectSetup.LogicLayer || go.layer == ProjectSetup.MapOnlyLayer || go.CompareTag("EditorOnly");

        // ------------------------------------------------------------------------------------- export
        public static void Export(string sceneName)
        {
            EditorSceneManager.OpenScene($"{StageBuilder.SceneDir}/{sceneName}.unity", OpenSceneMode.Single);
            var dir = $"{OutRoot}/{sceneName}";
            Directory.CreateDirectory(dir);

            var meshes = new MeshDump();
            var mats = new Dictionary<string, Material>();
            void UseMats(IEnumerable<Material> list)
            {
                foreach (var m in list)
                    if (m != null && !mats.ContainsKey(MatName(m))) mats[MatName(m)] = m;
            }

            var w = new Jw();
            w.Obj().K("scene", sceneName).K("unity", Application.unityVersion);

            // -------- mesh renderers
            int nRend = 0;
            w.Key("renderers").Arr();
            foreach (var r in Object.FindObjectsByType<MeshRenderer>(FindObjectsInactive.Include, FindObjectsSortMode.None)
                                    .OrderBy(x => IdOf(x.transform), StringComparer.Ordinal))
            {
                if (Skip(r.gameObject) || r.GetComponent<TMPro.TMP_Text>() != null) continue;
                var mf = r.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                var key = meshes.Add(mf.sharedMesh);
                UseMats(r.sharedMaterials);
                bool isStatic = (GameObjectUtility.GetStaticEditorFlags(r.gameObject) & StaticEditorFlags.BatchingStatic) != 0;
                w.Obj().K("id", IdOf(r.transform)).K("path", PathOf(r.transform)).K("mesh", key)
                 .Key("mats").Strs(r.sharedMaterials.Select(MatName))
                 .Key("m").Mat(r.transform.localToWorldMatrix)
                 .K("active", r.gameObject.activeInHierarchy).K("enabled", r.enabled).K("static", isStatic)
                 .K("shadows", r.shadowCastingMode != ShadowCastingMode.Off);
                var scroll = r.GetComponent<ScrollingUVs>();
                if (scroll != null) w.Key("scroll").Nums(scroll.uvAnimationRate.x, scroll.uvAnimationRate.y);
                w.EndObj();
                nRend++;
            }
            w.EndArr();

            // -------- sprites (class candle flames: SpriteRenderer + Animator flipbook + CameraFacing)
            w.Key("sprites").Arr();
            foreach (var sr in Object.FindObjectsByType<SpriteRenderer>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (Skip(sr.gameObject) || sr.sprite == null) continue;
                UseMats(sr.sharedMaterials);
                var sp = sr.sprite;
                w.Obj().K("id", IdOf(sr.transform)).K("path", PathOf(sr.transform))
                 .K("tex", FullPath(sp.texture)).Key("texSize").Nums(sp.texture.width, sp.texture.height)
                 .Key("rect").Nums(sp.rect.x, sp.rect.y, sp.rect.width, sp.rect.height)
                 .Key("pivot").Nums(sp.pivot.x, sp.pivot.y).K("ppu", sp.pixelsPerUnit)
                 .Key("color").Col(sr.color).K("flipX", sr.flipX).K("flipY", sr.flipY)
                 .Key("m").Mat(sr.transform.localToWorldMatrix)
                 .K("active", sr.gameObject.activeInHierarchy).K("enabled", sr.enabled)
                 .K("facing", sr.GetComponentInParent<CameraFacing>(true) != null);
                var anim = sr.GetComponent<Animator>();
                w.Key("frames").Arr();
                float fps = 12f;
                if (anim != null && anim.runtimeAnimatorController != null)
                    foreach (var clip in anim.runtimeAnimatorController.animationClips)
                        foreach (var b in AnimationUtility.GetObjectReferenceCurveBindings(clip))
                        {
                            if (b.type != typeof(SpriteRenderer) || b.propertyName != "m_Sprite") continue;
                            fps = clip.frameRate;
                            foreach (var k in AnimationUtility.GetObjectReferenceCurve(clip, b))
                                if (k.value is Sprite s)
                                    w.Obj().K("t", k.time).Key("rect").Nums(s.rect.x, s.rect.y, s.rect.width, s.rect.height).EndObj();
                        }
                w.EndArr().K("fps", fps).EndObj();
            }
            w.EndArr();

            // -------- world texts (TMP signs)
            w.Key("texts").Arr();
            foreach (var t in Object.FindObjectsByType<TMPro.TMP_Text>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (Skip(t.gameObject) || t is TMPro.TextMeshProUGUI) continue;
                t.ForceMeshUpdate(true, true);
                var b = t.textBounds;
                w.Obj().K("id", IdOf(t.transform)).K("path", PathOf(t.transform)).K("text", t.text)
                 .Key("color").Col(t.color).K("size", t.fontSize).K("align", t.alignment.ToString())
                 .Key("bounds").Nums(b.center.x, b.center.y, b.center.z, b.extents.x, b.extents.y, b.extents.z)
                 .Key("m").Mat(t.transform.localToWorldMatrix)
                 .K("active", t.gameObject.activeInHierarchy).K("enabled", t.enabled).EndObj();
            }
            w.EndArr();

            // -------- lights
            w.Key("lights").Arr();
            foreach (var l in Object.FindObjectsByType<Light>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (Skip(l.gameObject)) continue;
                var fl = l.GetComponent<LightFlicker>();
                w.Obj().K("id", IdOf(l.transform)).K("path", PathOf(l.transform)).K("type", l.type.ToString())
                 .Key("color").Col(l.color).K("intensity", l.intensity).K("range", l.range).K("spot", l.spotAngle)
                 .K("shadows", l.shadows.ToString()).K("flicker", fl != null ? fl.amount : 0f).K("flickerSpeed", fl != null ? fl.speed : 0f)
                 .Key("m").Mat(l.transform.localToWorldMatrix)
                 .K("active", l.gameObject.activeInHierarchy).K("enabled", l.enabled).EndObj();
            }
            w.EndArr();

            // -------- particle systems placed in the scene (ambient FX, orb sparkles)
            w.Key("particles").Arr();
            foreach (var ps in Object.FindObjectsByType<ParticleSystem>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (Skip(ps.gameObject)) continue;
                UseMats(ps.GetComponent<ParticleSystemRenderer>().sharedMaterials);
                w.Obj().K("id", IdOf(ps.transform)).K("path", PathOf(ps.transform)).K("name", ps.gameObject.name)
                 .Key("m").Mat(ps.transform.localToWorldMatrix).K("active", ps.gameObject.activeInHierarchy)
                 .Key("ps"); Particle(w, ps);
                w.EndObj();
            }
            w.EndArr();

            // -------- trails (the orb's TrailRenderer)
            w.Key("trails").Arr();
            foreach (var tr in Object.FindObjectsByType<TrailRenderer>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                UseMats(tr.sharedMaterials);
                w.Obj().K("id", IdOf(tr.transform)).K("path", PathOf(tr.transform)).K("time", tr.time)
                 .K("width", tr.widthMultiplier * tr.widthCurve.Evaluate(0f)).K("mat", MatName(tr.sharedMaterial))
                 .Key("c0").Col(tr.colorGradient.Evaluate(0f)).Key("c1").Col(tr.colorGradient.Evaluate(1f)).EndObj();
            }
            w.EndArr();

            // -------- prefabs that the class HitAndClone spawns at runtime (sky lanterns, naga fireballs)
            w.Key("clonePrefabs").Arr();
            var seen = new HashSet<GameObject>();
            foreach (var hc in Object.FindObjectsByType<HitAndClone>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (hc.sourcePrefab == null || !seen.Add(hc.sourcePrefab.gameObject)) continue;
                var go = hc.sourcePrefab.gameObject;
                var mfs = go.GetComponentsInChildren<MeshFilter>(true).Where(f => f.sharedMesh != null).ToList();
                foreach (var f in mfs)
                {
                    meshes.Add(f.sharedMesh);
                    var mr = f.GetComponent<MeshRenderer>();
                    if (mr != null) UseMats(mr.sharedMaterials);
                }
                w.Obj().K("name", go.name).K("meshes", mfs.Count).Key("lights").Arr();
                foreach (var l in go.GetComponentsInChildren<Light>(true))
                {
                    var fl = l.GetComponent<LightFlicker>();
                    w.Obj().K("name", l.gameObject.name).K("type", l.type.ToString()).Key("color").Col(l.color)
                     .K("intensity", l.intensity).K("range", l.range).K("flicker", fl != null ? fl.amount : 0f).EndObj();
                }
                w.EndArr().EndObj();
            }
            w.EndArr();

            // -------- every FX prefab (one-shot bursts are spawned at runtime; TrailerRecorder logs where and when)
            w.Key("fx").Obj();
            foreach (var guid in AssetDatabase.FindAssets("t:Prefab", new[] { "Assets/_Game/Prefabs/FX" }))
            {
                var go = AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.GUIDToAssetPath(guid));
                var ps = go != null ? go.GetComponent<ParticleSystem>() : null;
                if (ps == null) continue;
                UseMats(go.GetComponent<ParticleSystemRenderer>().sharedMaterials);
                w.Key(go.name); Particle(w, ps);
            }
            w.EndObj();

            // -------- environment + post (ambientProbe = the radiance SH Unity's ambient lighting is evaluated from)
            DynamicGI.UpdateEnvironment();
            var sh = RenderSettings.ambientProbe;
            w.Key("ambientProbe").Arr();
            for (int ch = 0; ch < 3; ch++)
                for (int i = 0; i < 9; i++) w.Num(sh[ch, i]);
            w.EndArr();
            w.Key("env").Obj()
             .K("skybox", MatName(RenderSettings.skybox))
             .K("ambientMode", RenderSettings.ambientMode.ToString())
             .Key("ambientSky").Col(RenderSettings.ambientSkyColor)
             .Key("ambientEquator").Col(RenderSettings.ambientEquatorColor)
             .Key("ambientGround").Col(RenderSettings.ambientGroundColor)
             .K("fog", RenderSettings.fog).K("fogMode", RenderSettings.fogMode.ToString())
             .Key("fogColor").Col(RenderSettings.fogColor)
             .K("fogStart", RenderSettings.fogStartDistance).K("fogEnd", RenderSettings.fogEndDistance)
             .K("fogDensity", RenderSettings.fogDensity)
             .K("sun", RenderSettings.sun != null ? IdOf(RenderSettings.sun.transform) : "")
             .EndObj();
            if (RenderSettings.skybox != null) UseMats(new[] { RenderSettings.skybox });
            Post(w);

            // -------- game camera + solution path (for planning shots)
            var camGo = GameObject.FindWithTag("MainCamera");
            if (camGo != null)
            {
                var cam = camGo.GetComponent<Camera>();
                var follow = camGo.GetComponent<CameraFollow>();
                w.Key("camera").Obj().Key("m").Mat(camGo.transform.localToWorldMatrix).K("fov", cam.fieldOfView)
                 .K("near", cam.nearClipPlane).K("far", cam.farClipPlane);
                if (follow != null) w.Key("offset").Nums(follow.offset.x, follow.offset.y, follow.offset.z);
                w.EndObj();
            }
            var sol = GameObject.Find("_Solution");
            w.Key("solution").Arr();
            if (sol != null)
                foreach (var t in sol.transform.Cast<Transform>().OrderBy(t => t.name, StringComparer.Ordinal))
                    w.Obj().K("name", t.name).Key("p").Nums(t.position.x, t.position.y, t.position.z).EndObj();
            w.EndArr();

            // -------- materials (generic dump of every shader property)
            w.Key("materials").Obj();
            foreach (var kv in mats.OrderBy(k => k.Key, StringComparer.Ordinal))
            {
                w.Key(kv.Key);
                MaterialJson(w, kv.Value);
            }
            w.EndObj();
            w.EndObj();

            File.WriteAllText($"{dir}/layout.json", w.ToString(), new UTF8Encoding(false));
            meshes.Write($"{dir}/meshes.json", $"{dir}/meshes.bin");
            Debug.Log($"[PRATEEP] Trailer export {sceneName}: {nRend} renderers, {meshes.Count} meshes, {mats.Count} materials");
        }

        static string FullPath(Object asset)
        {
            var p = asset != null ? AssetDatabase.GetAssetPath(asset) : "";
            return string.IsNullOrEmpty(p) || !File.Exists(p) ? "" : Path.GetFullPath(p).Replace('\\', '/');
        }

        // ------------------------------------------------------------------------------------- particles
        static (float, float) MM(ParticleSystem.MinMaxCurve c)
        {
            switch (c.mode)
            {
                case ParticleSystemCurveMode.Constant: return (c.constant, c.constant);
                case ParticleSystemCurveMode.TwoConstants: return (c.constantMin, c.constantMax);
                default: return (c.curveMultiplier, c.curveMultiplier);
            }
        }

        static (Color, Color) MG(ParticleSystem.MinMaxGradient g)
        {
            switch (g.mode)
            {
                case ParticleSystemGradientMode.Color: return (g.color, g.color);
                case ParticleSystemGradientMode.TwoColors: return (g.colorMin, g.colorMax);
                default:
                    var gr = g.gradient ?? g.gradientMin;
                    return gr != null ? (gr.Evaluate(0f), gr.Evaluate(1f)) : (Color.white, Color.white);
            }
        }

        static void Particle(Jw w, ParticleSystem ps)
        {
            var main = ps.main;
            var (l0, l1) = MM(main.startLifetime);
            var (s0, s1) = MM(main.startSpeed);
            var (z0, z1) = MM(main.startSize);
            var (c0, c1) = MG(main.startColor);
            var em = ps.emission;
            int burst = 0;
            for (int i = 0; i < em.burstCount; i++) burst += (int)MM(em.GetBurst(i).count).Item2;
            var sh = ps.shape;
            var noise = ps.noise;
            var r = ps.GetComponent<ParticleSystemRenderer>();
            var audio = ps.GetComponent<AudioSource>();
            var alpha = ps.colorOverLifetime.enabled ? ps.colorOverLifetime.color.gradient : null;
            var size = ps.sizeOverLifetime;
            w.Obj().K("loop", main.loop).K("prewarm", main.prewarm).K("duration", main.duration)
             .Key("life").Nums(l0, l1).Key("speed").Nums(s0, s1).Key("size").Nums(z0, z1)
             .Key("c0").Col(c0).Key("c1").Col(c1).K("gravity", MM(main.gravityModifier).Item2)
             .K("space", main.simulationSpace.ToString()).K("max", main.maxParticles)
             .K("rate", MM(em.rateOverTime).Item2).K("burst", burst)
             .K("shape", sh.enabled ? sh.shapeType.ToString() : "None").K("radius", sh.radius).K("angle", sh.angle)
             .Key("shapeScale").Nums(sh.scale.x, sh.scale.y, sh.scale.z)
             .Key("shapeRot").Nums(sh.rotation.x, sh.rotation.y, sh.rotation.z)
             .K("noise", noise.enabled ? MM(noise.strength).Item2 : 0f).K("noiseFreq", noise.frequency)
             .K("mat", r != null ? MatName(r.sharedMaterial) : "")
             .K("mode", r != null ? r.renderMode.ToString() : "Billboard")
             .K("lengthScale", r != null ? r.lengthScale : 0f).K("velocityScale", r != null ? r.velocityScale : 0f)
             .K("sfx", audio != null && audio.clip != null ? audio.clip.name : "");
            w.Key("alpha").Arr();
            if (alpha != null)
                foreach (var a in alpha.alphaKeys) w.Nums(a.time, a.alpha);
            w.EndArr();
            w.Key("sizeCurve").Arr();
            if (size.enabled)
                for (int i = 0; i <= 4; i++) w.Num(size.size.Evaluate(i / 4f, 0.5f));
            w.EndArr();
            w.EndObj();
        }

        // ------------------------------------------------------------------------------------- post / materials
        static void Post(Jw w)
        {
            w.Key("post").Obj();
            foreach (var vol in Object.FindObjectsByType<Volume>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                if (!vol.isGlobal || vol.sharedProfile == null) continue;
                foreach (var comp in vol.sharedProfile.components)
                {
                    if (comp == null || !comp.active) continue;
                    w.Key(comp.GetType().Name).Obj();
                    foreach (var f in comp.GetType().GetFields(BindingFlags.Public | BindingFlags.Instance))
                    {
                        if (!typeof(VolumeParameter).IsAssignableFrom(f.FieldType)) continue;
                        var prm = f.GetValue(comp) as VolumeParameter;
                        if (prm == null || !prm.overrideState) continue;
                        var val = f.FieldType.GetProperty("value")?.GetValue(prm);
                        switch (val)
                        {
                            case float x: w.K(f.Name, x); break;
                            case int x: w.K(f.Name, x); break;
                            case bool x: w.K(f.Name, x); break;
                            case Color x: w.Key(f.Name).Col(x); break;
                            case Vector4 x: w.Key(f.Name).Nums(x.x, x.y, x.z, x.w); break;
                            case Vector3 x: w.Key(f.Name).Nums(x.x, x.y, x.z); break;
                            case Vector2 x: w.Key(f.Name).Nums(x.x, x.y); break;
                            case Enum x: w.K(f.Name, x.ToString()); break;
                        }
                    }
                    w.EndObj();
                }
            }
            w.EndObj();
        }

        static void MaterialJson(Jw w, Material m)
        {
            w.Obj().K("shader", m.shader != null ? m.shader.name : "").K("queue", m.renderQueue);
            w.Key("props").Obj();
            var sh = m.shader;
            for (int i = 0; sh != null && i < sh.GetPropertyCount(); i++)
            {
                var n = sh.GetPropertyName(i);
                switch (sh.GetPropertyType(i))
                {
                    case ShaderPropertyType.Color: w.Key(n).Col(m.GetColor(n)); break;
                    case ShaderPropertyType.Vector: var v = m.GetVector(n); w.Key(n).Nums(v.x, v.y, v.z, v.w); break;
                    case ShaderPropertyType.Float:
                    case ShaderPropertyType.Range: w.K(n, m.GetFloat(n)); break;
                    case ShaderPropertyType.Int: w.K(n, m.GetInteger(n)); break;
                    case ShaderPropertyType.Texture:
                        var t = m.GetTexture(n);
                        if (t == null) break;
                        var s = m.GetTextureScale(n);
                        var o = m.GetTextureOffset(n);
                        w.Key(n).Obj().K("path", FullPath(t)).Key("st").Nums(s.x, s.y, o.x, o.y).EndObj();
                        break;
                }
            }
            w.EndObj();
            w.Key("keywords").Strs(m.shaderKeywords);
            w.EndObj();
        }

        // ------------------------------------------------------------------------------------- mesh dump
        /// <summary>Unique meshes: float32 positions/normals/uv0 and int32 triangle lists per submesh.</summary>
        public class MeshDump
        {
            readonly Dictionary<Mesh, string> keys = new Dictionary<Mesh, string>();
            readonly Dictionary<string, Mesh> byKey = new Dictionary<string, Mesh>();
            public int Count => keys.Count;

            public string Add(Mesh m)
            {
                if (keys.TryGetValue(m, out var k)) return k;
                k = MeshKey(m);
                for (int i = 2; byKey.ContainsKey(k); i++) k = MeshKey(m) + "~" + i;
                keys[m] = k;
                byKey[k] = m;
                return k;
            }

            public void Write(string jsonPath, string binPath)
            {
                var w = new Jw();
                w.Obj();
                using (var fs = new FileStream(binPath, FileMode.Create))
                using (var bw = new BinaryWriter(fs))
                {
                    foreach (var kv in byKey.OrderBy(k => k.Key, StringComparer.Ordinal))
                    {
                        var m = kv.Value;
                        var v = m.vertices;
                        var n = m.normals;
                        var uv = m.uv;
                        w.Key(kv.Key).Obj().K("name", m.name).K("verts", v.Length);
                        w.K("pos", fs.Position);
                        foreach (var p in v) { bw.Write(p.x); bw.Write(p.y); bw.Write(p.z); }
                        if (n != null && n.Length == v.Length)
                        {
                            w.K("nrm", fs.Position);
                            foreach (var p in n) { bw.Write(p.x); bw.Write(p.y); bw.Write(p.z); }
                        }
                        if (uv != null && uv.Length == v.Length)
                        {
                            w.K("uv", fs.Position);
                            foreach (var p in uv) { bw.Write(p.x); bw.Write(p.y); }
                        }
                        w.Key("subs").Arr();
                        for (int s = 0; s < m.subMeshCount; s++)
                        {
                            if (m.GetTopology(s) != MeshTopology.Triangles) { w.Nums(-1, 0); continue; }
                            var tris = m.GetTriangles(s);
                            w.Nums(fs.Position, tris.Length);
                            foreach (var i in tris) bw.Write(i);
                        }
                        w.EndArr().EndObj();
                    }
                }
                w.EndObj();
                File.WriteAllText(jsonPath, w.ToString(), new UTF8Encoding(false));
            }
        }
    }

    // ----------------------------------------------------------------------------------------- tiny JSON writer
    /// <summary>Minimal streaming JSON writer (invariant culture).</summary>
    public sealed class Jw
    {
        static readonly CultureInfo Inv = CultureInfo.InvariantCulture;
        readonly StringBuilder sb = new StringBuilder(1 << 16);
        readonly Stack<bool> first = new Stack<bool>();
        bool afterKey;

        void Sep()
        {
            if (afterKey) { afterKey = false; return; }
            if (first.Count == 0) return;
            if (first.Peek()) { first.Pop(); first.Push(false); }
            else sb.Append(',');
        }

        void Esc(string s)
        {
            sb.Append('"');
            foreach (var ch in s ?? "")
            {
                switch (ch)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (ch < 0x20) sb.Append("\\u").Append(((int)ch).ToString("x4"));
                        else sb.Append(ch);
                        break;
                }
            }
            sb.Append('"');
        }

        static string F(double f) => double.IsNaN(f) || double.IsInfinity(f) ? "0" : f.ToString("0.######", Inv);

        public Jw Obj() { Sep(); sb.Append('{'); first.Push(true); return this; }
        public Jw EndObj() { first.Pop(); sb.Append('}'); return this; }
        public Jw Arr() { Sep(); sb.Append('['); first.Push(true); return this; }
        public Jw EndArr() { first.Pop(); sb.Append(']'); return this; }
        public Jw Key(string k) { Sep(); Esc(k); sb.Append(':'); afterKey = true; return this; }
        public Jw Str(string s) { Sep(); Esc(s); return this; }
        public Jw Num(double f) { Sep(); sb.Append(F(f)); return this; }
        public Jw Bool(bool b) { Sep(); sb.Append(b ? "true" : "false"); return this; }
        public Jw K(string k, string v) => Key(k).Str(v);
        public Jw K(string k, double v) => Key(k).Num(v);
        public Jw K(string k, bool v) => Key(k).Bool(v);

        public Jw Nums(params double[] v)
        {
            Sep();
            sb.Append('[');
            for (int i = 0; i < v.Length; i++) { if (i > 0) sb.Append(','); sb.Append(F(v[i])); }
            sb.Append(']');
            return this;
        }

        public Jw Strs(IEnumerable<string> v)
        {
            Arr();
            foreach (var s in v) Str(s);
            return EndArr();
        }

        public Jw Col(Color c) => Nums(c.r, c.g, c.b, c.a);

        /// <summary>Row-major 4x4 (Unity's m[row, col]).</summary>
        public Jw Mat(Matrix4x4 m) => Nums(m.m00, m.m01, m.m02, m.m03, m.m10, m.m11, m.m12, m.m13,
                                           m.m20, m.m21, m.m22, m.m23, m.m30, m.m31, m.m32, m.m33);

        public override string ToString() => sb.ToString();
    }
}
