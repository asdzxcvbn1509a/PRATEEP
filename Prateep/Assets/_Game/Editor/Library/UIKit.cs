using System.IO;
using TMPro;
using UnityEditor;
using UnityEditor.Events;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Events;
using UnityEngine.TextCore.LowLevel;
using UnityEngine.UI;

namespace Prateep.EditorTools
{
    /// <summary>Builds the TMP font from the class font (Futura Bold) and the per-scene UI canvas.</summary>
    public static class UIKit
    {
        const string FontPath = "Assets/_Game/UI/Fonts/Futura_SDF.asset";
        const string ClassFont = "Assets/Downloads/Session3/Fonts/Futura Bold.TTF";
        public const string UiDir = "Assets/_Game/UI";

        public static TMP_FontAsset Font => AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(FontPath);
        public static Sprite SpriteAt(string file) => AssetDatabase.LoadAssetAtPath<Sprite>($"{UiDir}/{file}");

        /// <summary>
        /// Middle dot for in-game text. The class Futura Bold maps · • — – to empty glyphs (they render as gaps),
        /// so this raises the font's own period to mid-height with TMP rich text instead.
        /// </summary>
        public const string MidDot = "<voffset=0.18em>.</voffset>";

        static readonly Color Gold = new Color(0.95f, 0.78f, 0.36f);
        static readonly Color Cream = new Color(1f, 0.96f, 0.88f);

        [MenuItem("PRATEEP/Library/Build Font")]
        public static void BuildFont()
        {
            if (Font != null) return;
            var src = AssetDatabase.LoadAssetAtPath<Font>(ClassFont);
            var fa = TMP_FontAsset.CreateFontAsset(src, 90, 9, GlyphRenderMode.SDFAA, 1024, 1024,
                                                   AtlasPopulationMode.Dynamic, true);
            fa.name = "Futura_SDF";
            AssetDatabase.CreateAsset(fa, FontPath);
            fa.atlasTextures[0].name = "Futura_SDF Atlas";
            AssetDatabase.AddObjectToAsset(fa.atlasTextures[0], fa);
            fa.material.name = "Futura_SDF Material";
            AssetDatabase.AddObjectToAsset(fa.material, fa);
            fa.TryAddCharacters(" !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~—·•–’“”");
            EditorUtility.SetDirty(fa);
            AssetDatabase.SaveAssets();
            Debug.Log("[PRATEEP] Font asset created from the class Futura Bold");
        }

        /// <summary>
        /// The class Futura Bold ships a broken 'kern' table: comma + space is -0.3 em (the space after a comma vanishes)
        /// and "ip" / "mp" are +0.1 em (gaps in "scripts", "jump", "Temple"). The font asset keeps no kerning pairs and
        /// never fetches them again when it adds glyphs (in the editor or in the player, which rebuilds dynamic data).
        /// </summary>
        [MenuItem("PRATEEP/Library/Disable Font Kerning")]
        public static void DisableFontKerning()
        {
            var fa = Font;
            if (fa == null) return;
            var pairs = fa.fontFeatureTable.glyphPairAdjustmentRecords;
            if (!fa.getFontFeatures && pairs.Count == 0) return;
            int removed = pairs.Count;
            fa.getFontFeatures = false;
            pairs.Clear();
            fa.ReadFontAssetDefinition(); // rebuilds the pair lookup TMP reads while laying out text
            EditorUtility.SetDirty(fa);
            AssetDatabase.SaveAssets();
            Debug.Log($"[PRATEEP] Font kerning off ({removed} broken pairs removed from the class Futura Bold)");
        }

        // -------------------------------------------------------------------------------- primitives
        public static RectTransform Rect(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax,
                                         Vector2 pivot, Vector2 pos, Vector2 size)
        {
            var go = new GameObject(name, typeof(RectTransform));
            go.transform.SetParent(parent, false);
            var rt = (RectTransform)go.transform;
            rt.anchorMin = anchorMin;
            rt.anchorMax = anchorMax;
            rt.pivot = pivot;
            rt.anchoredPosition = pos;
            rt.sizeDelta = size;
            return rt;
        }

        public static RectTransform Stretch(string name, Transform parent)
        {
            var rt = Rect(name, parent, Vector2.zero, Vector2.one, new Vector2(0.5f, 0.5f), Vector2.zero, Vector2.zero);
            return rt;
        }

        public static TextMeshProUGUI Text(Transform parent, string name, string text, float size, Color color,
                                           TextAlignmentOptions align = TextAlignmentOptions.Center)
        {
            var rt = Stretch(name, parent);
            var t = rt.gameObject.AddComponent<TextMeshProUGUI>();
            t.font = Font;
            t.text = text;
            t.fontSize = size;
            t.color = color;
            t.alignment = align;
            t.textWrappingMode = TextWrappingModes.NoWrap;
            t.raycastTarget = false;
            return t;
        }

        public static Image Img(Transform parent, string name, Sprite sprite, Color color, bool sliced = false)
        {
            var rt = Stretch(name, parent);
            var img = rt.gameObject.AddComponent<Image>();
            img.sprite = sprite;
            img.color = color;
            img.type = sliced ? Image.Type.Sliced : Image.Type.Simple;
            img.raycastTarget = false;
            return img;
        }

        /// <summary>Soft dark backdrop (the radial Dot sprite stretched) that keeps text readable over bright skies.</summary>
        public static Image Shade(Transform parent, string name, Vector2 anchor, Vector2 pos, Vector2 size, float alpha,
                                  Color? tint = null)
        {
            var rt = Rect(name, parent, anchor, anchor, new Vector2(0.5f, 0.5f), pos, size);
            var img = rt.gameObject.AddComponent<Image>();
            img.sprite = SpriteAt("Dot.png");
            var c = tint ?? new Color(0.05f, 0.03f, 0.09f);
            img.color = new Color(c.r, c.g, c.b, alpha);
            img.raycastTarget = false;
            return img;
        }

        public static Button MakeButton(Transform parent, string label, Vector2 pos, Vector2 size, UnityAction onClick,
                                        float fontSize = 36f)
        {
            var rt = Rect("Button_" + label.Replace(" ", ""), parent, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                          new Vector2(0.5f, 0.5f), pos, size);
            var img = rt.gameObject.AddComponent<Image>();
            img.sprite = SpriteAt("Frame.png");
            img.type = Image.Type.Sliced;
            img.color = new Color(1f, 1f, 1f, 0.92f);
            var b = rt.gameObject.AddComponent<Button>();
            var cb = b.colors;
            cb.normalColor = new Color(1f, 1f, 1f, 0.92f);
            cb.highlightedColor = new Color(1f, 0.86f, 0.55f, 1f);
            cb.selectedColor = new Color(1f, 0.86f, 0.55f, 1f);
            cb.pressedColor = new Color(0.9f, 0.7f, 0.4f, 1f);
            b.colors = cb;
            // the margin keeps the label inside the frame's gold double line (about 17 px in from the edge);
            // a label too long for its button shrinks instead of spilling over the frame
            var t = Text(rt, "Label", label, fontSize, Cream);
            t.margin = new Vector4(26f, 0f, 26f, 0f);
            t.enableAutoSizing = true;
            t.fontSizeMax = fontSize;
            t.fontSizeMin = Mathf.Round(fontSize * 0.6f);
            UnityEventTools.AddPersistentListener(b.onClick, onClick);
            return b;
        }

        public static Canvas Canvas(string name, int order)
        {
            var go = new GameObject(name, typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            var c = go.GetComponent<Canvas>();
            c.renderMode = RenderMode.ScreenSpaceOverlay;
            c.sortingOrder = order;
            var s = go.GetComponent<CanvasScaler>();
            s.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            s.referenceResolution = new Vector2(1920, 1080);
            s.matchWidthOrHeight = 0.5f;
            return c;
        }

        public static void EventSystem()
        {
            var es = new GameObject("EventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
        }

        // -------------------------------------------------------------------------------- game UI
        public class GameUI
        {
            public GameFlow flow;
            public Canvas canvas;
            public GameObject[] litIcons;
            public GameObject stageClear;
            public GameObject fadeOverlay;
        }

        /// <summary>HUD + title card + pause menu + fades for a gameplay scene.</summary>
        public static GameUI BuildGameUI(string title, string subtitle, string iconFile, int iconCount,
                                         string clearTitle, string clearLine, string music, string ambience)
        {
            var ui = new GameUI();
            var flowGo = new GameObject("GameFlow");
            var flow = flowGo.AddComponent<GameFlow>();
            ui.flow = flow;
            flow.stageTitle = title;
            flow.stageSubtitle = subtitle;
            flow.music = string.IsNullOrEmpty(music) ? null : Kit.Audio(flowGo, music, 0f);
            flow.ambience = string.IsNullOrEmpty(ambience) ? null : Kit.Audio(flowGo, ambience, 0f);

            var canvas = Canvas("GameUI", 10);
            ui.canvas = canvas;
            var root = canvas.transform;

            // HUD: stage label + collectible slots (grey) with lit overlays (shown by class HitAndShowHide)
            Shade(root, "HudShade", new Vector2(0f, 1f), new Vector2(260f, -120f), new Vector2(1250f, 540f), 0.72f);
            var hud = Rect("HUD", root, new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(48f, -36f),
                           new Vector2(700f, 160f));
            var label = Text(hud, "StageLabel", subtitle.ToUpperInvariant(), 34, new Color(1f, 0.93f, 0.78f, 1f),
                             TextAlignmentOptions.TopLeft);
            label.characterSpacing = 8f;
            ui.litIcons = new GameObject[iconCount];
            var icon = SpriteAt(iconFile);
            for (int i = 0; i < iconCount; i++)
            {
                var slot = Rect("Slot" + (i + 1), hud, new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(0f, 1f),
                                new Vector2(i * 92f, -52f), new Vector2(84f, 84f));
                Img(slot, "Empty", icon, new Color(1f, 0.95f, 0.85f, 0.3f)); // ghost of the collectible
                var lit = Img(slot, "Lit", icon, Color.white);
                lit.gameObject.AddComponent<UIFadeIn>().fromScale = 0.2f;
                lit.gameObject.SetActive(false);
                ui.litIcons[i] = lit.gameObject;
            }
            if (iconCount == 0) hud.sizeDelta = new Vector2(700f, 50f);

            // Controls hint (fades out by itself)
            var hint = Rect("ControlsHint", root, new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(0.5f, 0f),
                            new Vector2(0f, 40f), new Vector2(1500f, 60f));
            flow.controlsHint = hint.gameObject.AddComponent<CanvasGroup>();
            Shade(hint, "HintShade", new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(1900f, 230f), 0.5f);
            Text(hint, "Text", "WASD / ARROWS  roll      SPACE  jump      R  restart      ESC  pause", 28,
                 new Color(1f, 0.97f, 0.9f, 0.85f));

            // Title card
            var card = Stretch("TitleCard", root);
            flow.titleCard = card.gameObject.AddComponent<CanvasGroup>();
            flow.titleCard.blocksRaycasts = false;
            var t1 = Text(card, "Title", title.ToUpperInvariant(), 44, Gold);
            t1.rectTransform.anchoredPosition = new Vector2(0f, 120f);
            t1.characterSpacing = 18f;
            var t2 = Text(card, "Subtitle", subtitle, 110, Cream);
            t2.rectTransform.anchoredPosition = new Vector2(0f, 20f);
            var orn = Img(card, "Ornament", SpriteAt("Icon_Lotus.png"), Color.white);
            orn.rectTransform.anchorMin = orn.rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
            orn.rectTransform.sizeDelta = new Vector2(120f, 120f);
            orn.rectTransform.anchoredPosition = new Vector2(0f, -100f);
            flow.titleText = t1;
            flow.subtitleText = t2;

            // Stage clear banner (shown by class HitAndShowHide at the goal)
            var clear = Rect("StageClear", root, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                             new Vector2(0f, 120f), new Vector2(1100f, 300f));
            Img(clear, "Frame", SpriteAt("Frame.png"), new Color(1f, 1f, 1f, 0.95f), sliced: true);
            var c1 = Text(clear, "Title", clearTitle, 84, Gold);
            c1.rectTransform.anchoredPosition = new Vector2(0f, 40f);
            c1.characterSpacing = 10f;
            var c2 = Text(clear, "Line", clearLine, 36, Cream);
            c2.rectTransform.anchoredPosition = new Vector2(0f, -60f);
            clear.gameObject.AddComponent<UIFadeIn>().duration = 0.7f;
            clear.gameObject.SetActive(false);
            ui.stageClear = clear.gameObject;

            // Fade overlay (white flash into the next stage), shown by the delay weight
            var overlay = Img(root, "FadeOverlay", null, new Color(1f, 0.97f, 0.9f, 1f));
            var ofi = overlay.gameObject.AddComponent<UIFadeIn>();
            ofi.scalePop = false;
            ofi.duration = 1.0f;
            overlay.gameObject.SetActive(false);
            ui.fadeOverlay = overlay.gameObject;

            BuildPause(root, flow);

            // Scene fader (black, fades out at scene start)
            var fader = Img(root, "Fader", null, Color.black);
            flow.fader = fader.gameObject.AddComponent<CanvasGroup>();
            flow.fader.blocksRaycasts = false;
            EventSystem();
            return ui;
        }

        static void BuildPause(Transform root, GameFlow flow)
        {
            var pause = Stretch("PausePanel", root);
            Img(pause, "Dim", null, new Color(0.03f, 0.02f, 0.06f, 0.6f)).raycastTarget = true;
            var box = Rect("Box", pause, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                           Vector2.zero, new Vector2(620f, 640f));
            Img(box, "Frame", SpriteAt("Frame.png"), Color.white, sliced: true);
            var title = Text(box, "Title", "PAUSED", 64, Gold);
            title.rectTransform.anchoredPosition = new Vector2(0f, 220f);
            var resume = MakeButton(box, "Resume", new Vector2(0f, 90f), new Vector2(420f, 84f), flow.Resume);
            MakeButton(box, "Restart Stage", new Vector2(0f, -10f), new Vector2(420f, 84f), flow.Restart);
            MakeButton(box, "Main Menu", new Vector2(0f, -110f), new Vector2(420f, 84f), flow.GoToMenu);
            MakeButton(box, "Quit Game", new Vector2(0f, -210f), new Vector2(420f, 84f), flow.Quit);
            flow.pausePanel = pause.gameObject;
            flow.firstPauseButton = resume.gameObject;
            pause.gameObject.SetActive(false);
        }

        public static void CopyIcon(string preview, string file)
        {
            var src = Path.Combine("..", "Docs", "img", "assets", preview);
            var dst = Path.Combine(UiDir, file);
            if (File.Exists(src))
            {
                File.Copy(src, dst, true);
                AssetDatabase.ImportAsset(dst, ImportAssetOptions.ForceUpdate);
            }
        }
    }
}
