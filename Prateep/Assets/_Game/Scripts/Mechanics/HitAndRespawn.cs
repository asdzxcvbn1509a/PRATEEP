using UnityEngine;

/// <summary>
/// Condition: a named object with a Respawnable enters this volume (water, a void, a fireball).
/// Action: an optional effect plays where it fell and the object respawns at its checkpoint.
/// </summary>
public class HitAndRespawn : HitAndBehaviour
{
    [Header("Action")]
    [Tooltip("One-shot effect spawned at the point of contact (e.g. a splash)")]
    public GameObject fxPrefab;

    protected override void OnHitEnter(GameObject other)
    {
        var respawnable = other.GetComponent<Respawnable>();
        if (respawnable == null)
            return;
        Spawn(fxPrefab, other.transform.position);
        respawnable.Respawn();
    }
}
