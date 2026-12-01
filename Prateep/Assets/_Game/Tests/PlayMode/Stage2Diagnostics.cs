using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public class Stage2Diagnostics
{
    [UnityTest, Timeout(180000)]
    public IEnumerator Stage2_BargeRide()
    {
        SceneManager.LoadScene("Stage2_NagaRiver");
        yield return null;
        yield return null;
        var player = GameObject.Find("Player");
        var rb = player.GetComponent<Rigidbody>();
        ((Behaviour)player.GetComponent("BallController")).enabled = false;
        ((Behaviour)player.GetComponent("CanJump")).enabled = false;
        var pivot = GameObject.Find("BargePivot").transform;
        // wait until docked at the start of a cycle
        while (Mathf.Abs(pivot.localPosition.z) > 0.05f) yield return new WaitForFixedUpdate();
        rb.linearVelocity = Vector3.zero;
        rb.position = pivot.TransformPoint(new Vector3(0f, 1.3f, 0f));
        player.transform.position = rb.position;
        foreach (var c in Physics.RaycastAll(rb.position + Vector3.up * 2f, Vector3.down, 6f))
            Debug.Log($"[PRATEEP] below deck point: {c.collider.name} y={c.point.y:F2} trigger={c.collider.isTrigger}");
        for (int i = 0; i < 4400; i++)
        {
            yield return new WaitForFixedUpdate();
            if (i % 200 == 0)
            {
                var local = pivot.InverseTransformPoint(rb.position);
                Debug.Log($"[PRATEEP] t={i * Time.fixedDeltaTime:F1} bargeZ={pivot.localPosition.z:F2} ballLocal={local} ballY={rb.position.y:F2} v={rb.linearVelocity}");
            }
        }
        Assert.Greater(rb.position.y, -0.2f, "fell off the barge");
    }
}
