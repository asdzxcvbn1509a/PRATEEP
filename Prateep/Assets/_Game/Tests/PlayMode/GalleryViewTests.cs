using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

/// <summary>
/// The Gallery camera runs the first-class Fly.cs, which turns the view by the cursor's movement every frame, even while
/// the game is paused. These check that HoldViewWhilePaused keeps the view still on the first frame and while the pause
/// menu is open, and lets it turn again after Resume. Mouse-look is simulated by turning the camera from the test
/// coroutine, which runs after Update and before LateUpdate, the same point in the frame where Fly.cs turns it.
/// </summary>
public class GalleryViewTests
{
    // GalleryBuilder's camera pose
    static readonly Quaternion Authored = Quaternion.Euler(18f, 0f, 0f);

    [UnityTest]
    public IEnumerator ViewHoldsOnFirstFrameAndWhilePaused()
    {
        SceneManager.LoadScene("Gallery");
        for (int i = 0; i < 5; i++)
            yield return null;
        var cam = GameObject.Find("Player").transform;
        Assert.IsNotNull(cam.GetComponent("Fly"), "the Gallery camera should run the class Fly.cs");
        // Fly.cs measures its first cursor move from (255, 255); without the hold the view starts tens of degrees off
        Assert.Less(Quaternion.Angle(cam.rotation, Authored), 0.5f, "the view jumped on the first frame");

        var flow = GameObject.Find("GameFlow");
        flow.SendMessage("TogglePause");
        Assert.AreEqual(0f, Time.timeScale, "pause should stop time");
        yield return null; // the pose is taken at the end of the frame the pause starts in
        var paused = cam.rotation;
        for (int i = 0; i < 10; i++)
        {
            cam.Rotate(4f, 25f, 0f, Space.World); // the cursor sweeping toward a menu button
            yield return null;
            Assert.Less(Quaternion.Angle(cam.rotation, paused), 0.5f, $"the view turned while paused (frame {i})");
        }

        flow.SendMessage("TogglePause");
        yield return null; // the Resume frame itself is still held
        var resumed = cam.rotation;
        cam.Rotate(0f, 25f, 0f, Space.World);
        yield return null;
        Assert.Greater(Quaternion.Angle(cam.rotation, resumed), 20f, "mouse-look should work again after Resume");
    }

    /// <summary>The Ending is for reading the credits: its camera has no mouse-look and does not move.</summary>
    [UnityTest]
    public IEnumerator EndingCameraStaysStill()
    {
        SceneManager.LoadScene("Ending");
        for (int i = 0; i < 5; i++)
            yield return null;
        var cam = Camera.main.transform;
        foreach (var look in new[] { "MouseLook", "Fly" })
            Assert.IsNull(cam.GetComponent(look), $"the Ending camera should not have {look}");
        var pose = (cam.position, cam.rotation);
        for (int i = 0; i < 30; i++)
            yield return null;
        Assert.Less(Vector3.Distance(cam.position, pose.position), 0.001f, "the Ending camera moved");
        Assert.Less(Quaternion.Angle(cam.rotation, pose.rotation), 0.01f, "the Ending camera turned");
    }
}
