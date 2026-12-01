using UnityEngine;

/// <summary>Condition: the named object steps on this plate. Action: report this button to a SequenceLock.</summary>
public class HitAndSequence : HitAndBehaviour
{
    [Header("Action")]
    public SequenceLock sequenceLock;
    public int buttonId;

    protected override void OnHitEnter(GameObject other)
    {
        if (sequenceLock != null)
            sequenceLock.Press(buttonId, transform.position + Vector3.up);
    }
}
