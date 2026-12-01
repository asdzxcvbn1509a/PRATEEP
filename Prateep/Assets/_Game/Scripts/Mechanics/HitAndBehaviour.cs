using UnityEngine;

/// <summary>
/// Base class for PRATEEP's new mechanics. It follows the class package's "HitAnd*" convention:
/// a Collision or Trigger condition that compares the other object's exact name with objectName,
/// followed by an action implemented by the subclass.
/// Difference from the class scripts: objectName may list several names separated by '|'
/// (e.g. "Player|SilaStone"), and clones ("Name(Clone)") can be accepted.
/// </summary>
public abstract class HitAndBehaviour : MonoBehaviour
{
    public enum CheckType
    {
        Collision,
        Trigger
    }

    [Header("Condition")]
    public CheckType checkType = CheckType.Trigger;
    [Tooltip("Object name(s) to check, exact match; separate several with '|'")]
    public string objectName = "Player";
    [Tooltip("Also accept clones named 'Name(Clone)'")]
    public bool acceptClones;

    protected bool Matches(GameObject other)
    {
        if (string.IsNullOrEmpty(objectName))
        {
            Debug.LogWarning("objectName is missing from " + name);
            return false;
        }
        string n = other.name;
        foreach (var candidate in objectName.Split('|'))
        {
            if (n == candidate || (acceptClones && n == candidate + "(Clone)"))
                return true;
        }
        return false;
    }

    protected virtual void OnHitEnter(GameObject other) { }
    protected virtual void OnHitStay(GameObject other) { }
    protected virtual void OnHitExit(GameObject other) { }

    void OnCollisionEnter(Collision c) { if (checkType == CheckType.Collision && Matches(c.gameObject)) OnHitEnter(c.gameObject); }
    void OnCollisionStay(Collision c) { if (checkType == CheckType.Collision && Matches(c.gameObject)) OnHitStay(c.gameObject); }
    void OnCollisionExit(Collision c) { if (checkType == CheckType.Collision && Matches(c.gameObject)) OnHitExit(c.gameObject); }
    void OnTriggerEnter(Collider c) { if (checkType == CheckType.Trigger && Matches(c.gameObject)) OnHitEnter(c.gameObject); }
    void OnTriggerStay(Collider c) { if (checkType == CheckType.Trigger && Matches(c.gameObject)) OnHitStay(c.gameObject); }
    void OnTriggerExit(Collider c) { if (checkType == CheckType.Trigger && Matches(c.gameObject)) OnHitExit(c.gameObject); }

    protected static void Spawn(GameObject prefab, Vector3 at)
    {
        if (prefab != null)
            Instantiate(prefab, at, Quaternion.identity);
    }
}
