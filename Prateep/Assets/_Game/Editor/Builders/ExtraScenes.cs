using System.IO;
using System.Linq;
using TMPro;
using UnityEditor;
using UnityEditor.Events;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;

namespace Prateep.EditorTools
{
    /// <summary>Main menu: a lantern-lit sala on a floating island; orbiting camera (legacy clip); stage select.</summary>
    public class MenuBuilder : StageBuilder
    {
        public override string SceneName => SceneNames.Menu;

        protected override void Build()
        {
            Look(new Kit.Look
            {
                sky = "Sky_Menu", sunHex = "#FFB080", sunIntensity = 0.9f, sunEuler = new Vector3(10f, 200f, 0f),
                ambientSky = "#4A3A80", ambientEquator = "#C06A78", ambientGround = "#20182A", ambientIntensity = 1.1f,
                fogHex = "#5A3A66", fogStart = 50f, fogEnd = 200f, bloomIntensity = 1.3f, bloomThreshold = 0.85f,
                contrast = 12f, saturation = 12f, vignette = 0.35f,
            }, "Menu");
            Kit.Model("Island_L", new Vector3(0f, -0.7f, 0f), decor, 0f, Col.None, 0.9f);
            Kit.Model("Sala", new Vector3(0f, 0f, 0f), decor, 180f, Col.None, 1.1f);
            Kit.Model("Chedi_Small", new Vector3(-6.5f, 0f, 3f), decor, 0f, Col.None, 1.1f);
            Kit.Model("Tree_Frangipani", new Vector3(6f, 0f, 3.5f), decor, 30f, Col.None);
            Kit.Model("Bamboo_Clump", new Vector3(-5f, 0f, -5f), decor, 0f, Col.None);
            var orb = Kit.Empty("OrbFloat", new Vector3(0f, 1.6f, 0f), decor);
            var bob = Kit.Empty("Bob", Vector3.zero, orb.transform);
            Kit.LegacyAnim(bob, true, "Bob_Gentle");
            Kit.Model("PlayerOrb", Vector3.zero, bob.transform, 0f, Col.None, 1.2f, "Orb", false);
            Kit.Point("OrbLight", Vector3.zero, bob.transform, "#FFC870", 3f, 9f, flicker: true);
            foreach (var p in new[] { new Vector3(-3f, 0f, -3f), new Vector3(3f, 0f, -3f) })
            {
                var post = Kit.Model("Pillar_Thai", p, decor, 0f, Col.None, 0.8f);
                Kit.Model("KhomLanna", new Vector3(0f, 3.3f, 0f), post.transform, 0f, Col.None, 1.25f);
                Kit.Point("Lantern", new Vector3(0f, 2.8f, 0f), post.transform, "#FFA850", 2.4f, 7f, flicker: true);
            }
            for (int i = 0; i < 10; i++)
            {
                float a = i * 0.63f;
                Kit.Model(i % 2 == 0 ? "Cloud_A" : "Cloud_B", new Vector3(Mathf.Cos(a) * 34f, -10f - (i % 3) * 3f, Mathf.Sin(a) * 34f),
                          decor, i * 40f, Col.None, 2.6f);
            }
            // sky lanterns released forever (class HitAndClone/HitAndDestroy on a dummy "Player" sensor)
            var sensor = Kit.Empty("Player", new Vector3(0f, -40f, 0f), logic);
            sensor.AddComponent<SphereCollider>().radius = 0.5f;
            Kit.Kinematic(sensor);
            var start = Kit.Trigger("Release", sensor.transform.position, Vector3.one * 2f, logic);
            var prefab = Blocks.PrefabAt("KhomLoi");
            foreach (var (p, t) in new[] { (new Vector3(-12f, -12f, 8f), 2.3f), (new Vector3(10f, -12f, 12f), 2.9f),
                                            (new Vector3(-6f, -12f, 20f), 3.3f), (new Vector3(16f, -12f, -4f), 2.6f) })
            {
                var e = Kit.Empty("LanternEmitter", p, logic);
                Kit.Clone(start, "Player", prefab, e.transform, e.transform, repeat: true, interval: t);
            }
            Kit.DestroyHit(Kit.Trigger("Ceiling", new Vector3(0f, 18f, 0f), new Vector3(200f, 1f, 200f), logic),
                           "KhomLoi(Clone)", null, destroyOther: true);
            Ambient("FX_Fireflies", new Vector3(0f, 2f, 0f), new Vector3(0.5f, 1f, 0.5f));

            // camera rig orbiting the sala on a legacy loop clip
            var rig = Kit.Empty("CameraRig", new Vector3(0f, 0f, 0f), level);
            Kit.LegacyAnim(rig, true, "Orbit_Slow");
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            camGo.transform.SetParent(rig.transform, false);
            // looking a little left of the sala keeps it in the right third, clear of the menu on the left
            camGo.transform.localPosition = new Vector3(0f, 4.6f, -18f);
            camGo.transform.localRotation = Quaternion.Euler(8f, -14f, 0f);
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = 45f;
            cam.cullingMask = ~((1 << ProjectSetup.LogicLayer) | (1 << ProjectSetup.MapOnlyLayer));
            var data = camGo.AddComponent<UniversalAdditionalCameraData>();
            data.renderPostProcessing = true;
            data.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
            camGo.AddComponent<AudioListener>();

            BuildMenuUI();
        }

        void BuildMenuUI()
        {
            var flowGo = new GameObject("GameFlow");
            var flow = flowGo.AddComponent<GameFlow>();
            flow.isMenu = true;
            flow.allowPause = false;
            flow.showTitleCard = false;
            flow.music = Kit.Audio(flowGo, "menu", 0f);
            flow.ambience = Kit.Audio(flowGo, "amb_night", 0f);
            var menu = flowGo.AddComponent<MainMenu>();
            var canvas = UIKit.Canvas("MenuUI", 10);
            var root = canvas.transform;
            var gold = new Color(0.96f, 0.79f, 0.38f);
            var cream = new Color(1f, 0.96f, 0.88f);
            UIKit.Shade(root, "LeftShade", new Vector2(0.24f, 0.5f), Vector2.zero, new Vector2(1500f, 1700f), 0.62f);
            UIKit.Shade(root, "FootShade", new Vector2(0.5f, 0f), new Vector2(0f, 30f), new Vector2(2000f, 200f), 0.45f);
            var emblem = UIKit.Img(root, "Emblem", UIKit.SpriteAt("Icon_Lotus.png"), Color.white);
            Place(emblem.rectTransform, new Vector2(0.27f, 0.79f), new Vector2(170f, 170f));
            var title = UIKit.Text(root, "Title", "PRATEEP", 150, gold);
            Place(title.rectTransform, new Vector2(0.27f, 0.62f), new Vector2(900f, 180f));
            title.characterSpacing = 14f;
            var sub = UIKit.Text(root, "Subtitle", "LIGHT OF HIMMAPAN", 40, cream);
            Place(sub.rectTransform, new Vector2(0.27f, 0.52f), new Vector2(900f, 60f));
            sub.characterSpacing = 22f;
            var panel = UIKit.Rect("Buttons", root, new Vector2(0.27f, 0.25f), new Vector2(0.27f, 0.25f), new Vector2(0.5f, 0.5f),
                                   Vector2.zero, new Vector2(560f, 420f));
            var play = UIKit.MakeButton(panel, "Play", new Vector2(0f, 150f), new Vector2(460f, 78f), menu.Play);
            UIKit.MakeButton(panel, "Stage 1  Lotus Dawn", new Vector2(0f, 64f), new Vector2(460f, 64f), menu.Stage1);
            UIKit.MakeButton(panel, "Stage 2  Naga River", new Vector2(0f, -6f), new Vector2(460f, 64f), menu.Stage2);
            UIKit.MakeButton(panel, "Stage 3  Yi Peng", new Vector2(0f, -76f), new Vector2(460f, 64f), menu.Stage3);
            // utility row, one size smaller than the stage buttons and spanning the same 460 px; the widths are split
            // so both labels get the same ~45 px of padding ("Asset Gallery" is 204 px wide at 32, "Quit" 64 px)
            UIKit.MakeButton(panel, "Asset Gallery", new Vector2(-83f, -158f), new Vector2(294f, 64f), menu.Gallery, 32f);
            UIKit.MakeButton(panel, "Quit", new Vector2(153f, -158f), new Vector2(154f, 64f), menu.Quit, 32f);
            menu.firstSelected = play.gameObject;
            var foot = UIKit.Text(root, "Footer",
                                  $"Built on the class Condition-Action scripts  {UIKit.MidDot}  Unity 6  {UIKit.MidDot}  models made in Blender",
                                  24, new Color(1f, 0.95f, 0.85f, 0.7f));
            Place(foot.rectTransform, new Vector2(0.5f, 0.04f), new Vector2(1600f, 40f));
            var fader = UIKit.Img(root, "Fader", null, Color.black);
            flow.fader = fader.gameObject.AddComponent<CanvasGroup>();
            flow.fader.blocksRaycasts = false;
            UIKit.EventSystem();
        }

        public static void Place(RectTransform rt, Vector2 anchor, Vector2 size)
        {
            rt.anchorMin = rt.anchorMax = anchor;
            rt.pivot = new Vector2(0.5f, 0.5f);
            rt.anchoredPosition = Vector2.zero;
            rt.sizeDelta = size;
        }
    }

    /// <summary>Gallery of every Blender model on a pedestal, explored with the first-class Fly.cs camera.</summary>
    public class GalleryBuilder : StageBuilder
    {
        public override string SceneName => SceneNames.Gallery;

        protected override void Build()
        {
            Look(new Kit.Look
            {
                sky = "Sky_Sunrise", sunHex = "#FFE2B8", sunIntensity = 1.6f, sunEuler = new Vector3(38f, -140f, 0f),
                ambientSky = "#BFD8F0", ambientEquator = "#F2D6BE", ambientGround = "#8C7C6C", fogHex = "#F2DCC8",
                fogStart = 140f, fogEnd = 460f, bloomIntensity = 0.6f, postExposure = -0.35f, contrast = 16f, saturation = 14f,
                vignette = 0.28f,
            }, "Gallery");
            var models = AssetDatabase.FindAssets("t:Model", new[] { ModelImportRules.ModelDir })
                .Select(g => Path.GetFileNameWithoutExtension(AssetDatabase.GUIDToAssetPath(g)))
                .Where(n => n != "Water_Plane" && n != "Decal_Strip").OrderBy(n => n).ToList();
            int cols = 8;
            float spacing = 7f;
            for (int i = 0; i < models.Count; i++)
            {
                int r = i / cols, c = i % cols;
                var pos = new Vector3((c - (cols - 1) / 2f) * spacing, 0f, 10f + r * spacing);
                var ped = Kit.Model("Pedestal", pos, level, 0f, Col.Box);
                var m = Kit.Model(models[i], Vector3.zero, level, 200f, Col.None, 1f, models[i], false);
                var b = Bounds(m);
                float s = Mathf.Min(1f, 3.4f / Mathf.Max(b.size.x, Mathf.Max(b.size.y, b.size.z)));
                m.transform.localScale = Vector3.one * s;
                b = Bounds(m);
                m.transform.position += new Vector3(pos.x - b.center.x, 1.2f - b.min.y, pos.z - b.center.z);
                Kit.WorldText(models[i].Replace("_", " "), pos + new Vector3(0f, 0.6f, -0.78f), level, 3.2f, "#3A2414", 0f, 1.3f, 0.3f);
            }
            var floor = Kit.Model("Tile_8x8", new Vector3(0f, 0f, 38f), level, 0f, Col.None, 1f);
            floor.transform.localScale = new Vector3(8f, 1f, 9.5f);
            Kit.SetMaterial(floor, "StoneDark");
            Kit.Model("Island_L", new Vector3(0f, -0.7f, 30f), decor, 0f, Col.None, 3f);
            Kit.Sign(decor, new Vector3(-3f, 0f, 0f), 180f, "ASSET GALLERY", "Fly: WASD + mouse");
            Kit.Sign(decor, new Vector3(3f, 0f, 0f), 180f, "MADE IN BLENDER", "Shift: faster   Esc: menu");

            // first-class Fly.cs camera; named "Player" with a kinematic body so the class HitAndLoadScene portal sees it
            var camGo = new GameObject("Player");
            camGo.tag = "MainCamera";
            camGo.transform.position = new Vector3(0f, 6f, -8f);
            camGo.transform.rotation = Quaternion.Euler(18f, 0f, 0f);
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = 55f;
            cam.cullingMask = ~((1 << ProjectSetup.LogicLayer) | (1 << ProjectSetup.MapOnlyLayer));
            var data = camGo.AddComponent<UniversalAdditionalCameraData>();
            data.renderPostProcessing = true;
            data.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
            camGo.AddComponent<AudioListener>();
            camGo.AddComponent<Fly>();
            camGo.AddComponent<HoldViewWhilePaused>(); // Fly.cs reads the mouse even while paused
            camGo.AddComponent<SphereCollider>().radius = 0.4f;
            Kit.Kinematic(camGo);
            var portal = Kit.Model("Portal_Ring", new Vector3(-9f, 0f, -1f), level, 240f, Col.None, 1f, "ExitPortal");
            var t = Kit.Trigger("PortalZone", new Vector3(0f, 1.9f, 0f), new Vector3(3f, 3.4f, 1.2f), portal.transform);
            Kit.LoadScene(t, "Player", SceneNames.Menu);
            Kit.Point("PortalLight", new Vector3(0f, 2f, -0.6f), portal.transform, "#A070FF", 3f, 8f);
            Kit.WorldText("EXIT", new Vector3(0f, 4.4f, 0f), portal.transform, 6f, "#FFF2D8", 180f, 3f, 1f);

            ui = UIKit.BuildGameUI("Gallery", "Blender Asset Gallery", "Icon_Lotus.png", 0, "", "", "ending", null);
            ui.canvas.transform.Find("ControlsHint").GetComponentInChildren<TextMeshProUGUI>().text =
                "WASD  fly      MOUSE  look      SHIFT  faster      ESC  menu";
        }

        static Bounds Bounds(GameObject go)
        {
            var rs = go.GetComponentsInChildren<Renderer>();
            var b = rs[0].bounds;
            foreach (var r in rs) b.Encapsulate(r.bounds);
            return b;
        }
    }

    /// <summary>Ending: sunrise over Himmapan seen from a still camera, credits rolled by a legacy clip.</summary>
    public class EndingBuilder : StageBuilder
    {
        public override string SceneName => SceneNames.Ending;

        protected override void Build()
        {
            Look(new Kit.Look
            {
                sky = "Sky_Sunrise", sunHex = "#FFD6A0", sunIntensity = 1.8f, sunEuler = new Vector3(8f, 180f, 0f),
                ambientSky = "#A8C8F0", ambientEquator = "#FFC8A0", ambientGround = "#806A5A", fogHex = "#FFD8B8",
                fogStart = 110f, fogEnd = 380f, bloomIntensity = 1.2f, bloomThreshold = 0.9f, postExposure = -0.25f,
                contrast = 15f, saturation = 16f, vignette = 0.3f, temperature = 12f,
            }, "Ending");
            Kit.Model("Island_L", new Vector3(0f, -0.7f, 40f), decor, 0f, Col.None, 1.2f);
            Kit.Model("Prang", new Vector3(0f, 0f, 44f), decor, 0f, Col.None);
            var flame = Kit.Model("Fireball", new Vector3(0f, 21f, 44f), decor, 0f, Col.None, 1.6f, "GreatFlame");
            flame.transform.rotation = Quaternion.Euler(180f, 0f, 0f);
            Kit.SetMaterial(flame, "Glow_Gold");
            Kit.Point("GreatFlameLight", new Vector3(0f, 21f, 42f), decor, "#FFC060", 8f, 40f, flicker: true);
            Kit.Model("Island_M", new Vector3(-26f, 2f, 30f), decor, 0f, Col.None);
            Kit.Model("Sala", new Vector3(-26f, 2f, 30f), decor, 160f, Col.None);
            Kit.Model("Island_M", new Vector3(24f, -2f, 26f), decor, 90f, Col.None);
            Kit.Model("Chedi_Large", new Vector3(24f, -2f, 26f), decor, 0f, Col.None, 0.7f);
            Kit.Model("Island_S", new Vector3(-12f, 8f, 70f), decor, 0f, Col.None);
            Kit.Model("Tree_Bodhi", new Vector3(-12f, 8f, 70f), decor, 0f, Col.None);
            for (int i = 0; i < 12; i++)
            {
                float a = i * 0.55f;
                Kit.Model(i % 2 == 0 ? "Cloud_A" : "Cloud_B", new Vector3(Mathf.Cos(a) * 60f, -8f - (i % 3) * 3f, 40f + Mathf.Sin(a) * 50f),
                          decor, i * 30f, Col.None, 3f);
            }
            var sensor = Kit.Empty("Player", new Vector3(0f, -40f, 0f), logic);
            sensor.AddComponent<SphereCollider>().radius = 0.5f;
            Kit.Kinematic(sensor);
            var start = Kit.Trigger("Release", sensor.transform.position, Vector3.one * 2f, logic);
            var prefab = Blocks.PrefabAt("KhomLoi");
            for (int i = 0; i < 8; i++)
            {
                var e = Kit.Empty("LanternEmitter", new Vector3(-30f + i * 8.5f, -10f, 20f + (i % 3) * 14f), logic);
                Kit.Clone(start, "Player", prefab, e.transform, e.transform, repeat: true, interval: 1.6f + (i % 4) * 0.5f);
            }
            Kit.DestroyHit(Kit.Trigger("Ceiling", new Vector3(0f, 26f, 40f), new Vector3(300f, 1f, 300f), logic),
                           "KhomLoi(Clone)", null, destroyOther: true);
            Ambient("FX_GoldDust", new Vector3(0f, 6f, 20f), new Vector3(1.5f, 1f, 1.5f));
            Ambient("FX_Petals", new Vector3(0f, 10f, 20f), new Vector3(1.4f, 1f, 1.4f));

            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            camGo.transform.position = new Vector3(0f, 6f, -6f);
            camGo.transform.rotation = Quaternion.Euler(-6f, 0f, 0f);
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = 50f;
            cam.cullingMask = ~((1 << ProjectSetup.LogicLayer) | (1 << ProjectSetup.MapOnlyLayer));
            var data = camGo.AddComponent<UniversalAdditionalCameraData>();
            data.renderPostProcessing = true;
            data.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
            camGo.AddComponent<AudioListener>();
            // a still camera: the credits are read, not explored (the class MouseLook turned the view as the cursor
            // went to the Main Menu button)

            var flowGo = new GameObject("GameFlow");
            var flow = flowGo.AddComponent<GameFlow>();
            flow.isMenu = true;
            flow.allowPause = false;
            flow.showTitleCard = false;
            flow.music = Kit.Audio(flowGo, "ending", 0f);
            var canvas = UIKit.Canvas("EndingUI", 10);
            // a bright dawn: dark ink on a soft parchment glow reads better than light text
            UIKit.Shade(canvas.transform, "CreditsGlow", new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(1800f, 1500f), 0.7f,
                        new Color(1f, 0.97f, 0.9f));
            var credits = UIKit.Rect("Credits", canvas.transform, new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(0.5f, 0f),
                                     new Vector2(0f, -700f), new Vector2(1200f, 1500f));
            var t = UIKit.Text(credits, "Text",
                "<size=120><color=#9A5410>PRATEEP</color></size>\n<size=40>LIGHT OF HIMMAPAN</size>\n\n\n" +
                "The lamp on Mount Meru burns again.\nDawn returns to the forest of Himmapan.\n\n\n" +
                "<color=#9A5410>GAME DESIGN & LEVEL DESIGN</color>\nPuzzle game for the Game Design course\n\n" +
                "<color=#9A5410>MECHANICS</color>\nClass package scripts: HitAndShowHide, HitAndPlayAnimation,\nHitAndSetTransform, HitAndClone, HitAndDestroy, HitAndLoadScene,\n" +
                "BallController, CanJump, CameraFollow, LookAtTarget, ScrollingUVs,\nFly, Spin, CameraFacing\n\n" +
                "New mechanics: checkpoints & respawn, Garuda wind,\nlantern sequence, camera zones\n\n" +
                "<color=#9A5410>ART</color>\nAll models made in Blender 5.3 (Python, bpy)\nCandles from the class Session 2 package\n\n" +
                "<color=#9A5410>SOUND</color>\nGong, bells, ranat and khim voices synthesized in Python\n\n" +
                $"<color=#9A5410>TECHNOLOGY</color>\nUnity 6 {UIKit.MidDot} URP {UIKit.MidDot} custom HLSL shaders\n\n\n" +
                "<size=46>Thank you for playing</size>",
                36, new Color(0.24f, 0.15f, 0.09f));
            t.textWrappingMode = TextWrappingModes.Normal;
            t.alignment = TextAlignmentOptions.Top;
            Kit.LegacyAnim(credits.gameObject, true, "Credits_Roll");
            var back = UIKit.MakeButton(canvas.transform, "Main Menu", Vector2.zero, new Vector2(300f, 70f), flow.GoToMenu);
            var brt = (RectTransform)back.transform;
            brt.anchorMin = brt.anchorMax = new Vector2(0.92f, 0.07f);
            var fader = UIKit.Img(canvas.transform, "Fader", null, Color.black);
            flow.fader = fader.gameObject.AddComponent<CanvasGroup>();
            flow.fader.blocksRaycasts = false;
            UIKit.EventSystem();
        }
    }
}
