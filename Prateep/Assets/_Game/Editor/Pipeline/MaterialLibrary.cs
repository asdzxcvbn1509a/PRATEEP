using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Rendering.Universal.ShaderGUI;
using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>
    /// Builds the URP material library from palette.json (shared with the Blender scripts) plus
    /// derived materials (stage water, skies, glows). Blender material slots are remapped to these
    /// by name in ModelPipeline.
    /// </summary>
    public static class MaterialLibrary
    {
        public const string Dir = "Assets/_Game/Art/Materials";
        public const string TexDir = "Assets/_Game/Art/Textures";
        const string PalettePath = Dir + "/palette.json";

        [Serializable]
        class Entry
        {
            public string name = "";
            public string color = "#FF00FF";
            public string emit = "";
            public string texture = "";
            public float metal = 0f;
            public float smooth = 0.3f;
            public float emitStrength = 1f;
            public float alpha = 1f;
            public float tiling = 1f;
            public bool flipU;   // mirror the texture horizontally (a face whose UVs read right-to-left)
        }

        [Serializable]
        class Palette
        {
            public Entry[] materials;
        }

        static Shader Lit => Shader.Find("Universal Render Pipeline/Lit");
        static Shader Scrolling => Shader.Find("Prateep/ScrollingSurface");
        static Shader SkyShader => Shader.Find("Prateep/GradientSky");
        static Shader HoloShader => Shader.Find("Prateep/Hologram");
        static Shader ParticlesUnlit => Shader.Find("Universal Render Pipeline/Particles/Unlit");

        public static Material Get(string name) => AssetDatabase.LoadAssetAtPath<Material>($"{Dir}/{name}.mat");

        public static Color Hex(string hex)
        {
            ColorUtility.TryParseHtmlString(hex, out var c);
            return c;
        }

        [MenuItem("PRATEEP/Pipeline/Build Material Library")]
        public static void Build()
        {
            var palette = JsonUtility.FromJson<Palette>(File.ReadAllText(PalettePath));
            foreach (var e in palette.materials)
            {
                if (e.name == "Water")
                    continue; // built below with the scrolling shader
                var m = GetOrCreate(e.name, Lit);
                SetupLit(m, Hex(e.color), e.metal, e.smooth, e.alpha,
                         string.IsNullOrEmpty(e.emit) ? (Color?)null : Hex(e.emit) * e.emitStrength);
                if (!string.IsNullOrEmpty(e.texture))
                {
                    var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(e.texture);
                    m.SetTexture("_BaseMap", tex);
                    m.SetTextureScale("_BaseMap", new Vector2(e.flipU ? -e.tiling : e.tiling, e.tiling));
                    m.SetTextureOffset("_BaseMap", new Vector2(e.flipU ? 1f : 0f, 0f));
                }
                Finish(m);
            }
            BuildDerived();
            AssetDatabase.SaveAssets();
            Debug.Log($"[PRATEEP] MaterialLibrary: {palette.materials.Length} palette materials + derived");
        }

        static Material GetOrCreate(string name, Shader shader)
        {
            var m = Get(name);
            if (m == null)
            {
                m = new Material(shader) { name = name };
                AssetDatabase.CreateAsset(m, $"{Dir}/{name}.mat");
            }
            else if (m.shader != shader)
            {
                m.shader = shader;
            }
            return m;
        }

        public static void SetupLit(Material m, Color baseColor, float metal, float smooth, float alpha, Color? emission)
        {
            baseColor.a = alpha;
            m.SetColor("_BaseColor", baseColor);
            m.SetFloat("_Metallic", metal);
            m.SetFloat("_Smoothness", smooth);
            m.SetFloat("_Surface", alpha < 1f ? 1f : 0f);
            m.SetFloat("_Blend", 0f);
            m.SetFloat("_ReceiveShadows", 1f);
            if (emission.HasValue)
            {
                m.SetColor("_EmissionColor", emission.Value);
                m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
            }
            else
            {
                m.SetColor("_EmissionColor", Color.black);
                m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.EmissiveIsBlack;
            }
        }

        static void Finish(Material m)
        {
            if (m.shader == Lit)
                BaseShaderGUI.SetMaterialKeywords(m, LitGUI.SetMaterialKeywords);
            EditorUtility.SetDirty(m);
        }

        static Texture2D Tex(string file) => AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/{file}");

        // ------------------------------------------------------------------ derived materials
        static void BuildDerived()
        {
            var waterTex = Tex("Water.png");
            Water("Water", "#5FB3BF", "#D9F0F7", waterTex);
            Water("Water_Dawn", "#7CC3C9", "#FFE3D2", waterTex);
            Water("Water_Dusk", "#3A8C96", "#F2A07A", waterTex);
            Water("Water_Night", "#1E3A6E", "#6F7FD6", waterTex);

            var lava = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Downloads/Session3/Textures/Lava.png");
            var fire = GetOrCreate("NagaFire", Scrolling);
            fire.SetTexture("_MainTex", lava);
            fire.SetTexture("_DetailTex", lava);
            fire.SetColor("_Color", Hex("#FF8A3D"));
            fire.SetColor("_EmissionColor", Hex("#FF5A1F") * 3.2f);
            fire.SetFloat("_EmissionFromTex", 0.85f);
            fire.SetFloat("_WaveAmp", 0f);
            fire.SetFloat("_Smoothness", 0.2f);
            fire.SetColor("_FresnelColor", Hex("#FFD27A") * 1.5f);
            Finish(fire);

            Jewel("Jewel_Blue", "#2F6BFF", "#2F7BFF");
            Jewel("Jewel_Green", "#22B54A", "#2FD45A");
            Jewel("Jewel_Pink", "#F23F87", "#FF4F93");
            Jewel("Flame_Sacred", "#FFE0A0", "#FFB030");

            SealHolo("Seal_Blue", "#2F6BFF");
            SealHolo("Seal_Green", "#22B54A");
            SealHolo("Seal_Pink", "#F23F87");
            Holo("Portal_Violet", "#A070FF", 2.4f);
            var beam = Holo("Beam_Gold", "#FFC45C", 1.4f);
            beam.SetFloat("_FadeV", 1f);
            beam.SetFloat("_FresnelPower", 1.2f);
            var arrow = Holo("ArrowGlow", "#7FF0E0", 1.1f);
            arrow.SetTexture("_MainTex", AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Downloads/Session3/Textures/Arrow_White.png"));
            arrow.SetFloat("_Base", 0f);
            arrow.SetFloat("_PatternGain", 1f);
            arrow.SetFloat("_FresnelBoost", 0f);
            arrow.SetFloat("_Pulse", 0.25f);
            var path = Holo("PathGlow", "#7FE8FF", 1.6f, scan: 2.5f);
            path.SetFloat("_Base", 0.35f);
            // the Path of Faith's turn squares, lit all the time: the same hologram at a third of the brightness, breathing
            var turns = Holo("PathGlow_Faint", "#7FE8FF", 0.55f, scan: 2.5f);
            turns.SetFloat("_Base", 0.3f);
            turns.SetFloat("_Pulse", 0.35f);
            var wind = Holo("Wind_Column", "#CFF7FF", 0.6f, scan: 1.2f);
            wind.SetFloat("_ScanSpeed", 2.5f);
            wind.SetFloat("_FadeV", 1f);

            Sky("Sky_Dawn", "#8EC5E8", "#FFD3B5", "#E8C8C0", "#FFE6C4", 2.5f, sun: new Vector3(0.35f, 0.16f, 0.92f));
            Sky("Sky_Dusk", "#3B2A66", "#F48A4C", "#7A3B4F", "#FFB070", 3.2f, sun: new Vector3(-0.55f, 0.06f, 0.83f));
            Sky("Sky_Night", "#0B1030", "#3A2E7A", "#141A3D", "#000000", 0f, sun: new Vector3(0, -1, 0),
                moon: new Vector3(-0.35f, 0.55f, 0.76f), stars: 0.85f);
            Sky("Sky_Sunrise", "#7FB8E8", "#FFC98A", "#F0C8A8", "#FFE0A8", 3.5f, sun: new Vector3(0f, 0.12f, 0.99f));
            Sky("Sky_Menu", "#1F1A4A", "#C8617A", "#3A2440", "#FF9A6A", 1.6f, sun: new Vector3(0.2f, 0.03f, 0.98f),
                stars: 0.35f);

            foreach (var (n, hex) in new[] { ("Red", "#E0483A"), ("Gold", "#F2B23A"), ("Blue", "#3F6FE0") })
            {
                var off = GetOrCreate($"Lantern_{n}_Off", Lit);
                SetupLit(off, Hex(hex) * 0.55f, 0f, 0.3f, 1f, Hex(hex) * 0.08f);
                Finish(off);
                var on = GetOrCreate($"Lantern_{n}_On", Lit);
                SetupLit(on, Hex(hex), 0f, 0.3f, 1f, Hex(hex) * 2.4f);
                Finish(on);
            }

            var spriteTex = Tex("Glow.png");
            Particle("FX_Glow_Additive", spriteTex, additive: true);
            Particle("FX_Sparkle_Additive", Tex("Sparkle.png") ?? spriteTex, additive: true);
            Particle("FX_Soft_Alpha", spriteTex, additive: false);
        }

        static void Water(string name, string tint, string fresnel, Texture2D tex)
        {
            var m = GetOrCreate(name, Scrolling);
            if (tex != null)
            {
                m.SetTexture("_MainTex", tex);
                m.SetTexture("_DetailTex", tex);
            }
            m.SetColor("_Color", Hex(tint));
            m.SetColor("_FresnelColor", Hex(fresnel) * 0.55f);
            m.SetFloat("_FresnelPower", 3.5f);
            m.SetFloat("_Smoothness", 0.88f);
            m.SetFloat("_DetailStrength", 0.38f);
            m.SetFloat("_WaveAmp", 0.05f);
            m.SetColor("_EmissionColor", Color.black);
            Finish(m);
        }

        static void Jewel(string name, string baseHex, string emitHex)
        {
            var m = GetOrCreate(name, Lit);
            SetupLit(m, Hex(baseHex), 0.2f, 0.92f, 1f, Hex(emitHex) * 1.25f);
            Finish(m);
        }

        /// <summary>Seal membrane: tinted, alpha-blended (reads on bright dawn backgrounds).</summary>
        static void SealHolo(string name, string hex)
        {
            var m = GetOrCreate(name, Lit);
            SetupLit(m, Hex(hex), 0f, 0.9f, 0.5f, Hex(hex) * 0.35f);
            Finish(m);
        }

        static Material Holo(string name, string hex, float intensity, float scan = 0f)
        {
            var m = GetOrCreate(name, HoloShader);
            m.SetColor("_Color", Hex(hex) * intensity);
            m.SetFloat("_ScanDensity", scan);
            m.SetFloat("_FresnelPower", 2f);
            m.SetFloat("_FadeV", 0f);
            Finish(m);
            return m;
        }

        public static Material Sky(string name, string top, string horizon, string bottom, string sunHex, float sunIntensity,
                                   Vector3 sun, Vector3? moon = null, float stars = 0f)
        {
            var m = GetOrCreate(name, SkyShader);
            m.SetColor("_TopColor", Hex(top));
            m.SetColor("_HorizonColor", Hex(horizon));
            m.SetColor("_BottomColor", Hex(bottom));
            m.SetVector("_SunDir", sun.normalized);
            m.SetColor("_SunColor", Hex(sunHex) * sunIntensity);
            if (moon.HasValue)
            {
                m.SetVector("_MoonDir", moon.Value.normalized);
                m.SetColor("_MoonColor", Hex("#F4F1FF") * 3f);
                m.SetFloat("_MoonSize", 0.03f);
            }
            else
            {
                m.SetColor("_MoonColor", Color.black);
            }
            m.SetFloat("_StarDensity", stars);
            Finish(m);
            return m;
        }

        static void Particle(string name, Texture2D tex, bool additive)
        {
            var m = GetOrCreate(name, ParticlesUnlit);
            if (tex != null) m.SetTexture("_BaseMap", tex);
            m.SetColor("_BaseColor", Color.white);
            m.SetFloat("_Surface", 1f);
            m.SetFloat("_Blend", additive ? 2f : 0f); // 2 = Additive, 0 = Alpha
            m.SetFloat("_ColorMode", 0f);
            ParticleGUI.SetMaterialKeywords(m);
            BaseShaderGUI.SetMaterialKeywords(m);
            EditorUtility.SetDirty(m);
        }
    }
}
