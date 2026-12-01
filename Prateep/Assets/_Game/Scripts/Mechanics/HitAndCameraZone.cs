using UnityEngine;

/// <summary>
/// Condition: the named object is inside this zone. Action: blend the class CameraFollow's offset
/// to frame a vista or a whole puzzle, and blend back on exit. A level-design tool for composition.
/// </summary>
public class HitAndCameraZone : HitAndBehaviour
{
    [Header("Action")]
    public Vector3 offset = new Vector3(0f, 10f, -13f);
    public float blendTime = 1.4f;
    [Tooltip("When zones overlap, the highest priority wins")]
    public int priority;

    protected override void OnHitEnter(GameObject other)
    {
        if (CameraZoneBlender.Instance != null)
            CameraZoneBlender.Instance.Push(this);
    }

    protected override void OnHitExit(GameObject other)
    {
        if (CameraZoneBlender.Instance != null)
            CameraZoneBlender.Instance.Pop(this);
    }
}
