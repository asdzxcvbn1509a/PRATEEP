using UnityEngine;

/// <summary>
/// Order puzzle: buttons (HitAndSequence) must be pressed in correctOrder. A correct press lights its
/// button; a wrong press puts every light out and plays a warning; completing the order shows/hides
/// the reward objects. Used for the Stage 3 lantern-order puzzle.
/// </summary>
public class SequenceLock : MonoBehaviour
{
    [Tooltip("Button ids in the order they must be pressed")]
    public int[] correctOrder = { 0, 1, 2 };
    [Tooltip("Shown while each button (by id) is lit")]
    public GameObject[] buttonLitObjects;
    [Header("On complete")]
    public GameObject[] showOnComplete;
    public GameObject[] hideOnComplete;
    [Header("Feedback (one-shot effect prefabs)")]
    public GameObject correctFxPrefab;
    public GameObject wrongFxPrefab;
    public GameObject completeFxPrefab;

    int progress;
    public bool Completed { get; private set; }
    public int Progress => progress;

    public void Press(int buttonId, Vector3 at)
    {
        if (Completed)
            return;
        if (IsLit(buttonId))
            return; // rolling over a lit lantern again changes nothing

        if (progress < correctOrder.Length && correctOrder[progress] == buttonId)
        {
            progress++;
            SetLit(buttonId, true);
            Fx(correctFxPrefab, at);
            if (progress == correctOrder.Length)
                Complete(at);
        }
        else
        {
            progress = 0;
            for (int i = 0; i < buttonLitObjects.Length; i++)
                SetLit(i, false);
            Fx(wrongFxPrefab, at);
        }
    }

    void Complete(Vector3 at)
    {
        Completed = true;
        foreach (var go in showOnComplete) if (go) go.SetActive(true);
        foreach (var go in hideOnComplete) if (go) go.SetActive(false);
        Fx(completeFxPrefab, at);
    }

    bool IsLit(int id) => id >= 0 && id < buttonLitObjects.Length && buttonLitObjects[id] != null &&
                          buttonLitObjects[id].activeSelf;

    void SetLit(int id, bool lit)
    {
        if (id >= 0 && id < buttonLitObjects.Length && buttonLitObjects[id] != null)
            buttonLitObjects[id].SetActive(lit);
    }

    static void Fx(GameObject prefab, Vector3 at)
    {
        if (prefab != null)
            Instantiate(prefab, at, Quaternion.identity);
    }
}
