using System;
using System.Collections;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Threading.Tasks;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

/// <summary>
/// Records real gameplay footage for the how-to-play tutorial video. The Autopilot bot plays a stage (or a short
/// scripted demo runs) while every frame is rendered at 1920x1080 and saved as a JPG. Time.captureDeltaTime = 1/30
/// makes the game advance exactly one video frame per Unity frame, however long the capture of a frame takes.
///
/// The HUD and the menus are Screen Space - Overlay canvases, which a camera render never contains. While recording,
/// every canvas is re-bound to a private UI camera (Screen Space - Camera, no post-processing) and drawn twice per
/// frame, over black and over white. The difference between the two gives every pixel's exact transmittance whatever
/// blend mode the UI and TextMeshPro shaders use, and the UI is laid over the game camera's image in linear light, the
/// way the overlay is composited on screen in the game (so bloom, vignette and grading stay off the HUD).
///
/// take.json, next to the frames, holds what the edit needs: the key input the bot's torque amounts to, waypoint /
/// FX (with the sound each FX plays) / animation / respawn / pause / scene events, and the on-screen rectangles of the
/// puzzle objects and of the HUD elements, for callouts.
/// Runs only with PRATEEP_TUTORIAL=1 (Tools/tutorial.sh record); PRATEEP_TAKES=a,b records only those takes
/// (the "spike" take, a 4 s capture check, runs only when named).
/// Output: ../Tutorial/rec/&lt;take&gt;/f_00000.jpg ... and take.json
/// </summary>
public class TutorialRecorder
{
    const string OutRoot = "../Tutorial/rec";
    const string Stage1 = "Stage1_LotusDawn", Stage2 = "Stage2_NagaRiver", Stage3 = "Stage3_YiPeng";

    [UnityTest, Timeout(600000)]
    public IEnumerator Take_spike() => Take("spike", Stage1, Spike);

    [UnityTest, Timeout(900000)]
    public IEnumerator Take_menu() => Take("menu", "MainMenu", Menu, Stage1); // ends inside Stage 1, so warm it too

    [UnityTest, Timeout(2400000)]
    public IEnumerator Take_stage1() => Take("stage1", Stage1, s => FullStage(s, 300f));

    [UnityTest, Timeout(2400000)]
    public IEnumerator Take_stage2() => Take("stage2", Stage2, s => FullStage(s, 360f));

    [UnityTest, Timeout(2400000)]
    public IEnumerator Take_stage3() => Take("stage3", Stage3, s => FullStage(s, 420f));

    [UnityTest, Timeout(900000)]
    public IEnumerator Take_fall() => Take("fall", Stage1, Fall);

    [UnityTest, Timeout(900000)]
    public IEnumerator Take_pause_restart() => Take("pause_restart", Stage1, PauseRestart);

    [UnityTest, Timeout(900000)]
    public IEnumerator Take_lanterns_wrong() => Take("lanterns_wrong", Stage3, LanternsWrong, startRolling: false);

    [UnityTest, Timeout(900000)]
    public IEnumerator Take_ending() => Take("ending", "Ending", s => Seconds(s, 16f));

    // ------------------------------------------------------------------------------------------------- runner
    static IEnumerator Take(string take, string scene, Func<Shoot, IEnumerator> script, string warm = null,
                            bool startRolling = true)
    {
        if (Environment.GetEnvironmentVariable("PRATEEP_TUTORIAL") != "1")
            Assert.Ignore("Tutorial recording runs only with PRATEEP_TUTORIAL=1 (Tools/tutorial.sh record)");
        var only = (Environment.GetEnvironmentVariable("PRATEEP_TAKES") ?? "")
            .Split(new[] { ',', ' ', ';' }, StringSplitOptions.RemoveEmptyEntries);
        if (only.Length > 0 ? !only.Contains(take) : take == "spike")
            Assert.Ignore($"take {take} not requested");
        LogAssert.ignoreFailingMessages = false;

        var dir = Path.GetFullPath(Path.Combine(OutRoot, take));
        Directory.CreateDirectory(dir);
        foreach (var old in Directory.GetFiles(dir)) File.Delete(old); // the folder itself may be open elsewhere
        // The game's UI timers (title card, controls hint, fades) run on the real clock, not on captureDeltaTime, so
        // the recorder paces every frame to 1/30 s of real time. A first load stalls for most of a second (shader and
        // pipeline warm-up), which would rush those timers, so each scene is loaded once unrecorded beforehand.
        var shoot = Shoot.Begin(take, dir);
        Time.captureDeltaTime = 1f / Shoot.Fps;
        bool ok = false;
        try
        {
            shoot.preroll = true;
            foreach (var w in new[] { warm, scene }.Where(n => n != null))
            {
                SceneManager.LoadScene(w);
                yield return GameSeconds(1.5f);
            }
            shoot.preroll = false;
            shoot.rolling = startRolling;
            SceneManager.LoadScene(scene);
            yield return null;
            yield return null;
            Assert.AreEqual(scene, SceneManager.GetActiveScene().name, "scene did not load");
            yield return script(shoot);
            ok = true;
        }
        finally
        {
            Time.captureDeltaTime = 0f;
            shoot.Finish(ok);
        }
    }

    /// <summary>Lets the given recorded time pass (or stops early); fails as soon as the bot is stuck.</summary>
    static IEnumerator Seconds(Shoot s, float seconds, Func<bool> stop = null)
    {
        int end = s.frame + Mathf.RoundToInt(seconds * Shoot.Fps);
        int guard = Mathf.RoundToInt(seconds * Shoot.Fps) * 4 + 600;
        while (s.frame < end && guard-- > 0)
        {
            if (s.pilot != null) Assert.IsFalse(s.pilot.failed, s.pilot.failReason);
            if (stop != null && stop()) yield break;
            yield return null;
        }
    }

    /// <summary>Lets game time pass while nothing is being recorded.</summary>
    static IEnumerator GameSeconds(float seconds)
    {
        int n = Mathf.RoundToInt(seconds * Shoot.Fps);
        for (int i = 0; i < n; i++) yield return null;
    }

    static List<Transform> Solution()
    {
        var solution = GameObject.Find("_Solution");
        Assert.IsNotNull(solution, "_Solution waypoints missing");
        return solution.transform.Cast<Transform>().OrderBy(t => t.name).ToList();
    }

    static Transform Waypoint(string name, Vector3 pos)
    {
        var t = new GameObject(name).transform;
        t.position = pos;
        return t;
    }

    static object Flow()
    {
        var type = Type.GetType("GameFlow, Assembly-CSharp");
        Assert.IsNotNull(type, "GameFlow type missing");
        var flow = type.GetProperty("Instance").GetValue(null);
        Assert.IsNotNull(flow, "no GameFlow in the scene");
        return flow;
    }

    static void FlowCall(string method)
    {
        var flow = Flow();
        flow.GetType().GetMethod(method).Invoke(flow, null);
    }

    // ------------------------------------------------------------------------------------------------- takes
    static IEnumerator Spike(Shoot s)
    {
        s.dumpLayersAt = 60;
        s.AttachPilot(Solution());
        yield return Seconds(s, 4f);
    }

    static IEnumerator FullStage(Shoot s, float limit)
    {
        var scene = SceneManager.GetActiveScene().name;
        s.stopOnSceneChange = true;
        s.AttachPilot(Solution());
        yield return Seconds(s, limit, () => SceneManager.GetActiveScene().name != scene);
        Assert.AreNotEqual(scene, SceneManager.GetActiveScene().name, $"{scene} was not finished within {limit}s");
    }

    /// <summary>Main menu: the camera orbits, then Play is pointed at, pressed and clicked; it ends inside Stage 1.</summary>
    static IEnumerator Menu(Shoot s)
    {
        yield return Seconds(s, 6f);
        var play = GameObject.Find("Button_Play");
        Assert.IsNotNull(play, "Button_Play missing");
        var ped = new PointerEventData(EventSystem.current) { button = PointerEventData.InputButton.Left };
        ExecuteEvents.Execute(play, ped, ExecuteEvents.pointerEnterHandler);
        s.Event("hover", "Button_Play", play.transform.position);
        yield return Seconds(s, 0.8f);
        ExecuteEvents.Execute(play, ped, ExecuteEvents.pointerDownHandler);
        s.Event("press", "Button_Play", play.transform.position);
        yield return Seconds(s, 0.2f);
        ExecuteEvents.Execute(play, ped, ExecuteEvents.pointerUpHandler);
        s.Event("click", "Button_Play", play.transform.position);
        ExecuteEvents.Execute(play, ped, ExecuteEvents.pointerClickHandler);
        yield return Seconds(s, 8f, () => SceneManager.GetActiveScene().name == Stage1);
        Assert.AreEqual(Stage1, SceneManager.GetActiveScene().name, "Play did not open Stage 1");
        yield return Seconds(s, 5f);
    }

    /// <summary>Stage 1: across the first lotus pad, then a jump that misses pad 2 and lands in the pond; the orb
    /// reappears at the checkpoint lamp.</summary>
    static IEnumerator Fall(Shoot s)
    {
        var sol = Solution();
        int cut = sol.FindIndex(t => t.name.StartsWith("WP06"));
        Assert.Greater(cut, 0, "WP06 (take-off on pad 1) not found");
        var route = sol.Take(cut + 1).ToList();
        route.Add(Waypoint("WP07 miss", new Vector3(-2.6f, 0.5f, 24.2f))); // open water left of pad 2
        s.AttachPilot(route);
        int before = s.Respawns;
        yield return Seconds(s, 40f, () => s.Respawns > before);
        Assert.Greater(s.Respawns, before, "the orb never fell in the water");
        yield return Seconds(s, 3.5f);
    }

    /// <summary>Stage 1: Esc (pause menu) for 4 s, resume, then R (restart: fade, reload, title card).</summary>
    static IEnumerator PauseRestart(Shoot s)
    {
        s.AttachPilot(Solution());
        yield return Seconds(s, 6.5f);
        s.Event("key", "Esc", Vector3.zero);
        FlowCall("TogglePause");
        yield return Seconds(s, 4f);
        s.Event("key", "Esc", Vector3.zero);
        FlowCall("TogglePause");
        yield return Seconds(s, 1.5f);
        int loads = s.SceneLoads;
        s.Event("key", "R", Vector3.zero);
        FlowCall("Restart");
        yield return Seconds(s, 6f, () => s.SceneLoads > loads);
        Assert.Greater(s.SceneLoads, loads, "restart did not reload the stage");
        yield return Seconds(s, 4.5f);
    }

    /// <summary>Stage 3: the orb starts in the lantern courtyard and steps on the blue plate first (the mural says red
    /// first), so the lock plays its wrong-order feedback and resets.</summary>
    static IEnumerator LanternsWrong(Shoot s)
    {
        s.rolling = false;
        var player = GameObject.Find("Player");
        Assert.IsNotNull(player, "Player missing");
        var rb = player.GetComponent<Rigidbody>();
        var courtyard = new Vector3(23.66f, 0.6f, 20.83f);
        rb.position = courtyard;
        player.transform.position = courtyard;
        rb.linearVelocity = Vector3.zero;
        rb.angularVelocity = Vector3.zero;
        yield return GameSeconds(6f); // the follow camera settles and the title card fades away
        var blue = GameObject.Find("LanternPlate_Blue");
        Assert.IsNotNull(blue, "LanternPlate_Blue missing");
        s.rolling = true;
        var plate = blue.transform.position;
        s.AttachPilot(new List<Transform>
        {
            Waypoint("WP00 courtyard", courtyard),
            Waypoint("WP01 precise blue wait 12", new Vector3(plate.x, 0.62f, plate.z)),
        });
        int before = s.Count("fx", "FX_Wrong");
        yield return Seconds(s, 15f, () => s.Count("fx", "FX_Wrong") > before);
        Assert.Greater(s.Count("fx", "FX_Wrong"), before, "no wrong-order feedback");
        yield return Seconds(s, 3f);
    }
}

/// <summary>The camera, compositor and logger of one take (lives across scene loads).</summary>
[DefaultExecutionOrder(32000)]
public class Shoot : MonoBehaviour
{
    public const int Fps = 30, W = 1920, H = 1080, Quality = 92, UiLayer = 31;
    public string take, dir;
    public int frame = -1;
    public bool rolling = true, stopOnSceneChange, preroll;
    public int dumpLayersAt = -1;
    public Autopilot pilot;
    public int SceneLoads { get; private set; }

    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    // puzzle objects whose on-screen rectangle is logged every frame (all objects with that exact name)
    static readonly Dictionary<string, string[]> TargetNames = new Dictionary<string, string[]>
    {
        ["Stage1_LotusDawn"] = new[]
        {
            "Player", "Gong", "BridgePivot", "LotusPad1", "LotusPad2", "LotusPad3", "LotusPad4", "LotusPad5", "Checkpoint",
            "Jewel_Blue", "Jewel_Green", "Jewel_Pink", "SecretBambooWall", "LotusSwitch", "SumPratu", "Seal_Blue",
            "Seal_Green", "Seal_Pink", "PrateepAltar", "Signboard",
        },
        ["Stage2_NagaRiver"] = new[]
        {
            "Player", "WindVent", "SilaStone", "HeavyPlate", "Floodgate", "LotusSwitch", "Checkpoint", "StepStone1",
            "StepStone2", "StepStone3", "StepStone4", "RoyalBarge", "DrawbridgePivot", "PrateepAltar", "Signboard",
            "NagaWatcher",
        },
        ["Stage3_YiPeng"] = new[]
        {
            "Player", "BellTower", "GoldenBell", "Shelf1", "Shelf2", "Shelf3", "Kala", "MoonGate", "Gong", "SacredFlame1",
            "SacredFlame2", "SacredFlame3", "NagaWell", "SeerStone", "PathGlow", "LanternPlate_Red", "LanternPlate_Gold",
            "LanternPlate_Blue", "MuralFrame", "TempleGate", "PrateepAltar", "Checkpoint", "Signboard", "Prang",
        },
    };

    // UI elements whose screen rectangle and opacity are logged when they change
    static readonly HashSet<string> UiNames = new HashSet<string>
    {
        "HUD", "StageLabel", "Slot1", "Slot2", "Slot3", "Lit", "ControlsHint", "TitleCard", "Subtitle", "StageClear",
        "PausePanel", "Box", "Buttons", "Title", "Emblem", "Footer", "Fader", "FadeOverlay",
    };

    Camera uiCam;
    RenderTexture sceneRT, uiBlackRT, uiWhiteRT;
    bool armed, stopped, sceneFresh = true, inCapture;
    double lastReal, paceNext, paceStart;
    int paceResets;
    Transform player;
    Component respawnable;
    PropertyInfo respawnCount, flowPaused;
    object flow;
    bool wasPaused;
    int lastRespawns;
    string lastCam = "";

    readonly HashSet<Canvas> boundCanvases = new HashSet<Canvas>();
    readonly HashSet<Camera> boundCameras = new HashSet<Camera>();
    readonly HashSet<ParticleSystem> knownFx = new HashSet<ParticleSystem>();
    readonly Dictionary<Animation, HashSet<string>> anims = new Dictionary<Animation, HashSet<string>>();
    readonly Dictionary<AudioSource, bool> audio = new Dictionary<AudioSource, bool>();
    readonly Dictionary<string, int> counts = new Dictionary<string, int>();
    readonly List<string> events = new List<string>();
    readonly List<string> scenes = new List<string>(), cams = new List<string>();

    // per-frame columns
    readonly List<float> colT = new List<float>(), colUdt = new List<float>(), colRdt = new List<float>();
    readonly List<float> colH = new List<float>(), colV = new List<float>();
    readonly List<int> colScene = new List<int>(), colCam = new List<int>(), colPaused = new List<int>();
    readonly List<Vector3> colPlayer = new List<Vector3>();

    class Track
    {
        public Transform t;
        public Renderer[] rs;
        public readonly List<int[]> v = new List<int[]>();
    }

    class UiTrack
    {
        public RectTransform rt;
        public CanvasGroup[] groups;
        public readonly List<string> changes = new List<string>();
        public string last = "";
    }

    readonly Dictionary<string, Track> tracks = new Dictionary<string, Track>();
    readonly Dictionary<string, UiTrack> uiTracks = new Dictionary<string, UiTrack>();

    // GPU readback -> composite -> JPG pipeline
    struct Pending
    {
        public int f;
        public AsyncGPUReadbackRequest s, b, w;
    }

    readonly Queue<Pending> queue = new Queue<Pending>();
    readonly List<int> missing = new List<int>();
    readonly List<Task> workers = new List<Task>();
    readonly ConcurrentBag<byte[]> pool = new ConcurrentBag<byte[]>();
    int written;
    static int MaxWorkers => Mathf.Clamp(SystemInfo.processorCount - 2, 2, 8);

    public int Respawns => respawnCount != null && respawnable != null ? (int)respawnCount.GetValue(respawnable) : 0;
    public int Count(string type, string name) => counts.TryGetValue(type + "|" + name, out var n) ? n : 0;

    // ------------------------------------------------------------------------------------------------- setup
    public static Shoot Begin(string take, string dir)
    {
        var go = new GameObject("TutorialShoot");
        DontDestroyOnLoad(go);
        var s = go.AddComponent<Shoot>();
        s.take = take;
        s.dir = dir;
        s.sceneRT = MakeRT("TutorialScene");
        s.uiBlackRT = MakeRT("TutorialUIBlack");
        s.uiWhiteRT = MakeRT("TutorialUIWhite");

        // the UI camera sits away from every level and sees only the UI layer, which the game cameras stop seeing
        var camGo = new GameObject("TutorialUICam");
        DontDestroyOnLoad(camGo);
        camGo.transform.position = new Vector3(0f, -300f, 0f);
        var cam = camGo.AddComponent<Camera>();
        cam.enabled = false; // rendered only on request
        cam.clearFlags = CameraClearFlags.SolidColor;
        cam.backgroundColor = Color.clear;
        cam.cullingMask = 1 << UiLayer;
        cam.nearClipPlane = 0.1f;
        cam.farClipPlane = 10f;
        cam.allowHDR = false;
        cam.allowMSAA = false;
        cam.targetTexture = s.uiBlackRT; // its pixel size lays the canvases out at 1920x1080
        var data = camGo.AddComponent<UniversalAdditionalCameraData>();
        data.renderPostProcessing = false;
        data.antialiasing = AntialiasingMode.None;
        data.renderShadows = false;
        data.dithering = false;
        data.requiresColorOption = CameraOverrideOption.Off;
        data.requiresDepthOption = CameraOverrideOption.Off;
        s.uiCam = cam;

        SceneManager.sceneLoaded += s.OnSceneLoaded;
        s.lastReal = Time.realtimeSinceStartupAsDouble;
        return s;
    }

    static RenderTexture MakeRT(string name)
    {
        var rt = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB)
        {
            name = name,
            antiAliasing = 1,
        };
        rt.Create();
        return rt;
    }

    void OnSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        if (stopped) return;
        boundCanvases.Clear();
        boundCameras.Clear();
        if (preroll)
        {
            BindCanvases(); // warm-up load: only the dry renders use it
            return;
        }
        if (armed && stopOnSceneChange)
        {
            stopped = true; // a stage take ends with its white fade, before the next stage's first frame
            return;
        }
        armed = true;
        SceneLoads++;
        Event("scene", scene.name, Vector3.zero);
        if (!scenes.Contains(scene.name)) scenes.Add(scene.name);
        sceneFresh = true;
        BindCanvases(); // before the scene's first Update, so the canvas scalers already see 1920x1080
        var p = GameObject.Find("Player");
        player = p != null ? p.transform : null;
        respawnable = p != null ? p.GetComponent("Respawnable") : null;
        respawnCount = respawnable != null ? respawnable.GetType().GetProperty("RespawnCount") : null;
        lastRespawns = Respawns;
        var flowType = Type.GetType("GameFlow, Assembly-CSharp");
        flow = flowType?.GetProperty("Instance")?.GetValue(null);
        flowPaused = flowType?.GetProperty("Paused");
        wasPaused = false;
        AddTargets(scene.name);
    }

    public Autopilot AttachPilot(List<Transform> waypoints)
    {
        var p = GameObject.Find("Player");
        Assert.IsNotNull(p, "Player missing");
        var ball = (Behaviour)p.GetComponent("BallController");
        var jump = (Behaviour)p.GetComponent("CanJump");
        Assert.IsNotNull(ball, "class BallController missing on Player");
        Assert.IsNotNull(jump, "class CanJump missing on Player");
        var pilotNew = p.AddComponent<Autopilot>();
        pilotNew.power = (float)ball.GetType().GetField("power").GetValue(ball);
        pilotNew.jumpPower = (float)jump.GetType().GetField("jumpPower").GetValue(jump);
        pilotNew.maxAngular = (float)ball.GetType().GetField("maxSpeed").GetValue(ball);
        ball.enabled = false; // the class scripts would read zero keyboard input in batch mode anyway
        jump.enabled = false;
        pilotNew.waypoints = waypoints;
        var tr = p.transform;
        pilotNew.onReached = (i, name) => Event("wp", name, tr.position, "\"i\":" + i);
        pilotNew.onJump = () => Event("jump", "Space", tr.position);
        pilot = pilotNew;
        return pilotNew;
    }

    void BindCanvases()
    {
        foreach (var cv in FindObjectsByType<Canvas>(FindObjectsInactive.Include))
        {
            if (cv == null || !cv.isRootCanvas || !boundCanvases.Add(cv)) continue;
            if (cv.renderMode == RenderMode.ScreenSpaceOverlay)
            {
                cv.renderMode = RenderMode.ScreenSpaceCamera;
                cv.worldCamera = uiCam;
                cv.planeDistance = 1f;
            }
            foreach (var t in cv.GetComponentsInChildren<Transform>(true))
                t.gameObject.layer = UiLayer;
            if (preroll) continue;
            foreach (var rt in cv.GetComponentsInChildren<RectTransform>(true))
            {
                if (!UiNames.Contains(rt.name) && !rt.name.StartsWith("Button_")) continue;
                var key = RelPath(rt, cv.transform);
                if (uiTracks.ContainsKey(key)) key += "@" + SceneLoads;
                uiTracks[key] = new UiTrack { rt = rt, groups = rt.GetComponentsInParent<CanvasGroup>(true) };
            }
        }
    }

    void BindCameras()
    {
        foreach (var c in Camera.allCameras)
        {
            if (c == uiCam || !boundCameras.Add(c)) continue;
            c.aspect = (float)W / H;
            c.cullingMask &= ~(1 << UiLayer);
        }
    }

    static string RelPath(Transform t, Transform root)
    {
        var parts = new List<string>();
        for (var x = t; x != null; x = x.parent)
        {
            parts.Add(x.name);
            if (x == root) break;
        }
        parts.Reverse();
        return string.Join("/", parts);
    }

    void AddTargets(string scene)
    {
        if (!TargetNames.TryGetValue(scene, out var names)) return;
        var wanted = new HashSet<string>(names);
        var found = FindObjectsByType<Transform>(FindObjectsInactive.Include)
            .Where(t => wanted.Contains(t.name) && !t.CompareTag("EditorOnly") && t.gameObject.scene.name == scene)
            .GroupBy(t => t.name);
        foreach (var g in found)
        {
            var list = g.ToList();
            foreach (var t in list)
            {
                var key = list.Count == 1
                    ? t.name
                    : $"{t.name}@{Mathf.RoundToInt(t.position.x)},{Mathf.RoundToInt(t.position.z)}";
                if (tracks.ContainsKey(key)) key += "#" + SceneLoads;
                var tr = new Track
                {
                    t = t,
                    rs = t.GetComponentsInChildren<Renderer>(true)
                        .Where(r => !(r is ParticleSystemRenderer) && !(r is TrailRenderer) && !(r is LineRenderer) &&
                                    r.gameObject.layer != 8 && r.gameObject.layer != 9)
                        .ToArray(),
                };
                for (int i = 0; i <= frame; i++) tr.v.Add(null);
                tracks[key] = tr;
            }
        }
    }

    // ------------------------------------------------------------------------------------------------- per frame
    void LateUpdate()
    {
        if (stopped) return;
        if (preroll)
        {
            BindCanvases();
            BindCameras();
            RenderFrame(PickCamera()); // dry run: warms the capture path too
            return;
        }
        if (!armed) return;
        if (!rolling)
        {
            Drain(false); // keep collecting readbacks already in flight (old requests expire)
            Pace(); // unrecorded set-up time still has to pass on the real clock (title card, hint timers)
            return;
        }
        inCapture = true;
        try
        {
            frame++;
            BindCanvases();
            BindCameras();
            var cam = PickCamera();
            Sample(cam);
            RenderFrame(cam);
            Grab();
            sceneFresh = false;
        }
        finally
        {
            inCapture = false;
        }
        Pace();
    }

    /// <summary>Holds every recorded frame to 1/30 s of real time on a fixed schedule, so the game's real-clock UI
    /// timers keep in step with the recorded clock (a frame that runs late is caught up by the next ones).</summary>
    void Pace()
    {
        double now = Time.realtimeSinceStartupAsDouble;
        if (paceNext <= 0.0 || now - paceNext > 0.5)
        {
            if (paceNext > 0.0) paceResets++;
            paceNext = now;
            if (paceStart <= 0.0) paceStart = now;
        }
        paceNext += 1.0 / Fps;
        for (double left = paceNext - now; left > 0.0; left = paceNext - Time.realtimeSinceStartupAsDouble)
        {
            if (left > 0.003) System.Threading.Thread.Sleep((int)(left * 1000.0) - 2);
            else System.Threading.Thread.SpinWait(200);
        }
    }

    Camera PickCamera()
    {
        Camera best = null;
        foreach (var c in Camera.allCameras)
            if (c != uiCam && c.targetTexture == null && (best == null || c.depth > best.depth))
                best = c;
        return best;
    }

    void Sample(Camera cam)
    {
        double now = Time.realtimeSinceStartupAsDouble;
        colT.Add(Time.time);
        colUdt.Add(Time.unscaledDeltaTime);
        colRdt.Add((float)(now - lastReal));
        lastReal = now;
        bool live = pilot != null && pilot.isActiveAndEnabled;
        colH.Add(live ? pilot.inputH : 0f);
        colV.Add(live ? pilot.inputV : 0f);
        colScene.Add(scenes.IndexOf(SceneManager.GetActiveScene().name));
        var camName = cam != null ? cam.name : "";
        if (!cams.Contains(camName)) cams.Add(camName);
        colCam.Add(cams.IndexOf(camName));
        if (camName != lastCam)
        {
            Event("camera", camName, cam != null ? cam.transform.position : Vector3.zero);
            lastCam = camName;
        }
        bool paused = flow != null && flowPaused != null && (bool)flowPaused.GetValue(flow);
        if (paused != wasPaused)
        {
            Event(paused ? "pause" : "resume", "", Vector3.zero);
            wasPaused = paused;
        }
        colPaused.Add(paused ? 1 : 0);
        colPlayer.Add(player != null ? player.position : Vector3.zero);
        if (player != null)
        {
            int r = Respawns;
            if (r > lastRespawns) Event("respawn", "Player", player.position);
            lastRespawns = r;
        }

        foreach (var tr in tracks.Values)
            tr.v.Add(cam != null ? ScreenRect(cam, tr) : null);
        foreach (var kv in uiTracks)
        {
            var u = kv.Value;
            string val;
            if (u.rt == null || !u.rt.gameObject.activeInHierarchy) val = "null";
            else
            {
                var r = UiRect(u.rt);
                float a = 1f;
                foreach (var g in u.groups)
                    if (g != null) a *= g.alpha;
                val = $"[{r[0]},{r[1]},{r[2]},{r[3]},{Mathf.RoundToInt(a * 100f)}]";
            }
            if (val != u.last)
            {
                u.changes.Add($"[{frame},{val}]");
                u.last = val;
            }
        }
        ScanFx();
        ScanAnims();
        ScanAudio();
    }

    int[] ScreenRect(Camera cam, Track tr)
    {
        if (tr.t == null || !tr.t.gameObject.activeInHierarchy) return null;
        bool any = false;
        var b = new Bounds(tr.t.position, Vector3.zero);
        foreach (var r in tr.rs)
        {
            if (r == null || !r.enabled || !r.gameObject.activeInHierarchy) continue;
            if (!any)
            {
                b = r.bounds;
                any = true;
            }
            else b.Encapsulate(r.bounds);
        }
        float x0 = float.MaxValue, y0 = float.MaxValue, x1 = float.MinValue, y1 = float.MinValue, depth = float.MaxValue;
        bool front = false;
        for (int i = 0; i < 8; i++)
        {
            var c = b.center + Vector3.Scale(b.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
            var v = cam.WorldToViewportPoint(c);
            if (v.z <= cam.nearClipPlane) continue;
            front = true;
            float x = v.x * W, y = (1f - v.y) * H;
            x0 = Mathf.Min(x0, x);
            y0 = Mathf.Min(y0, y);
            x1 = Mathf.Max(x1, x);
            y1 = Mathf.Max(y1, y);
            depth = Mathf.Min(depth, v.z);
        }
        if (!front) return null;
        return new[]
        {
            Mathf.RoundToInt(x0), Mathf.RoundToInt(y0), Mathf.RoundToInt(x1), Mathf.RoundToInt(y1),
            Mathf.RoundToInt(depth * 10f),
        };
    }

    readonly Vector3[] corners = new Vector3[4];

    int[] UiRect(RectTransform rt)
    {
        rt.GetWorldCorners(corners);
        float x0 = float.MaxValue, y0 = float.MaxValue, x1 = float.MinValue, y1 = float.MinValue;
        foreach (var c in corners)
        {
            var p = RectTransformUtility.WorldToScreenPoint(uiCam, c);
            float x = p.x, y = H - p.y;
            x0 = Mathf.Min(x0, x);
            y0 = Mathf.Min(y0, y);
            x1 = Mathf.Max(x1, x);
            y1 = Mathf.Max(y1, y);
        }
        return new[] { Mathf.RoundToInt(x0), Mathf.RoundToInt(y0), Mathf.RoundToInt(x1), Mathf.RoundToInt(y1) };
    }

    void ScanFx()
    {
        Vector3 ear = Camera.main != null ? Camera.main.transform.position : Vector3.zero;
        foreach (var ps in FindObjectsByType<ParticleSystem>(FindObjectsInactive.Exclude))
        {
            if (!knownFx.Add(ps) || sceneFresh) continue; // the ones present when a scene starts are ambient
            if (ps.transform.parent != null && ps.transform.parent.GetComponentInParent<ParticleSystem>() != null) continue;
            var name = ps.gameObject.name.Replace("(Clone)", "").Trim();
            var src = ps.GetComponent<AudioSource>();
            string extra = null;
            if (src != null && src.clip != null)
                extra = $"\"sfx\":{Q(src.clip.name)},\"vol\":{F(src.volume)},\"spatial\":{F(src.spatialBlend)}," +
                        $"\"min\":{F(src.minDistance)},\"max\":{F(src.maxDistance)},\"dist\":{F(Vector3.Distance(ear, ps.transform.position))}";
            Event("fx", name, ps.transform.position, extra);
        }
    }

    void ScanAnims()
    {
        foreach (var a in FindObjectsByType<Animation>(FindObjectsInactive.Include))
            if (!anims.ContainsKey(a)) anims[a] = new HashSet<string>();
        foreach (var kv in anims)
        {
            if (kv.Key == null) continue;
            foreach (AnimationState st in kv.Key)
            {
                bool playing = kv.Key.IsPlaying(st.name);
                if (playing && kv.Value.Add(st.name) && !sceneFresh)
                    Event("anim", st.name, kv.Key.transform.position, "\"obj\":" + Q(kv.Key.name));
                else if (!playing) kv.Value.Remove(st.name);
            }
        }
    }

    void ScanAudio()
    {
        foreach (var src in FindObjectsByType<AudioSource>(FindObjectsInactive.Exclude))
        {
            bool playing = src.isPlaying;
            audio.TryGetValue(src, out var was);
            if (playing && !was && src.clip != null)
                Event("audio", src.clip.name, src.transform.position,
                      $"\"vol\":{F(src.volume)},\"loop\":{(src.loop ? "true" : "false")},\"spatial\":{F(src.spatialBlend)},\"obj\":{Q(src.name)}");
            audio[src] = playing;
        }
    }

    public void Event(string type, string name, Vector3 p, string extra = null)
    {
        // things logged from Update/FixedUpdate/coroutines happen in the frame captured next
        int f = Math.Max(0, inCapture ? frame : frame + 1);
        var sb = new StringBuilder();
        sb.Append("{\"f\":").Append(f).Append(",\"type\":").Append(Q(type)).Append(",\"name\":").Append(Q(name))
          .Append(",\"p\":[").Append(F(p.x)).Append(',').Append(F(p.y)).Append(',').Append(F(p.z)).Append(']');
        if (!string.IsNullOrEmpty(extra)) sb.Append(',').Append(extra);
        sb.Append('}');
        events.Add(sb.ToString());
        var key = type + "|" + name;
        counts[key] = (counts.TryGetValue(key, out var n) ? n : 0) + 1;
    }

    // ------------------------------------------------------------------------------------------------- rendering
    void RenderFrame(Camera cam)
    {
        if (cam != null) Submit(cam, sceneRT);
        else
        {
            var prev = RenderTexture.active;
            RenderTexture.active = sceneRT;
            GL.Clear(true, true, Color.black);
            RenderTexture.active = prev;
        }
        Canvas.ForceUpdateCanvases();
        uiCam.backgroundColor = Color.clear;
        Submit(uiCam, uiBlackRT);
        uiCam.backgroundColor = new Color(1f, 1f, 1f, 0f);
        Submit(uiCam, uiWhiteRT);
    }

    static void Submit(Camera cam, RenderTexture rt)
    {
        var req = new RenderPipeline.StandardRequest { destination = rt };
        if (!RenderPipeline.SupportsRenderRequest(cam, req))
            throw new InvalidOperationException($"render requests unsupported for {cam.name}");
        RenderPipeline.SubmitRenderRequest(cam, req);
    }

    void Grab()
    {
        queue.Enqueue(new Pending
        {
            f = frame,
            s = AsyncGPUReadback.Request(sceneRT, 0, TextureFormat.RGBA32),
            b = AsyncGPUReadback.Request(uiBlackRT, 0, TextureFormat.RGBA32),
            w = AsyncGPUReadback.Request(uiWhiteRT, 0, TextureFormat.RGBA32),
        });
        Drain(false);
    }

    void Drain(bool all)
    {
        while (queue.Count > 0)
        {
            var p = queue.Peek();
            if (!(p.s.done && p.b.done && p.w.done))
            {
                if (!all && queue.Count <= 4) return;
                p.s.WaitForCompletion();
                p.b.WaitForCompletion();
                p.w.WaitForCompletion();
            }
            queue.Dequeue();
            if (p.s.hasError || p.b.hasError || p.w.hasError)
            {
                // rare (seen once, on the first frame after a long unrecorded stretch): a neighbour fills in
                Debug.LogWarning($"[PRATEEP] GPU readback failed at frame {p.f}; a neighbouring frame will stand in");
                missing.Add(p.f);
                continue;
            }
            var s = Rent();
            var b = Rent();
            var w = Rent();
            p.s.GetData<byte>().CopyTo(s);
            p.b.GetData<byte>().CopyTo(b);
            p.w.GetData<byte>().CopyTo(w);
            Throttle(MaxWorkers - 1);
            int f = p.f;
            bool dump = f == dumpLayersAt;
            var d = dir;
            workers.Add(Task.Run(() => Encode(d, f, s, b, w, dump)));
        }
    }

    void Throttle(int keep)
    {
        workers.RemoveAll(t => t.IsCompleted && Rethrow(t));
        while (workers.Count > keep)
        {
            Task.WaitAny(workers.ToArray());
            workers.RemoveAll(t => t.IsCompleted && Rethrow(t));
        }
    }

    static bool Rethrow(Task t)
    {
        if (t.IsFaulted) throw t.Exception ?? new Exception("frame encoder failed");
        return true;
    }

    byte[] Rent() => pool.TryTake(out var a) ? a : new byte[W * H * 4];

    void Encode(string d, int f, byte[] s, byte[] b, byte[] w, bool dump)
    {
        if (dump)
        {
            File.WriteAllBytes(Path.Combine(d, "_layer_scene.png"), ImageConversion.EncodeArrayToPNG(s, GraphicsFormat.R8G8B8A8_UNorm, W, H));
            File.WriteAllBytes(Path.Combine(d, "_layer_ui_black.png"), ImageConversion.EncodeArrayToPNG(b, GraphicsFormat.R8G8B8A8_UNorm, W, H));
            File.WriteAllBytes(Path.Combine(d, "_layer_ui_white.png"), ImageConversion.EncodeArrayToPNG(w, GraphicsFormat.R8G8B8A8_UNorm, W, H));
        }
        Composite(s, b, w);
        var jpg = ImageConversion.EncodeArrayToJPG(s, GraphicsFormat.R8G8B8A8_UNorm, W, H, 0, Quality);
        File.WriteAllBytes(Path.Combine(d, $"f_{f:00000}.jpg"), jpg);
        pool.Add(s);
        pool.Add(b);
        pool.Add(w);
        System.Threading.Interlocked.Increment(ref written);
    }

    // sRGB <-> linear tables for the composite
    static readonly float[] Dec = Enumerable.Range(0, 256).Select(i =>
    {
        double c = i / 255.0;
        return (float)(c <= 0.04045 ? c / 12.92 : Math.Pow((c + 0.055) / 1.055, 2.4));
    }).ToArray();

    const int EncSize = 16384;

    static readonly byte[] Enc = Enumerable.Range(0, EncSize).Select(i =>
    {
        double l = i / (double)(EncSize - 1);
        double c = l <= 0.0031308 ? l * 12.92 : 1.055 * Math.Pow(l, 1 / 2.4) - 0.055;
        return (byte)Math.Max(0, Math.Min(255, Math.Round(c * 255.0)));
    }).ToArray();

    /// <summary>scene := ui + scene * transmittance, in linear light. Over black the UI gives its own (premultiplied)
    /// colour; over white it gives colour + transmittance.</summary>
    static void Composite(byte[] s, byte[] b, byte[] w)
    {
        for (int i = 0; i < s.Length; i += 4)
        {
            if (b[i] == 0 && b[i + 1] == 0 && b[i + 2] == 0 && w[i] == 255 && w[i + 1] == 255 && w[i + 2] == 255)
            {
                s[i + 3] = 255;
                continue; // no UI on this pixel
            }
            for (int c = 0; c < 3; c++)
            {
                float lb = Dec[b[i + c]];
                float tr = Dec[w[i + c]] - lb;
                tr = tr < 0f ? 0f : tr > 1f ? 1f : tr;
                float lo = lb + Dec[s[i + c]] * tr;
                int q = (int)(lo * (EncSize - 1) + 0.5f);
                s[i + c] = Enc[q < 0 ? 0 : q >= EncSize ? EncSize - 1 : q];
            }
            s[i + 3] = 255;
        }
    }

    // ------------------------------------------------------------------------------------------------- finish
    public void Finish(bool ok)
    {
        stopped = true;
        SceneManager.sceneLoaded -= OnSceneLoaded;
        Exception error = null;
        try
        {
            Drain(true);
            Throttle(0);
        }
        catch (Exception e)
        {
            error = e;
        }
        foreach (int f in missing)
        {
            for (int d = 1; d <= frame; d++)
            {
                var near = new[] { f + d, f - d }.Select(n => Path.Combine(dir, $"f_{n:00000}.jpg")).FirstOrDefault(File.Exists);
                if (near == null) continue;
                File.Copy(near, Path.Combine(dir, $"f_{f:00000}.jpg"), true);
                break;
            }
        }
        inCapture = true;
        if (missing.Count > 0) Event("filled", string.Join(",", missing), Vector3.zero);
        Event("end", SceneManager.GetActiveScene().name, Vector3.zero);
        inCapture = false;
        Write();
        int files = Directory.GetFiles(dir, "f_*.jpg").Length;
        // how far the real clock (which drives the game's UI timers) ran from the recorded clock
        double drift = 0.0, worst = 0.0;
        for (int i = 2; i < colRdt.Count; i++)
        {
            drift += colRdt[i] - 1.0 / Fps;
            worst = Math.Max(worst, Math.Abs(drift));
        }
        Debug.Log($"[PRATEEP] Tutorial take {take}: {frame + 1} frames ({(frame + 1) / (float)Fps:F1}s), {files} JPGs, " +
                  $"{events.Count} events, {tracks.Count} targets, {uiTracks.Count} UI items, real-clock drift " +
                  $"{drift:F3}s (worst {worst:F3}s, {paceResets} resets) -> {dir}");
        foreach (var rt in new[] { sceneRT, uiBlackRT, uiWhiteRT })
            if (rt != null) rt.Release();
        if (uiCam != null) Destroy(uiCam.gameObject);
        Destroy(gameObject);
        if (error != null) throw error;
        if (ok) Assert.AreEqual(frame + 1, files, "some frames were not written");
    }

    static string F(float f) => float.IsNaN(f) || float.IsInfinity(f) ? "0" : f.ToString("0.####", Inv);

    static string Q(string s)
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

    void Write()
    {
        var sb = new StringBuilder();
        sb.Append("{\"take\":").Append(Q(take)).Append(",\"fps\":").Append(Fps).Append(",\"width\":").Append(W)
          .Append(",\"height\":").Append(H).Append(",\"frames\":").Append(frame + 1)
          .Append(",\"file\":\"f_{:05d}.jpg\"")
          .Append(",\n\"scenes\":[").Append(string.Join(",", scenes.Select(Q))).Append(']')
          .Append(",\n\"cams\":[").Append(string.Join(",", cams.Select(Q))).Append(']');
        sb.Append(",\n\"cols\":{");
        sb.Append("\"t\":[").Append(string.Join(",", colT.Select(F))).Append("],\n");
        sb.Append("\"udt\":[").Append(string.Join(",", colUdt.Select(F))).Append("],\n");
        sb.Append("\"rdt\":[").Append(string.Join(",", colRdt.Select(F))).Append("],\n");
        sb.Append("\"h\":[").Append(string.Join(",", colH.Select(F))).Append("],\n");
        sb.Append("\"v\":[").Append(string.Join(",", colV.Select(F))).Append("],\n");
        sb.Append("\"scene\":[").Append(string.Join(",", colScene)).Append("],\n");
        sb.Append("\"cam\":[").Append(string.Join(",", colCam)).Append("],\n");
        sb.Append("\"paused\":[").Append(string.Join(",", colPaused)).Append("],\n");
        sb.Append("\"player\":[").Append(string.Join(",", colPlayer.Select(p => $"[{F(p.x)},{F(p.y)},{F(p.z)}]"))).Append("]}");
        sb.Append(",\n\"targets\":{");
        bool first = true;
        foreach (var kv in tracks)
        {
            if (!first) sb.Append(",\n");
            first = false;
            sb.Append(Q(kv.Key)).Append(":[")
              .Append(string.Join(",", kv.Value.v.Select(r => r == null ? "null" : "[" + string.Join(",", r) + "]")))
              .Append(']');
        }
        sb.Append("},\n\"ui\":{");
        first = true;
        foreach (var kv in uiTracks)
        {
            if (!first) sb.Append(",\n");
            first = false;
            sb.Append(Q(kv.Key)).Append(":[").Append(string.Join(",", kv.Value.changes)).Append(']');
        }
        sb.Append("},\n\"events\":[\n").Append(string.Join(",\n", events)).Append("]}\n");
        File.WriteAllText(Path.Combine(dir, "take.json"), sb.ToString(), new UTF8Encoding(false));
    }
}
