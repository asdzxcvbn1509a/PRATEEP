using System.Collections;
using UnityEngine;

/// <summary>
/// Pop-in for UI shown by the class HitAndShowHide (HUD icons, "Stage Clear" banner, fade overlays):
/// whenever the object is enabled it fades (and optionally scales) in, using unscaled time.
/// </summary>
public class UIFadeIn : MonoBehaviour
{
    public float duration = 0.5f;
    public float delay;
    public bool scalePop = true;
    public float fromScale = 0.6f;
    [Tooltip("Fade back out after this many seconds (0 = stay)")]
    public float autoHideAfter;

    CanvasGroup group;
    Vector3 baseScale;

    void Awake()
    {
        group = GetComponent<CanvasGroup>();
        if (group == null)
            group = gameObject.AddComponent<CanvasGroup>();
        baseScale = transform.localScale;
    }

    void OnEnable()
    {
        StopAllCoroutines();
        StartCoroutine(Run());
    }

    IEnumerator Run()
    {
        group.alpha = 0f;
        if (delay > 0f)
            yield return new WaitForSecondsRealtime(delay);
        for (float t = 0f; t < 1f; t += Time.unscaledDeltaTime / Mathf.Max(0.01f, duration))
        {
            group.alpha = Mathf.SmoothStep(0f, 1f, t);
            if (scalePop)
                transform.localScale = baseScale * Mathf.LerpUnclamped(fromScale, 1f, EaseOutBack(t));
            yield return null;
        }
        group.alpha = 1f;
        transform.localScale = baseScale;
        if (autoHideAfter > 0f)
        {
            yield return new WaitForSecondsRealtime(autoHideAfter);
            for (float t = 0f; t < 1f; t += Time.unscaledDeltaTime / Mathf.Max(0.01f, duration))
            {
                group.alpha = 1f - t;
                yield return null;
            }
            group.alpha = 0f;
        }
    }

    static float EaseOutBack(float t)
    {
        const float c1 = 1.70158f, c3 = c1 + 1f;
        return 1f + c3 * Mathf.Pow(t - 1f, 3f) + c1 * Mathf.Pow(t - 1f, 2f);
    }
}
