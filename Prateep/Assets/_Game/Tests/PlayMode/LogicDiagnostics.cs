using System.Collections;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

/// <summary>Teleport-based checks of single Condition/Action chains (fast, deterministic).</summary>
public class LogicDiagnostics
{
    [UnityTest, Timeout(120000)]
    public IEnumerator Stage1_GongRaisesBridge()
    {
        SceneManager.LoadScene("Stage1_LotusDawn");
        yield return null;
        yield return null;
        var player = GameObject.Find("Player");
        var strike = GameObject.Find("GongStrike");
        var pivot = GameObject.Find("BridgePivot");
        Assert.IsNotNull(strike, "GongStrike missing");
        Debug.Log("[PRATEEP] strike comps: " + string.Join(",", strike.GetComponents<Component>().Select(c => c.GetType().Name)));
        Debug.Log($"[PRATEEP] pivot y before = {pivot.transform.position.y}, anim clips = " +
                  string.Join(",", pivot.GetComponent<Animation>().Cast<AnimationState>().Select(s => s.name)));
        var rb = player.GetComponent<Rigidbody>();
        rb.position = strike.transform.position;
        player.transform.position = strike.transform.position;
        for (int i = 0; i < 20; i++)
        {
            yield return new WaitForSeconds(0.25f);
            if (i % 4 == 0)
                Debug.Log($"[PRATEEP] t={i * 0.25f:F2} pivot y={pivot.transform.position.y:F2} strikeActive={strike.activeSelf} playing={pivot.GetComponent<Animation>().isPlaying} player={player.transform.position}");
        }
        var prb = pivot.GetComponent<Rigidbody>();
        Debug.Log($"[PRATEEP] pivot transform y={pivot.transform.position.y:F2} rigidbody y={prb.position.y:F2} kinematic={prb.isKinematic}");
        foreach (var mc in pivot.GetComponentsInChildren<Collider>(true))
            Debug.Log($"[PRATEEP] collider {mc.name} type={mc.GetType().Name} enabled={mc.enabled} bounds={mc.bounds.center} size={mc.bounds.size} attachedRB={(mc.attachedRigidbody ? mc.attachedRigidbody.name : "none")}");
        bool deep = Physics.Raycast(new Vector3(1.4f, 3f, 48f), Vector3.down, out var dh, 20f, ~0, QueryTriggerInteraction.Ignore);
        Debug.Log($"[PRATEEP] deep ray at z=48: {(deep ? dh.collider.name + " y=" + dh.point.y.ToString("F2") : "NO HIT")}");
        for (float z = 42.5f; z <= 54f; z += 0.5f)
        {
            bool hit = Physics.Raycast(new Vector3(1.4f, 3f, z), Vector3.down, out var h, 6f, ~0, QueryTriggerInteraction.Ignore);
            Debug.Log($"[PRATEEP] ray z={z:F1}: {(hit ? h.collider.name + " y=" + h.point.y.ToString("F2") : "NO HIT")}");
        }
        rb.linearVelocity = Vector3.zero;
        rb.position = new Vector3(1.4f, 0.6f, 42.5f);
        player.transform.position = rb.position;
        for (int i = 0; i < 120; i++)
        {
            yield return new WaitForFixedUpdate();
            for (int k = 0; k < 4; k++) rb.AddTorque(Vector3.right * 10f);
            if (i % 10 == 0) Debug.Log($"[PRATEEP] roll i={i} pos={rb.position} vel={rb.linearVelocity}");
        }
        Assert.Greater(pivot.transform.position.y, -0.2f, "bridge did not rise");
        Assert.AreEqual(48.6f, pivot.transform.position.z, 0.05f, "bridge moved off its anchor");
        Assert.IsTrue(Physics.Raycast(new Vector3(1.4f, 3f, 48f), Vector3.down, 6f), "no collider on the risen bridge");
        Assert.IsFalse(strike.activeSelf, "strike zone should hide itself (one-shot)");
    }
}
