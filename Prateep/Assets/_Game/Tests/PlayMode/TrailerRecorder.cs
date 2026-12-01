using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

/// <summary>
/// Records a stage while the Autopilot bot plays it, for the all-CG Blender trailer. Nothing is rendered: with
/// Time.captureDeltaTime = 1/60 the game advances exactly 1/60 s per frame, so the tape is a 60 Hz timeline of
/// every renderer that moves, appears or disappears, plus the game camera, the player and the gameplay events
/// (waypoints, FX bursts with their sound, animation clips). Ids are hierarchy sibling-index paths, the same as
/// TrailerExport's Edit-mode layout, so Blender can match the two.
/// Runs only when PRATEEP_TRAILER=1 (Tools/trailer.sh record), so the normal test suites never write trailer data.
/// Output: ../Trailer/data/&lt;Scene&gt;/replay.json, xforms.bin, camera.bin
/// </summary>
public class TrailerRecorder
{
    const string OutRoot = "../Trailer/data";

    [UnityTest, Timeout(1800000)]
    public IEnumerator Record_Stage1_LotusDawn() => Record("Stage1_LotusDawn", true, 300f);

    [UnityTest, Timeout(1800000)]
    public IEnumerator Record_Stage2_NagaRiver() => Record("Stage2_NagaRiver", true, 360f);

    [UnityTest, Timeout(1800000)]
    public IEnumerator Record_Stage3_YiPeng() => Record("Stage3_YiPeng", true, 420f);

    [UnityTest, Timeout(900000)]
    public IEnumerator Record_Ending() => Record("Ending", false, 24f);

    static IEnumerator Record(string scene, bool usePilot, float limit)
    {
        if (Environment.GetEnvironmentVariable("PRATEEP_TRAILER") != "1")
            Assert.Ignore("Trailer recording runs only with PRATEEP_TRAILER=1 (Tools/trailer.sh record)");
        LogAssert.ignoreFailingMessages = false;
        SceneManager.LoadScene(scene);
        yield return null;
        yield return null;
        Assert.AreEqual(scene, SceneManager.GetActiveScene().name, "scene did not load");

        Autopilot pilot = null;
        var tape = new Tape(scene);
        if (usePilot)
        {
            var player = GameObject.Find("Player");
            Assert.IsNotNull(player, "Player missing");
            var ball = (Behaviour)player.GetComponent("BallController");
            var jump = (Behaviour)player.GetComponent("CanJump");
            pilot = player.AddComponent<Autopilot>();
            pilot.power = (float)ball.GetType().GetField("power").GetValue(ball);
            pilot.jumpPower = (float)jump.GetType().GetField("jumpPower").GetValue(jump);
            pilot.maxAngular = (float)ball.GetType().GetField("maxSpeed").GetValue(ball);
            ball.enabled = false;
            jump.enabled = false;
            var solution = GameObject.Find("_Solution");
            Assert.IsNotNull(solution, "_Solution waypoints missing");
            pilot.waypoints = solution.transform.Cast<Transform>().OrderBy(t => t.name).ToList();
            pilot.onReached = (i, name) => tape.Event("wp", name, player.transform.position, i);
            tape.player = player.transform;
        }

        var go = new GameObject("TrailerTape");
        var mb = go.AddComponent<TapeDeck>();
        mb.tape = tape;
        UnityEngine.Object.DontDestroyOnLoad(go);
        Time.captureDeltaTime = 1f / Tape.Fps;
        try
        {
            while (SceneManager.GetActiveScene().name == scene && tape.frame / (float)Tape.Fps < limit)
            {
                if (pilot != null) Assert.IsFalse(pilot.failed, pilot.failReason);
                yield return null;
            }
        }
        finally
        {
            Time.captureDeltaTime = 0f;
            mb.tape = null;
            UnityEngine.Object.Destroy(go);
        }
        if (usePilot)
            Assert.AreNotEqual(scene, SceneManager.GetActiveScene().name, $"{scene} was not finished within {limit}s");
        tape.Event("end", SceneManager.GetActiveScene().name, Vector3.zero, -1);
        var dir = $"{OutRoot}/{scene}";
        tape.Write(dir);
        Debug.Log($"[PRATEEP] Trailer tape {scene}: {tape.frame + 1} frames ({(tape.frame + 1) / (float)Tape.Fps:F1}s), " +
                  $"{tape.Objects} objects, {tape.Samples} transform samples, {tape.Events} events -> {dir}");
    }
}

/// <summary>Calls the tape after every other LateUpdate of the frame.</summary>
[DefaultExecutionOrder(32000)]
public class TapeDeck : MonoBehaviour
{
    public Tape tape;

    void LateUpdate()
    {
        if (tape == null || SceneManager.GetActiveScene().name != tape.scene) return;
        tape.Capture();
    }
}

/// <summary>The recording itself (plain C# so it survives the scene change at the end of a stage).</summary>
public class Tape
{
    public const int Fps = 60;
    public readonly string scene;
    public int frame = -1;
    public Transform player;

    class Obj
    {
        public int idx, spawn;
        public string kind, id, path, mesh = "", meshName = "";
        public int verts;
        public string[] mats = new string[0];
        public bool isStatic, vis, vis0, alive = true, hasLast;
        public Renderer r;
        public Light l;
        public Transform t;
        public Matrix4x4 last;
    }

    readonly List<Obj> objs = new List<Obj>();
    readonly HashSet<UnityEngine.Object> known = new HashSet<UnityEngine.Object>();
    readonly HashSet<ParticleSystem> knownFx = new HashSet<ParticleSystem>();
    readonly Dictionary<Animation, HashSet<string>> anims = new Dictionary<Animation, HashSet<string>>();
    readonly List<string> vis = new List<string>();
    readonly List<string> matChanges = new List<string>();
    readonly List<string> events = new List<string>();
    readonly MemoryStream xf = new MemoryStream();
    readonly MemoryStream cam = new MemoryStream();
    readonly BinaryWriter xw, cw;
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    public int Objects => objs.Count;
    public int Samples => (int)(xf.Length / 56);
    public int Events => events.Count;

    public Tape(string scene)
    {
        this.scene = scene;
        xw = new BinaryWriter(xf);
        cw = new BinaryWriter(cam);
    }

    // ------------------------------------------------------------------------------------- ids (same as TrailerExport)
    static string IdOf(Transform t)
    {
        var parts = new List<int>();
        for (; t != null; t = t.parent) parts.Add(t.GetSiblingIndex());
        parts.Reverse();
        return string.Join("/", parts);
    }

    static string PathOf(Transform t)
    {
        var parts = new List<string>();
        for (; t != null; t = t.parent) parts.Add(t.name);
        parts.Reverse();
        return string.Join("/", parts);
    }

    static string MatName(Material m) => m == null ? "" : m.name.Replace(" (Instance)", "");

    static string MeshKey(Mesh m)
    {
#if UNITY_EDITOR
        var p = UnityEditor.AssetDatabase.GetAssetPath(m);
        if (!string.IsNullOrEmpty(p)) return p + "#" + m.name;
#endif
        return "inst:" + m.name + ":" + m.vertexCount;
    }

    static bool Skip(GameObject go) => go.layer == 8 || go.layer == 9 || go.CompareTag("EditorOnly");

    // ------------------------------------------------------------------------------------- capture
    public void Capture()
    {
        frame++;
        Scan();
        foreach (var o in objs)
        {
            if (!o.alive) continue;
            bool gone = o.kind == "renderer" ? o.r == null : o.kind == "light" ? o.l == null : o.t == null;
            if (gone)
            {
                o.alive = false;
                if (o.vis) vis.Add($"[{frame},{o.idx},0]");
                o.vis = false;
                continue;
            }
            var go = o.kind == "renderer" ? o.r.gameObject : o.kind == "light" ? o.l.gameObject : o.t.gameObject;
            bool v = go.activeInHierarchy && (o.kind == "renderer" ? o.r.enabled : o.kind == "light" ? o.l.enabled : true);
            if (v != o.vis)
            {
                vis.Add($"[{frame},{o.idx},{(v ? 1 : 0)}]");
                o.vis = v;
            }
            if (!o.isStatic)
            {
                var m = go.transform.localToWorldMatrix;
                if (!o.hasLast || Differs(m, o.last))
                {
                    xw.Write(frame);
                    xw.Write(o.idx);
                    for (int row = 0; row < 3; row++)
                        for (int col = 0; col < 4; col++)
                            xw.Write(m[row, col]);
                    o.last = m;
                    o.hasLast = true;
                }
            }
            if (o.kind == "renderer" && frame % 10 == 0)
            {
                var names = o.r.sharedMaterials.Select(MatName).ToArray();
                if (!names.SequenceEqual(o.mats))
                {
                    o.mats = names;
                    matChanges.Add($"[{frame},{o.idx},{JsonStrs(names)}]");
                }
            }
        }
        var c = Camera.main;
        if (c != null)
        {
            var m = c.transform.localToWorldMatrix;
            cw.Write(frame);
            for (int row = 0; row < 3; row++)
                for (int col = 0; col < 4; col++)
                    cw.Write(m[row, col]);
            cw.Write(c.fieldOfView);
        }
        foreach (var kv in anims)
        {
            if (kv.Key == null) continue;
            foreach (AnimationState st in kv.Key)
            {
                bool playing = kv.Key.IsPlaying(st.name);
                if (playing && kv.Value.Add(st.name))
                    Event("anim", st.name, kv.Key.transform.position, -1, IdOf(kv.Key.transform), PathOf(kv.Key.transform));
                else if (!playing) kv.Value.Remove(st.name);
            }
        }
    }

    static bool Differs(Matrix4x4 a, Matrix4x4 b)
    {
        for (int i = 0; i < 16; i++)
            if (Mathf.Abs(a[i] - b[i]) > 1e-4f) return true;
        return false;
    }

    void Scan()
    {
        if (frame == 0 && player != null) Add(new Obj { kind = "node", t = player, id = IdOf(player), path = PathOf(player) });
        foreach (var r in UnityEngine.Object.FindObjectsByType<Renderer>(FindObjectsInactive.Include, FindObjectsSortMode.None))
        {
            if (!known.Add(r)) continue;
            if (r is ParticleSystemRenderer || r is TrailRenderer || r is LineRenderer || r is SpriteRenderer) continue;
            if (Skip(r.gameObject) || r.GetComponent("TextMeshPro") != null) continue;
            var mf = r.GetComponent<MeshFilter>();
            var o = new Obj { kind = "renderer", r = r, id = IdOf(r.transform), path = PathOf(r.transform), isStatic = r.isPartOfStaticBatch };
            if (mf != null && mf.sharedMesh != null && !r.isPartOfStaticBatch)
            {
                o.mesh = MeshKey(mf.sharedMesh);
                o.meshName = mf.sharedMesh.name;
                o.verts = mf.sharedMesh.vertexCount;
            }
            o.mats = r.sharedMaterials.Select(MatName).ToArray();
            Add(o);
        }
        foreach (var l in UnityEngine.Object.FindObjectsByType<Light>(FindObjectsInactive.Include, FindObjectsSortMode.None))
        {
            if (!known.Add(l) || Skip(l.gameObject)) continue;
            Add(new Obj { kind = "light", l = l, id = IdOf(l.transform), path = PathOf(l.transform) });
        }
        foreach (var ps in UnityEngine.Object.FindObjectsByType<ParticleSystem>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
        {
            if (!knownFx.Add(ps) || frame == 0) continue; // the ones present at start are in the layout
            if (ps.transform.parent != null && ps.transform.parent.GetComponentInParent<ParticleSystem>() != null) continue;
            var name = ps.gameObject.name.Replace("(Clone)", "").Trim();
            Event("fx", name, ps.transform.position, -1, "", PathOf(ps.transform), ps.transform.rotation);
        }
        foreach (var a in UnityEngine.Object.FindObjectsByType<Animation>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            if (!anims.ContainsKey(a)) anims[a] = new HashSet<string>();
    }

    void Add(Obj o)
    {
        o.idx = objs.Count;
        o.spawn = frame;
        var go = o.kind == "renderer" ? o.r.gameObject : o.kind == "light" ? o.l.gameObject : o.t.gameObject;
        o.vis = go.activeInHierarchy && (o.kind == "renderer" ? o.r.enabled : o.kind == "light" ? o.l.enabled : true);
        o.vis0 = o.vis;
        objs.Add(o);
    }

    public void Event(string type, string name, Vector3 pos, int index, string id = "", string path = "",
                      Quaternion? rot = null)
    {
        var sb = new StringBuilder();
        sb.Append("{\"f\":").Append(Math.Max(frame, 0)).Append(",\"type\":").Append(JsonStr(type))
          .Append(",\"name\":").Append(JsonStr(name)).Append(",\"p\":[").Append(F(pos.x)).Append(',').Append(F(pos.y))
          .Append(',').Append(F(pos.z)).Append(']');
        if (rot.HasValue)
        {
            var q = rot.Value;
            sb.Append(",\"q\":[").Append(F(q.x)).Append(',').Append(F(q.y)).Append(',').Append(F(q.z)).Append(',').Append(F(q.w)).Append(']');
        }
        if (index >= 0) sb.Append(",\"i\":").Append(index);
        if (!string.IsNullOrEmpty(id)) sb.Append(",\"id\":").Append(JsonStr(id));
        if (!string.IsNullOrEmpty(path)) sb.Append(",\"path\":").Append(JsonStr(path));
        if (player != null) sb.Append(",\"player\":[").Append(F(player.position.x)).Append(',').Append(F(player.position.y))
                              .Append(',').Append(F(player.position.z)).Append(']');
        sb.Append('}');
        events.Add(sb.ToString());
    }

    // ------------------------------------------------------------------------------------- output
    static string F(float f) => float.IsNaN(f) || float.IsInfinity(f) ? "0" : f.ToString("0.#####", Inv);

    static string JsonStr(string s)
    {
        var sb = new StringBuilder("\"");
        foreach (var ch in s ?? "")
        {
            if (ch == '"' || ch == '\\') sb.Append('\\').Append(ch);
            else if (ch < 0x20) sb.Append("\\u").Append(((int)ch).ToString("x4"));
            else sb.Append(ch);
        }
        return sb.Append('"').ToString();
    }

    static string JsonStrs(IEnumerable<string> v) => "[" + string.Join(",", v.Select(JsonStr)) + "]";

    public void Write(string dir)
    {
        Directory.CreateDirectory(dir);
        xw.Flush();
        cw.Flush();
        File.WriteAllBytes($"{dir}/xforms.bin", xf.ToArray());
        File.WriteAllBytes($"{dir}/camera.bin", cam.ToArray());
        var sb = new StringBuilder();
        sb.Append("{\"scene\":").Append(JsonStr(scene)).Append(",\"fps\":").Append(Fps).Append(",\"frames\":").Append(frame + 1)
          .Append(",\"xforms\":\"xforms.bin\",\"xformRecord\":\"int32 frame, int32 obj, float32[12] rows 0-2 of localToWorld\"")
          .Append(",\"camera\":\"camera.bin\",\"cameraRecord\":\"int32 frame, float32[12] rows 0-2, float32 fov\"");
        sb.Append(",\n\"objects\":[");
        for (int i = 0; i < objs.Count; i++)
        {
            var o = objs[i];
            if (i > 0) sb.Append(",\n");
            sb.Append("{\"idx\":").Append(o.idx).Append(",\"kind\":").Append(JsonStr(o.kind)).Append(",\"id\":").Append(JsonStr(o.id))
              .Append(",\"path\":").Append(JsonStr(o.path)).Append(",\"spawn\":").Append(o.spawn)
              .Append(",\"static\":").Append(o.isStatic ? "true" : "false").Append(",\"vis0\":").Append(o.vis0 ? "true" : "false");
            if (o.kind == "renderer")
                sb.Append(",\"mesh\":").Append(JsonStr(o.mesh)).Append(",\"meshName\":").Append(JsonStr(o.meshName))
                  .Append(",\"verts\":").Append(o.verts).Append(",\"mats\":").Append(JsonStrs(o.mats));
            sb.Append('}');
        }
        sb.Append("],\n\"vis\":[").Append(string.Join(",", vis));
        sb.Append("],\n\"mats\":[").Append(string.Join(",", matChanges));
        sb.Append("],\n\"events\":[\n").Append(string.Join(",\n", events));
        sb.Append("]}\n");
        File.WriteAllText($"{dir}/replay.json", sb.ToString(), new UTF8Encoding(false));
    }
}
