using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

/// <summary>
/// Drives the orb like a player would: the same torque formula and jump impulse as the class
/// BallController and CanJump (read from their public fields), with analog "key" input from a
/// velocity controller. It follows the scene's _Solution waypoints:
///   "jump"   = take off here toward the next waypoint (speed chosen from airtime physics)
///   "wait N" = hold position for N seconds (bridges rising, timers)
/// </summary>
public class Autopilot : MonoBehaviour
{
    public List<Transform> waypoints = new List<Transform>();
    public float power = 10f, jumpPower = 1500f, maxAngular = 15f;
    public float waypointTimeout = 30f;
    public int index;
    public bool done, failed;
    public string failReason = "";
    public System.Action<int, string> onReached;
    /// <summary>The key input this step amounts to (the class BallController's Horizontal/Vertical axes, 0 when
    /// hands-off) and a callback per jump: read by the tutorial recorder to draw the pressed keys. No effect on driving.</summary>
    public float inputH, inputV;
    public System.Action onJump;

    Rigidbody rb;
    Vector3 lastPos;
    float wpStart, waitEnd = -1f;
    int lastRespawns;
    Component respawnable;
    PropertyInfo respawnCount;

    void Start()
    {
        rb = GetComponent<Rigidbody>();
        lastPos = rb.position;
        wpStart = Time.time;
        respawnable = GetComponent("Respawnable");
        respawnCount = respawnable != null ? respawnable.GetType().GetProperty("RespawnCount") : null;
    }

    int Respawns => respawnCount != null ? (int)respawnCount.GetValue(respawnable) : 0;
    static bool IsJump(Transform t) => t.name.Contains("jump");
    static float WaitSeconds(Transform t)
    {
        var parts = t.name.Split(' ');
        int i = System.Array.IndexOf(parts, "wait");
        return i >= 0 && i + 1 < parts.Length && float.TryParse(parts[i + 1], out var s) ? s : -1f;
    }

    void FixedUpdate()
    {
        inputH = inputV = 0f;
        if (done || failed) return;
        if (index >= waypoints.Count) { done = true; return; }
        if (Respawns != lastRespawns)
        {
            lastRespawns = Respawns;
            lastPos = rb.position;
            index = ResumeIndex();
            wpStart = Time.time;
            waitEnd = -1f;
            return;
        }
        var wp = waypoints[index];
        bool teleported = (rb.position - lastPos).sqrMagnitude > 9f;
        lastPos = rb.position;
        if (teleported && wp.name.Contains("well"))
        {
            // a Naga well (class HitAndSetTransform) moved the orb: that waypoint is done
            Advance();
            return;
        }
        float wait = WaitSeconds(wp);
        bool jump = IsJump(wp);
        if (wp.name.Contains("ride"))
        {
            // hands off: the barge's rails carry a resting orb safely (verified by Stage2Diagnostics)
            if (waitEnd < 0f) waitEnd = Time.time + Mathf.Max(1f, wait);
            if (Time.time >= waitEnd) Advance();
            return;
        }
        if (wp.name.Contains("board") && !PlatformDocked())
        {
            Drive(rb.position - new Vector3(0f, 0f, 0f), -1f); // hold position on the dock
            wpStart = Time.time;
            return;
        }
        bool precise = wp.name.Contains("precise");
        Drive(wp.position, jump ? JumpSpeed(index) : precise ? Mathf.Min(2.2f, Vector3.Distance(wp.position, rb.position) * 1.2f + 0.6f) : -1f);
        if (Reached(wp, jump || precise))
        {
            if (wait > 0f)
            {
                if (waitEnd < 0f) waitEnd = Time.time + wait;
                if (Time.time >= waitEnd) Advance();
            }
            else if (jump)
            {
                if (Grounded() && PathClearOfFireballs(index))
                {
                    onJump?.Invoke();
                    rb.AddForce(new Vector3(0f, jumpPower, 0f)); // exactly what CanJump does
                    Advance();
                }
            }
            else Advance();
        }
        if (Time.time - wpStart > waypointTimeout + Mathf.Max(0f, wait))
        {
            failed = true;
            failReason = $"Stuck at waypoint {wp.name} (orb at {rb.position})";
        }
    }

    void Advance()
    {
        onReached?.Invoke(index, waypoints[index].name);
        index++;
        wpStart = Time.time;
        waitEnd = -1f;
    }

    int ResumeIndex()
    {
        // after a respawn, continue from the waypoint closest to where the orb reappeared (not later than now)
        int best = 0;
        float bestD = float.MaxValue;
        for (int i = 0; i <= Mathf.Min(index, waypoints.Count - 1); i++)
        {
            float d = Vector3.Distance(waypoints[i].position, rb.position);
            if (d < bestD) { bestD = d; best = i; }
        }
        return best;
    }

    float JumpSpeed(int i)
    {
        if (i + 1 >= waypoints.Count) return 3f;
        var from = waypoints[i].position;
        var to = waypoints[i + 1].position;
        float dist = new Vector2(to.x - from.x, to.z - from.z).magnitude;
        float vy = jumpPower * Time.fixedDeltaTime / rb.mass;
        float dh = to.y - from.y;
        float disc = vy * vy - 2f * 9.81f * dh;
        float t = disc > 0f ? (vy + Mathf.Sqrt(disc)) / 9.81f : vy / 9.81f;
        return Mathf.Clamp(dist / t, 0.8f, 6.5f);
    }

    Vector3 rideLocal, lastDeckPos;

    void Drive(Vector3 target, float cruise, Vector3 baseVelocity = default)
    {
        var to = target - rb.position;
        to.y = 0f;
        float dist = to.magnitude;
        float desired = cruise > 0f ? cruise : Mathf.Clamp(dist * 1.6f, 0f, 5.5f);
        var desiredVel = (dist > 0.01f ? to / dist * desired : Vector3.zero) + new Vector3(baseVelocity.x, 0f, baseVelocity.z);
        var vel = rb.linearVelocity;
        vel.y = 0f;
        var err = desiredVel - vel;
        float h = Mathf.Clamp(err.x * 0.55f, -1f, 1f);
        float v = Mathf.Clamp(err.z * 0.55f, -1f, 1f);
        inputH = h;
        inputV = v;
        rb.maxAngularVelocity = maxAngular;
        rb.AddTorque(-Vector3.forward * h * power); // same axes as the class BallController
        rb.AddTorque(Vector3.right * v * power);
    }

    bool Reached(Transform wp, bool jump)
    {
        var d = wp.position - rb.position;
        float flat = new Vector2(d.x, d.z).magnitude;
        return flat < (jump ? 0.55f : 0.9f) && Mathf.Abs(d.y) < 1.6f;
    }

    /// <summary>Like a player watching the glowing tells: do not jump across a gap a fireball is about to use.</summary>
    bool PathClearOfFireballs(int i)
    {
        if (i + 1 >= waypoints.Count) return true;
        var mid = (waypoints[i].position + waypoints[i + 1].position) * 0.5f;
        foreach (var t in FindObjectsByType<Transform>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
        {
            if (t.name != "NagaFireball(Clone)") continue;
            var d = t.position - mid;
            if (new Vector2(d.x, d.z).magnitude < 1.9f && t.position.y < rb.position.y + 2.5f)
                return false;
        }
        return true;
    }

    bool PlatformDocked()
    {
        var barge = GameObject.Find("BargePivot");
        return barge == null || Mathf.Abs(barge.transform.localPosition.z) < 0.25f;
    }

    bool Grounded()
    {
        return Mathf.Abs(rb.linearVelocity.y) < 0.05f &&
               Physics.Raycast(rb.position, Vector3.down, 0.62f, ~(1 << 8), QueryTriggerInteraction.Ignore);
    }
}

public class AutopilotTests
{
    const string ShotDir = "../Docs/img/playthrough";

    [UnityTest, Timeout(900000)]
    public IEnumerator Stage1_LotusDawn_IsSolvable() => Run("Stage1_LotusDawn", "Stage2_NagaRiver", 300f);

    [UnityTest, Timeout(900000)]
    public IEnumerator Stage2_NagaRiver_IsSolvable() => Run("Stage2_NagaRiver", "Stage3_YiPeng", 360f);

    [UnityTest, Timeout(900000)]
    public IEnumerator Stage3_YiPeng_IsSolvable() => Run("Stage3_YiPeng", "Ending", 420f);

    static IEnumerator Run(string scene, string next, float limit)
    {
        LogAssert.ignoreFailingMessages = false;
        SceneManager.LoadScene(scene);
        yield return null;
        yield return null;
        Assert.AreEqual(scene, SceneManager.GetActiveScene().name, "scene did not load");

        var player = GameObject.Find("Player");
        Assert.IsNotNull(player, "Player missing");
        var ball = (Behaviour)player.GetComponent("BallController");
        var jump = (Behaviour)player.GetComponent("CanJump");
        Assert.IsNotNull(ball, "class BallController missing on Player");
        Assert.IsNotNull(jump, "class CanJump missing on Player");
        var pilot = player.AddComponent<Autopilot>();
        pilot.power = (float)ball.GetType().GetField("power").GetValue(ball);
        pilot.jumpPower = (float)jump.GetType().GetField("jumpPower").GetValue(jump);
        pilot.maxAngular = (float)ball.GetType().GetField("maxSpeed").GetValue(ball);
        ball.enabled = false; // the class scripts would read zero keyboard input in batch mode anyway
        jump.enabled = false;

        var solution = GameObject.Find("_Solution");
        Assert.IsNotNull(solution, "_Solution waypoints missing");
        pilot.waypoints = solution.transform.Cast<Transform>().OrderBy(t => t.name).ToList();
        var shots = new HashSet<int>();
        pilot.onReached = (i, name) =>
        {
            Debug.Log($"[PRATEEP] {scene}: reached {name} at t={Time.timeSinceLevelLoad:F1}s");
            if (i % 4 == 0 || name.Contains("jewel") || name.Contains("flame") || name.Contains("gate") ||
                name.Contains("altar") || name.Contains("gong") || name.Contains("shot"))
                shots.Add(i);
        };

        float start = Time.time;
        int shotCount = 0;
        while (SceneManager.GetActiveScene().name == scene)
        {
            Assert.IsFalse(pilot.failed, pilot.failReason);
            Assert.Less(Time.time - start, limit, $"{scene} not finished in {limit}s (at waypoint {pilot.index})");
            if (shots.Count > 0)
            {
                foreach (var i in shots.ToList())
                {
                    Snap($"{scene}_{shotCount++:00}_{pilot.waypoints[Mathf.Min(i, pilot.waypoints.Count - 1)].name.Replace(' ', '_')}");
                    shots.Remove(i);
                }
            }
            yield return null;
        }
        Debug.Log($"[PRATEEP] {scene} solved in {Time.time - start:F1}s -> {SceneManager.GetActiveScene().name}");
        Assert.AreEqual(next, SceneManager.GetActiveScene().name);
    }

    static void Snap(string name)
    {
        var cam = Camera.main;
        if (cam == null) return;
        Directory.CreateDirectory(ShotDir);
        var rt = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        var req = new RenderPipeline.StandardRequest { destination = rt };
        if (RenderPipeline.SupportsRenderRequest(cam, req))
            RenderPipeline.SubmitRenderRequest(cam, req);
        var prev = RenderTexture.active;
        RenderTexture.active = rt;
        var tex = new Texture2D(1280, 720, TextureFormat.RGB24, false);
        tex.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0);
        tex.Apply();
        RenderTexture.active = prev;
        File.WriteAllBytes($"{ShotDir}/{name}.png", tex.EncodeToPNG());
        Object.Destroy(tex);
        rt.Release();
    }
}
