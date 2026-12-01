using UnityEngine;

/// <summary>
/// Remembers where an object should come back to (its start, or the last checkpoint) and returns it
/// there with all velocity cleared. Teleporting with the class HitAndSetTransform keeps the ball's
/// momentum, which can roll it straight off a checkpoint; this mechanic fixes that.
/// </summary>
[DisallowMultipleComponent]
public class Respawnable : MonoBehaviour
{
    [Tooltip("Metres above the spawn point to reappear (a short, gentle drop)")]
    public float dropHeight = 0.4f;
    [Tooltip("Optional one-shot effect spawned where the object reappears")]
    public GameObject respawnFxPrefab;

    public Vector3 SpawnPosition { get; private set; }
    public int RespawnCount { get; private set; }

    Quaternion spawnRotation;
    Rigidbody body;

    void Awake()
    {
        body = GetComponent<Rigidbody>();
        SpawnPosition = transform.position;
        spawnRotation = transform.rotation;
    }

    public void SetSpawn(Vector3 position)
    {
        SpawnPosition = position;
    }

    public void Respawn()
    {
        var target = SpawnPosition + Vector3.up * dropHeight;
        if (body != null)
        {
            body.linearVelocity = Vector3.zero;
            body.angularVelocity = Vector3.zero;
            body.position = target;
            body.rotation = spawnRotation;
        }
        transform.SetPositionAndRotation(target, spawnRotation);
        Physics.SyncTransforms();
        RespawnCount++;
        if (respawnFxPrefab != null)
            Instantiate(respawnFxPrefab, target, Quaternion.identity);
    }
}
