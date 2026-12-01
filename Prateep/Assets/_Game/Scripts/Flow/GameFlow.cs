using System.Collections;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;

/// <summary>Scene names used by menus, stage portals and the class HitAndLoadScene triggers.</summary>
public static class SceneNames
{
    public const string Menu = "MainMenu";
    public const string Stage1 = "Stage1_LotusDawn";
    public const string Stage2 = "Stage2_NagaRiver";
    public const string Stage3 = "Stage3_YiPeng";
    public const string Ending = "Ending";
    public const string Gallery = "Gallery";
}

/// <summary>
/// Per-scene presentation and flow (not puzzle logic): fade-in, stage title card, music fade,
/// pause menu (Esc), restart (R), and faded scene changes for menus.
/// Stage completion itself is driven by the class scripts (HitAndLoadScene).
/// </summary>
public class GameFlow : MonoBehaviour
{
    public static GameFlow Instance { get; private set; }

    [Header("Stage")]
    public string stageTitle = "Stage 1";
    public string stageSubtitle = "Lotus Dawn";
    public bool showTitleCard = true;
    public bool isMenu;
    public bool allowPause = true;
    public bool hideCursorInPlay = true;

    [Header("UI")]
    public CanvasGroup fader;
    public CanvasGroup titleCard;
    public TMP_Text titleText;
    public TMP_Text subtitleText;
    public GameObject pausePanel;
    public GameObject firstPauseButton;
    public CanvasGroup controlsHint;

    [Header("Audio")]
    public AudioSource music;
    public AudioSource ambience;
    public float musicVolume = 0.5f;
    public float ambienceVolume = 0.35f;

    bool paused;
    bool loading;

    public bool Paused => paused;

    void Awake()
    {
        Instance = this;
        Time.timeScale = 1f;
        if (fader != null)
        {
            fader.alpha = 1f;
            fader.blocksRaycasts = false;
        }
        if (pausePanel != null)
            pausePanel.SetActive(false);
        if (titleCard != null)
            titleCard.alpha = 0f;
    }

    void Start()
    {
        if (titleText != null) titleText.text = stageTitle;
        if (subtitleText != null) subtitleText.text = stageSubtitle;
        StartCoroutine(Fade(fader, 0f, 1.0f));
        if (showTitleCard && titleCard != null)
            StartCoroutine(TitleCard());
        if (controlsHint != null)
            StartCoroutine(ControlsHint());
        StartCoroutine(FadeAudio(music, 0f, musicVolume, 2.5f));
        StartCoroutine(FadeAudio(ambience, 0f, ambienceVolume, 3f));
        ApplyCursor();
    }

    void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }

    void Update()
    {
        if (loading)
            return;
        if (allowPause && Input.GetKeyDown(KeyCode.Escape))
            TogglePause();
        if (!isMenu && !paused && Input.GetKeyDown(KeyCode.R))
            Restart();
    }

    public void TogglePause()
    {
        paused = !paused;
        Time.timeScale = paused ? 0f : 1f;
        if (pausePanel != null)
            pausePanel.SetActive(paused);
        if (paused && firstPauseButton != null && EventSystem.current != null)
            EventSystem.current.SetSelectedGameObject(firstPauseButton);
        ApplyCursor();
    }

    public void Resume()
    {
        if (paused)
            TogglePause();
    }

    public void Restart() => LoadScene(SceneManager.GetActiveScene().name);
    public void GoToMenu() => LoadScene(SceneNames.Menu);

    public void Quit()
    {
#if UNITY_EDITOR
        UnityEditor.EditorApplication.isPlaying = false;
#else
        Application.Quit();
#endif
    }

    public void LoadScene(string sceneName)
    {
        if (loading)
            return;
        loading = true;
        StartCoroutine(LoadRoutine(sceneName));
    }

    IEnumerator LoadRoutine(string sceneName)
    {
        StartCoroutine(FadeAudio(music, music != null ? music.volume : 0f, 0f, 0.6f));
        yield return Fade(fader, 1f, 0.6f);
        Time.timeScale = 1f;
        SceneManager.LoadScene(sceneName);
    }

    void ApplyCursor()
    {
        bool show = isMenu || paused || !hideCursorInPlay;
        Cursor.visible = show;
        Cursor.lockState = CursorLockMode.None;
    }

    IEnumerator TitleCard()
    {
        yield return new WaitForSecondsRealtime(0.6f);
        yield return Fade(titleCard, 1f, 0.9f);
        yield return new WaitForSecondsRealtime(2.6f);
        yield return Fade(titleCard, 0f, 1.2f);
    }

    IEnumerator ControlsHint()
    {
        controlsHint.alpha = 0f;
        yield return new WaitForSecondsRealtime(1.5f);
        yield return Fade(controlsHint, 1f, 0.8f);
        yield return new WaitForSecondsRealtime(9f);
        yield return Fade(controlsHint, 0f, 1.5f);
    }

    public static IEnumerator Fade(CanvasGroup group, float target, float seconds)
    {
        if (group == null)
            yield break;
        float start = group.alpha;
        for (float t = 0f; t < 1f; t += Time.unscaledDeltaTime / Mathf.Max(0.01f, seconds))
        {
            group.alpha = Mathf.Lerp(start, target, Mathf.SmoothStep(0f, 1f, t));
            yield return null;
        }
        group.alpha = target;
    }

    static IEnumerator FadeAudio(AudioSource source, float from, float to, float seconds)
    {
        if (source == null)
            yield break;
        source.volume = from;
        if (!source.isPlaying && to > 0f)
            source.Play();
        for (float t = 0f; t < 1f; t += Time.unscaledDeltaTime / seconds)
        {
            source.volume = Mathf.Lerp(from, to, t);
            yield return null;
        }
        source.volume = to;
    }
}
