using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Lives on the main camera next to the class CameraFollow and smoothly changes its public
/// `offset` when HitAndCameraZone volumes are entered or left.
/// </summary>
[RequireComponent(typeof(CameraFollow))]
public class CameraZoneBlender : MonoBehaviour
{
    public static CameraZoneBlender Instance { get; private set; }

    CameraFollow follow;
    Vector3 baseOffset, from, to;
    float t = 1f, duration = 1f;
    readonly List<HitAndCameraZone> active = new List<HitAndCameraZone>();

    void Awake()
    {
        Instance = this;
        follow = GetComponent<CameraFollow>();
        baseOffset = follow.offset;
        from = to = baseOffset;
    }

    void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }

    public void Push(HitAndCameraZone zone)
    {
        if (!active.Contains(zone))
            active.Add(zone);
        Retarget(zone.blendTime);
    }

    public void Pop(HitAndCameraZone zone)
    {
        active.Remove(zone);
        Retarget(zone.blendTime);
    }

    void Retarget(float blend)
    {
        HitAndCameraZone best = null;
        foreach (var z in active)
            if (z != null && (best == null || z.priority >= best.priority))
                best = z;
        from = follow.offset;
        to = best != null ? best.offset : baseOffset;
        duration = Mathf.Max(0.01f, blend);
        t = 0f;
    }

    void Update()
    {
        if (t >= 1f)
            return;
        t = Mathf.Min(1f, t + Time.deltaTime / duration);
        follow.offset = Vector3.Lerp(from, to, Mathf.SmoothStep(0f, 1f, t));
    }
}
