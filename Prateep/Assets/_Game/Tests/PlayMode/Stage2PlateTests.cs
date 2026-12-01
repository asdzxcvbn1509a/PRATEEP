using System.Collections;
using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

/// <summary>
/// Stage 2 floodgate, played the way a person does it: push the Sila stone all the way to the end wall of its channel
/// (the autopilot solution stops with the stone centred on the plate), then roll away. The gate must open and stay open.
/// </summary>
public class Stage2PlateTests
{
    const string ShotDir = "../Docs/img/playthrough";

    [UnityTest, Timeout(300000)]
    public IEnumerator StonePushedToTheEndWallOpensTheGate()
    {
        SceneManager.LoadScene("Stage2_NagaRiver");
        yield return null;
        yield return null;
        var player = GameObject.Find("Player");
        var stone = GameObject.Find("SilaStone").GetComponent<Rigidbody>();
        var panel = GameObject.Find("Floodgate_Panel").transform;
        var zone = GameObject.Find("HeavyPlateZone").GetComponent<Collider>();

        var ball = (Behaviour)player.GetComponent("BallController");
        var jump = (Behaviour)player.GetComponent("CanJump");
        var pilot = player.AddComponent<Autopilot>();
        pilot.power = (float)ball.GetType().GetField("power").GetValue(ball);
        pilot.jumpPower = (float)jump.GetType().GetField("jumpPower").GetValue(jump);
        pilot.maxAngular = (float)ball.GetType().GetField("maxSpeed").GetValue(ball);
        ball.enabled = false;
        jump.enabled = false;

        // start on the puzzle terrace, south of the stone's channel
        var body = player.GetComponent<Rigidbody>();
        body.position = new Vector3(-4f, 7.6f, 27.5f);
        body.linearVelocity = Vector3.zero;
        body.angularVelocity = Vector3.zero;
        player.transform.position = body.position;
        Physics.SyncTransforms();

        pilot.waypoints = new List<Transform>
        {
            Point("behind stone", new Vector3(-4f, 7.5f, 28.8f)),
            Point("push to wall", new Vector3(-4f, 7.5f, 39.1f)),
            Point("wait 3", new Vector3(-4f, 7.5f, 39.0f)),
        };
        yield return Drive(pilot, 60f, stone, panel, zone);
        Report("stone at the wall", stone, panel, zone);
        var open = Snap("Stage2_plate_stone_at_wall");
        Assert.Greater(panel.localPosition.y, 3f, "the floodgate did not open with the stone pushed to the end wall");
        // the same frame with the gate shut: the opening must be plainly visible from the player's camera
        // (a static-batched panel moved only its collider, so open and shut rendered identically)
        var anim = panel.GetComponent<Animation>();
        anim.Stop();
        var openPos = panel.localPosition;
        panel.localPosition = new Vector3(openPos.x, 0f, openPos.z);
        var shut = Snap("Stage2_plate_stone_at_wall_if_shut");
        panel.localPosition = openPos;
        int changed = 0;
        for (int i = 0; i < open.Length; i++)
            if (Mathf.Abs(open[i].r - shut[i].r) + Mathf.Abs(open[i].g - shut[i].g) + Mathf.Abs(open[i].b - shut[i].b) > 30)
                changed++;
        Debug.Log($"[PRATEEP] plate check: {changed} pixels differ between the gate open and shut");
        Assert.Greater(changed, 3000, "from the player's camera the floodgate looks the same open as shut");

        pilot.waypoints.Add(Point("back off", new Vector3(-4f, 7.5f, 33.5f)));
        pilot.waypoints.Add(Point("wait 2", new Vector3(-4f, 7.5f, 33.5f)));
        pilot.done = false;
        yield return Drive(pilot, 30f, stone, panel, zone);
        Report("player backed off", stone, panel, zone);
        Snap("Stage2_plate_backed_off");
        Assert.Greater(panel.localPosition.y, 3f, "the floodgate closed when the player rolled away");
    }

    static Transform Point(string name, Vector3 pos)
    {
        var t = new GameObject(name).transform;
        t.position = pos;
        return t;
    }

    static IEnumerator Drive(Autopilot pilot, float limit, Rigidbody stone, Transform panel, Collider zone)
    {
        float start = Time.time, nextLog = 0f;
        while (!pilot.done)
        {
            Assert.IsFalse(pilot.failed, pilot.failReason);
            Assert.Less(Time.time - start, limit, $"stuck at waypoint {pilot.index}");
            if (Time.time - start >= nextLog)
            {
                Report($"t={Time.time - start:F1}s wp={pilot.index}", stone, panel, zone);
                nextLog += 1f;
            }
            yield return null;
        }
    }

    static void Report(string when, Rigidbody stone, Transform panel, Collider zone)
    {
        var sc = stone.GetComponent<Collider>();
        Debug.Log($"[PRATEEP] plate check {when}: stone {stone.position:F2} overlaps zone {sc.bounds.Intersects(zone.bounds)} " +
                  $"(zone {zone.bounds.min:F2}..{zone.bounds.max:F2}) gate y {panel.localPosition.y:F2}");
    }

    static Color32[] Snap(string name)
    {
        var cam = Camera.main;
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
        var pixels = tex.GetPixels32();
        Object.Destroy(tex);
        rt.Release();
        return pixels;
    }
}
