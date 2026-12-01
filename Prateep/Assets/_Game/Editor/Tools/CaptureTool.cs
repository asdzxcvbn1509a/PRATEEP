using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Prateep.EditorTools
{
    /// <summary>Renders review/documentation screenshots of scenes in batch mode (URP render requests).</summary>
    public static class CaptureTool
    {
        public const string OutDir = "../Docs/img/captures";

        public struct View
        {
            public string name;
            public Vector3 pos, target;
            public float fov;
            public float ortho; // > 0 = orthographic top-down with this half-height
            public bool ui;     // render the screen-space UI too (HUD / menu)
            public View(string n, Vector3 p, Vector3 t, float f = 50f, float o = 0f, bool withUI = false)
            { name = n; pos = p; target = t; fov = f; ortho = o; ui = withUI; }
        }

        public static void Capture(string sceneName, View[] views, int w = 1600, int h = 900)
        {
            EditorSceneManager.OpenScene($"{StageBuilder.SceneDir}/{sceneName}.unity", OpenSceneMode.Single);
            ShaderUtil.allowAsyncCompilation = false;
            Directory.CreateDirectory(OutDir);
            // make the still look like play: watchers face the orb, particles have been running
            var player = GameObject.Find("Player");
            foreach (var look in Object.FindObjectsByType<LookAtTarget>(FindObjectsInactive.Exclude))
                if (look.target != null)
                    look.transform.rotation = Quaternion.LookRotation(look.target.position - look.transform.position);
            foreach (var ps in Object.FindObjectsByType<ParticleSystem>(FindObjectsInactive.Exclude))
                ps.Simulate(6f, true, true);
            foreach (var cam in Object.FindObjectsByType<Camera>(FindObjectsInactive.Include))
                cam.enabled = false;

            var go = new GameObject("CaptureCam");
            var c = go.AddComponent<Camera>();
            var data = go.AddComponent<UniversalAdditionalCameraData>();
            data.renderPostProcessing = true;
            data.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
            data.antialiasingQuality = AntialiasingQuality.High;
            c.cullingMask = ~((1 << ProjectSetup.LogicLayer) | (1 << ProjectSetup.MapOnlyLayer));
            c.farClipPlane = 800f;
            // overlay canvases are drawn into the capture camera when a view asks for UI; the black start-up fader
            // and the stage title card (both fade away in play) are hidden
            var overlays = Object.FindObjectsByType<Canvas>(FindObjectsInactive.Exclude)
                .Where(cv => cv.isRootCanvas && cv.renderMode == RenderMode.ScreenSpaceOverlay).ToList();
            foreach (var n in new[] { "Fader", "TitleCard" })
            {
                var g = GameObject.Find(n);
                if (g != null) g.SetActive(false);
            }
            foreach (var v in views)
            {
                foreach (var cv in overlays)
                {
                    cv.renderMode = v.ui ? RenderMode.ScreenSpaceCamera : RenderMode.ScreenSpaceOverlay;
                    cv.worldCamera = v.ui ? c : null;
                    cv.planeDistance = 1f;
                    cv.enabled = v.ui;
                }
                c.transform.position = v.pos;
                c.transform.rotation = Quaternion.LookRotation(v.target - v.pos, Mathf.Abs((v.target - v.pos).normalized.y) > 0.99f ? Vector3.forward : Vector3.up);
                c.orthographic = v.ortho > 0f;
                c.orthographicSize = v.ortho;
                c.fieldOfView = v.fov;
                bool fog = RenderSettings.fog;
                var hidden = new System.Collections.Generic.List<GameObject>();
                if (v.ortho > 0f)
                {
                    c.cullingMask |= 1 << ProjectSetup.MapOnlyLayer;
                    RenderSettings.fog = false;
                    foreach (var r in Object.FindObjectsByType<Renderer>(FindObjectsInactive.Exclude))
                        if (r.gameObject.name.StartsWith("Cloud") || (r.transform.parent != null && r.transform.parent.name.StartsWith("Cloud")))
                        { hidden.Add(r.gameObject); r.gameObject.SetActive(false); }
                }
                Render(c, $"{OutDir}/{sceneName}_{v.name}.png", w, h);
                RenderSettings.fog = fog;
                foreach (var g in hidden) g.SetActive(true);
                c.cullingMask &= ~(1 << ProjectSetup.MapOnlyLayer);
            }
            Object.DestroyImmediate(go);
            Debug.Log($"[PRATEEP] Captured {views.Length} views of {sceneName}");
        }

        static void Render(Camera cam, string path, int w, int h)
        {
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            rt.antiAliasing = 1;
            var req = new RenderPipeline.StandardRequest { destination = rt };
            cam.targetTexture = rt; // camera pixel size = capture size, so screen-space-camera UI lays out right
            Canvas.ForceUpdateCanvases();
            for (int i = 0; i < 2; i++) // second pass after shader warm-up
            {
                if (RenderPipeline.SupportsRenderRequest(cam, req))
                    RenderPipeline.SubmitRenderRequest(cam, req);
                else
                {
                    cam.Render();
                }
            }
            cam.targetTexture = null;
            var prev = RenderTexture.active;
            RenderTexture.active = rt;
            var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            tex.Apply();
            RenderTexture.active = prev;
            File.WriteAllBytes(path, tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
            rt.Release();
        }

        public static void Stage1()
        {
            Capture(SceneNames.Stage1, new[]
            {
                new View("00_hud", new Vector3(0f, 7.8f, -13f), new Vector3(0f, 0.5f, 6f), 50f, 0f, true),
                new View("01_start", new Vector3(0f, 7.8f, -13f), new Vector3(0f, 0.5f, 6f)),
                new View("02_establishing", new Vector3(16f, 20f, -22f), new Vector3(0f, 0f, 38f), 55f),
                new View("03_pads_gong", new Vector3(0f, 8.5f, 25f), new Vector3(0f, 0f, 40f)),
                new View("04_garden", new Vector3(0f, 15f, 50f), new Vector3(0f, 0f, 67f)),
                new View("05_gate_altar", new Vector3(0f, 8.5f, 66f), new Vector3(0f, 2f, 84f)),
                new View("map", new Vector3(0f, 150f, 46f), new Vector3(0f, 0f, 46.01f), 50f, 54f),
            });
        }
    

        public static void Stage2()
        {
            Capture(SceneNames.Stage2, new[]
            {
                new View("00_hud", new Vector3(4f, 10.5f, -17f), new Vector3(0f, 1f, 6f), 50f, 0f, true),
                new View("01_start", new Vector3(4f, 10.5f, -17f), new Vector3(0f, 1f, 6f)),
                new View("02_wind_cliff", new Vector3(0f, 9f, 6f), new Vector3(0f, 4f, 22f)),
                new View("03_floodgate", new Vector3(0f, 21f, 25f), new Vector3(0f, 7f, 38f)),
                new View("04_fireballs", new Vector3(3.5f, 9f, 60f), new Vector3(3.5f, 1f, 78f)),
                new View("05_barge", new Vector3(0f, 8f, 96f), new Vector3(7f, 0f, 110f)),
                new View("06_drawbridge", new Vector3(4.9f, 8f, 118f), new Vector3(7f, 3f, 140f)),
                new View("map", new Vector3(4f, 200f, 78f), new Vector3(4f, 0f, 78.01f), 50f, 84f),
            });
        }
    

        public static void Stage3()
        {
            Capture(SceneNames.Stage3, new[]
            {
                new View("00_hud", new Vector3(0f, 9f, -13f), new Vector3(0f, 1f, 10f), 50f, 0f, true),
                new View("01_arrival", new Vector3(0f, 9f, -13f), new Vector3(0f, 1f, 10f)),
                new View("02_hub_tower", new Vector3(4f, 13f, 8f), new Vector3(-4f, 3f, 32f)),
                new View("03_kala", new Vector3(-9f, 7f, -6f), new Vector3(-17f, 1.5f, 6f)),
                new View("04_faith", new Vector3(-30f, 16f, 8f), new Vector3(-35f, 0f, 26f)),
                new View("05_lanterns", new Vector3(26f, 8f, 12f), new Vector3(26f, 1.5f, 26f)),
                new View("06_temple", new Vector3(0f, 9f, 26f), new Vector3(0f, 4f, 50f)),
                new View("07_summit", new Vector3(0f, 10f, 54f), new Vector3(0f, 6f, 76f)),
                new View("map", new Vector3(-8f, 220f, 30f), new Vector3(-8f, 0f, 30.01f), 50f, 58f),
            });
        }
    

        // ------------------------------------------------------------------------------ GDD level maps
        public const string DocDir = "../Docs/img/maps";

        public struct Pin
        {
            public string label, kind; // kind: beat | gem-blue | gem-green | gem-pink | switch
            public Vector3 pos;
            public Pin(string l, Vector3 p, string k = "beat") { label = l; pos = p; kind = k; }
        }

        /// <summary>
        /// Isometric orthographic overview for the GDD (fog off, clouds hidden). Writes the PNG and a JSON with the
        /// pixel position of every pin; Tools/annotate_maps.py draws the numbered beat badges from it.
        /// </summary>
        public static void DocMap(string sceneName, Vector3 center, float yaw, float pitch, float halfHeight, Pin[] pins,
                                  string[] reveal = null, int w = 2000, int h = 1125)
        {
            EditorSceneManager.OpenScene($"{StageBuilder.SceneDir}/{sceneName}.unity", OpenSceneMode.Single);
            ShaderUtil.allowAsyncCompilation = false;
            Directory.CreateDirectory(DocDir);
            foreach (var look in Object.FindObjectsByType<LookAtTarget>(FindObjectsInactive.Exclude))
                if (look.target != null)
                    look.transform.rotation = Quaternion.LookRotation(look.target.position - look.transform.position);
            foreach (var ps in Object.FindObjectsByType<ParticleSystem>(FindObjectsInactive.Exclude))
                ps.Simulate(6f, true, true);
            foreach (var cam in Object.FindObjectsByType<Camera>(FindObjectsInactive.Include))
                cam.enabled = false;
            foreach (var r in Object.FindObjectsByType<Renderer>(FindObjectsInactive.Exclude))
                if (r.gameObject.name.StartsWith("Cloud") || (r.transform.parent != null && r.transform.parent.name.StartsWith("Cloud")))
                    r.gameObject.SetActive(false);
            if (reveal != null) // e.g. the hidden path of faith, drawn solid on the designer's map
                foreach (var t in Object.FindObjectsByType<Transform>(FindObjectsInactive.Include))
                    if (System.Array.IndexOf(reveal, t.name) >= 0)
                    {
                        t.gameObject.SetActive(true);
                        foreach (var r in t.GetComponentsInChildren<Renderer>(true))
                            r.sharedMaterials = Enumerable.Repeat(MaterialLibrary.Get("Glow_Teal"), r.sharedMaterials.Length).ToArray();
                    }
            RenderSettings.fog = false;

            var go = new GameObject("DocMapCam");
            var c = go.AddComponent<Camera>();
            var data = go.AddComponent<UniversalAdditionalCameraData>();
            data.renderPostProcessing = true;
            data.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
            data.antialiasingQuality = AntialiasingQuality.High;
            c.cullingMask = ~((1 << ProjectSetup.LogicLayer) | (1 << ProjectSetup.MapOnlyLayer));
            c.orthographic = true;
            c.orthographicSize = halfHeight;
            c.aspect = (float)w / h;
            c.transform.rotation = Quaternion.Euler(pitch, yaw, 0f);
            c.transform.position = center - c.transform.forward * 400f;
            c.nearClipPlane = 1f;
            c.farClipPlane = 1200f;
            Render(c, $"{DocDir}/{sceneName}_docmap.png", w, h);

            var inv = System.Globalization.CultureInfo.InvariantCulture;
            var sb = new System.Text.StringBuilder();
            sb.Append("{\"w\":").Append(w).Append(",\"h\":").Append(h).Append(",\"pins\":[");
            for (int i = 0; i < pins.Length; i++)
            {
                var v = c.WorldToViewportPoint(pins[i].pos);
                sb.Append(i > 0 ? "," : "").Append("{\"label\":\"").Append(pins[i].label).Append("\",\"kind\":\"").Append(pins[i].kind)
                  .Append("\",\"x\":").Append((v.x * w).ToString("F1", inv))
                  .Append(",\"y\":").Append(((1f - v.y) * h).ToString("F1", inv)).Append("}");
            }
            sb.Append("]}");
            File.WriteAllText($"{DocDir}/{sceneName}_docmap.json", sb.ToString());
            Object.DestroyImmediate(go);
            Debug.Log($"[PRATEEP] Doc map of {sceneName}");
        }

        public static void DocMaps()
        {
            DocMap(SceneNames.Stage1, new Vector3(0f, 2f, 47f), -60f, 45f, 31f, new[]
            {
                new Pin("1", new Vector3(0f, 0.5f, 2f)), new Pin("2", new Vector3(0f, 0.5f, 14.8f)),
                new Pin("3", new Vector3(0f, 0.5f, 28.2f)), new Pin("4", new Vector3(-1.3f, 0.5f, 41.2f)),
                new Pin("5", new Vector3(0f, 0.5f, 63f)), new Pin("6", new Vector3(0f, 0.5f, 77.4f)),
                new Pin("7", new Vector3(0f, 0.5f, 86.2f)),
                new Pin("b", new Vector3(3.5f, 0.5f, 59.5f), "gem-blue"), new Pin("g", new Vector3(8f, 2.1f, 65.8f), "gem-green"),
                new Pin("p", new Vector3(-9.5f, 0.5f, 73.5f), "gem-pink"), new Pin("s", new Vector3(-4.2f, 0.5f, 63.2f), "switch"),
            });
            DocMap(SceneNames.Stage2, new Vector3(3f, 3f, 77f), -60f, 45f, 45f, new[]
            {
                new Pin("1", new Vector3(0f, 0.5f, 1f)), new Pin("2", new Vector3(0f, 2.5f, 18.4f)),
                new Pin("3", new Vector3(-4f, 7.5f, 34f)), new Pin("4", new Vector3(3.5f, 1.9f, 75f)),
                new Pin("5", new Vector3(8.2f, 0.7f, 112f)), new Pin("6", new Vector3(2.4f, 0.7f, 131.4f)),
                new Pin("7", new Vector3(7f, 0.7f, 149.4f)),
            });
            DocMap(SceneNames.Stage3, new Vector3(-8f, 0f, 36f), -15f, 55f, 42f, new[]
            {
                new Pin("1", new Vector3(0f, 0.5f, 0f)), new Pin("2", new Vector3(-7.5f, 0.5f, 30f)),
                new Pin("3", new Vector3(-35f, 0.5f, 26f)), new Pin("4", new Vector3(26f, 0.5f, 24f)),
                new Pin("5", new Vector3(-14f, 0.5f, 6f)), new Pin("6a", new Vector3(-29f, 0.3f, 8.3f)),
                new Pin("6b", new Vector3(-48f, 0.3f, 22.8f)), new Pin("6c", new Vector3(28.6f, 0.3f, 18f)),
                new Pin("7", new Vector3(0f, 0.5f, 39.5f)), new Pin("8", new Vector3(0f, 4.5f, 69f)),
            }, new[] { "PathGlow" });
        }

        public static void Extras()
        {
            Capture(SceneNames.Menu, new[]
            {
                // the menu camera's own pose (rig at rest): local (0, 4.6, -18), Euler(8, -14, 0)
                new View("01_menu", new Vector3(0f, 4.6f, -18f), new Vector3(-2.4f, 3.21f, -8.39f), 45f, 0f, true),
                new View("02_scene", new Vector3(0f, 4.6f, -18f), new Vector3(-2.4f, 3.21f, -8.39f), 45f),
            });
            Capture(SceneNames.Gallery, new[]
            {
                new View("01_gallery", new Vector3(0f, 6f, -8f), new Vector3(0f, 1.5f, 14f), 55f, 0f, true),
                new View("02_overview", new Vector3(0f, 22f, -14f), new Vector3(0f, 0f, 36f), 55f),
            });
            Capture(SceneNames.Ending, new[]
            {
                new View("01_ending", new Vector3(0f, 6f, -6f), new Vector3(0f, 10f, 40f), 50f, 0f, true),
                new View("02_scene", new Vector3(0f, 6f, -6f), new Vector3(0f, 10f, 40f), 50f),
            });
        }
    }
}
