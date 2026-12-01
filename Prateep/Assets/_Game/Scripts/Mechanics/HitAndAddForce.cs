using UnityEngine;

/// <summary>
/// Condition: a named Rigidbody is inside / touches this object.
/// Action (Continuous): push it along a direction while inside (Garuda wind column).
/// Action (Impulse): set its speed along the direction once on enter (lotus springboard).
/// </summary>
public class HitAndAddForce : HitAndBehaviour
{
    public enum Mode
    {
        Continuous,
        Impulse
    }

    [Header("Action")]
    public Mode mode = Mode.Continuous;
    public Vector3 direction = Vector3.up;
    [Tooltip("Direction is in this object's local space")]
    public bool localSpace = true;
    [Tooltip("Continuous: acceleration in m/s² while inside")]
    public float acceleration = 22f;
    [Tooltip("Continuous: stop pushing once the speed along the direction reaches this")]
    public float maxSpeed = 6f;
    [Tooltip("Impulse: speed along the direction applied on enter")]
    public float launchSpeed = 9f;
    [Tooltip("One-shot effect on enter (e.g. a gust of wind)")]
    public GameObject fxPrefab;

    Vector3 Dir => (localSpace ? transform.TransformDirection(direction) : direction).normalized;

    protected override void OnHitEnter(GameObject other)
    {
        Spawn(fxPrefab, other.transform.position);
        if (mode != Mode.Impulse)
            return;
        var body = other.GetComponent<Rigidbody>();
        if (body == null)
            return;
        var v = body.linearVelocity;
        float along = Vector3.Dot(v, Dir);
        body.linearVelocity = v + Dir * (launchSpeed - along);
    }

    protected override void OnHitStay(GameObject other)
    {
        if (mode != Mode.Continuous)
            return;
        var body = other.GetComponent<Rigidbody>();
        if (body == null)
            return;
        if (Vector3.Dot(body.linearVelocity, Dir) < maxSpeed)
            body.AddForce(Dir * acceleration, ForceMode.Acceleration);
    }
}
