using UnityEngine;

/// <summary>
/// Keeps a mouse-look camera still while the pause menu is open.
/// The first-class Fly.cs turns the camera by how far the cursor moved since the last frame, whatever Time.timeScale is,
/// so moving the cursor onto a pause-menu button used to swing the view. Fly keeps running (it has to keep tracking the
/// cursor, or the whole distance moved during the pause would land as one jump on Resume); this puts the pose back after
/// it, every frame while paused.
/// It also holds the very first frame: Fly measures its first cursor move from a fixed (255, 255) instead of from where
/// the cursor really is, which turned the view by tens of degrees the moment the scene opened.
/// </summary>
public class HoldViewWhilePaused : MonoBehaviour
{
    Vector3 heldPosition;
    Quaternion heldRotation;
    bool holding = true; // the first frame is held

    void Awake()
    {
        heldPosition = transform.position;
        heldRotation = transform.rotation;
    }

    // LateUpdate runs after every Update, so this always has the last word over Fly.cs for the frame
    void LateUpdate()
    {
        bool paused = GameFlow.Instance != null && GameFlow.Instance.Paused;
        if (holding)
        {
            transform.SetPositionAndRotation(heldPosition, heldRotation);
            holding = paused;
        }
        else if (paused)
        {
            heldPosition = transform.position;
            heldRotation = transform.rotation;
            holding = true;
        }
    }
}
