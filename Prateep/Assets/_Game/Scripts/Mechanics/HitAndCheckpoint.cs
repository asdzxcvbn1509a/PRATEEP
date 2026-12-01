using UnityEngine;

/// <summary>
/// Condition: the named object (with a Respawnable) touches this checkpoint.
/// Action: its respawn point becomes this checkpoint; the first time, the lamp lights up.
/// </summary>
public class HitAndCheckpoint : HitAndBehaviour
{
    [Header("Action")]
    [Tooltip("Where to respawn (defaults to this transform)")]
    public Transform spawnPoint;
    [Tooltip("Shown the first time the checkpoint is reached (e.g. the lamp flame)")]
    public GameObject showWhenActive;
    [Tooltip("One-shot effect (particles + sound) when first reached")]
    public GameObject activationFxPrefab;

    public bool Activated { get; private set; }

    protected override void OnHitEnter(GameObject other)
    {
        var respawnable = other.GetComponent<Respawnable>();
        if (respawnable == null)
            return;
        respawnable.SetSpawn((spawnPoint != null ? spawnPoint : transform).position);
        if (Activated)
            return;
        Activated = true;
        if (showWhenActive != null)
            showWhenActive.SetActive(true);
        Spawn(activationFxPrefab, transform.position + Vector3.up * 1.4f);
    }
}
