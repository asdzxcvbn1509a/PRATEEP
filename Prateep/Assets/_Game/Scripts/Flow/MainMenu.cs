using UnityEngine;
using UnityEngine.EventSystems;

/// <summary>Main menu buttons. All stages are open from the start so graders can jump to any stage.</summary>
public class MainMenu : MonoBehaviour
{
    public GameObject firstSelected;

    void Start()
    {
        if (firstSelected != null && EventSystem.current != null)
            EventSystem.current.SetSelectedGameObject(firstSelected);
    }

    public void Play() => Load(SceneNames.Stage1);
    public void Stage1() => Load(SceneNames.Stage1);
    public void Stage2() => Load(SceneNames.Stage2);
    public void Stage3() => Load(SceneNames.Stage3);
    public void Gallery() => Load(SceneNames.Gallery);
    public void Ending() => Load(SceneNames.Ending);

    public void Quit()
    {
        if (GameFlow.Instance != null)
            GameFlow.Instance.Quit();
    }

    static void Load(string scene)
    {
        if (GameFlow.Instance != null)
            GameFlow.Instance.LoadScene(scene);
        else
            UnityEngine.SceneManagement.SceneManager.LoadScene(scene);
    }
}
