using System.Collections;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

/// <summary>
/// Static batching merges static renderers into one combined mesh when a scene loads; after that, moving the transform
/// moves only the collider, and the visible mesh stays behind (the Stage 2 floodgate opened for physics but still
/// looked shut). Every renderer under something that moves at runtime must stay out of the static batches.
/// </summary>
public class StaticBatchingTests
{
    // components that move their own transform (or are moved by physics); class scripts are matched by type name
    static readonly string[] MoverTypes = { "Animation", "Rigidbody", "LookAtTarget", "CameraFacing", "Respawnable" };

    [UnityTest]
    public IEnumerator Stage1_MoversAreNotStaticBatched() => Check("Stage1_LotusDawn");

    [UnityTest]
    public IEnumerator Stage2_MoversAreNotStaticBatched() => Check("Stage2_NagaRiver");

    [UnityTest]
    public IEnumerator Stage3_MoversAreNotStaticBatched() => Check("Stage3_YiPeng");

    [UnityTest]
    public IEnumerator Extras_MoversAreNotStaticBatched()
    {
        yield return Check("MainMenu");
        yield return Check("Gallery");
        yield return Check("Ending");
    }

    static IEnumerator Check(string scene)
    {
        SceneManager.LoadScene(scene);
        yield return null;
        yield return null;
        var movers = new HashSet<Transform>();
        foreach (var c in Object.FindObjectsByType<Component>(FindObjectsInactive.Include, FindObjectsSortMode.None))
        {
            if (c == null) continue;
            var type = c.GetType().Name;
            if (MoverTypes.Contains(type))
                movers.Add(c.transform);
            else if (type == "HitAndSetTransform")
            {
                // the class teleporter moves its target unless it is set to move the touching object
                var onSelf = (bool)c.GetType().GetField("onSelf").GetValue(c);
                var target = c.GetType().GetField("target").GetValue(c) as Transform;
                if (!onSelf && target != null) movers.Add(target);
            }
        }
        var frozen = movers
            .SelectMany(m => m.GetComponentsInChildren<Renderer>(true).Where(r => r.isPartOfStaticBatch)
                              .Select(r => $"{Path(r.transform)} (moved by {m.name})"))
            .Distinct().ToList();
        foreach (var f in frozen)
            Debug.Log($"[PRATEEP] {scene}: static-batched mover {f}");
        Assert.IsEmpty(frozen, $"{scene}: {frozen.Count} moving renderers are static-batched and will not visibly move");
    }

    static string Path(Transform t) => t.parent == null ? t.name : Path(t.parent) + "/" + t.name;
}
