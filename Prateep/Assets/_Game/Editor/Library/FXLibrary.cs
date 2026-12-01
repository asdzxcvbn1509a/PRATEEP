using UnityEditor;
using UnityEngine;
using static UnityEngine.ParticleSystem;

namespace Prateep.EditorTools
{
    /// <summary>
    /// Particle + sound prefabs. One-shot FX destroy themselves (stopAction = Destroy), so the class
    /// HitAndClone can spawn them repeatedly as event feedback. Ambient FX loop forever.
    /// </summary>
    public static class FXLibrary
    {
        public const string Dir = "Assets/_Game/Prefabs/FX";

        public static GameObject Get(string name) => AssetDatabase.LoadAssetAtPath<GameObject>($"{Dir}/{name}.prefab");

        static Material Mat(string n) => MaterialLibrary.Get(n);
        static AudioClip Sfx(string n) => AssetDatabase.LoadAssetAtPath<AudioClip>($"Assets/_Game/Audio/SFX/{n}.wav");
        static Color C(string hex) => MaterialLibrary.Hex(hex);

        [MenuItem("PRATEEP/Library/Build FX")]
        public static void Build()
        {
            OneShot("FX_Collect", "collect", "#FFE29A", "#FFB84A", count: 46, speed: (1.5f, 4.5f), size: (0.08f, 0.22f),
                    life: (0.6f, 1.3f), shape: ParticleSystemShapeType.Sphere, radius: 0.35f, gravity: -0.15f, sparkle: true);
            OneShot("FX_Gong", "gong", "#FFD27A", "#FFF2C8", count: 60, speed: (3f, 5f), size: (0.1f, 0.25f),
                    life: (0.6f, 1.0f), shape: ParticleSystemShapeType.Circle, radius: 0.6f, gravity: 0f, ringAxisZ: true);
            OneShot("FX_Click", "click", "#9FF5EA", "#FFFFFF", count: 18, speed: (1f, 2.5f), size: (0.06f, 0.14f),
                    life: (0.3f, 0.6f), shape: ParticleSystemShapeType.Hemisphere, radius: 0.3f, gravity: 0.3f);
            OneShot("FX_Splash", "splash", "#E8FBFF", "#9ED8E6", count: 40, speed: (2.5f, 5.5f), size: (0.08f, 0.2f),
                    life: (0.5f, 0.9f), shape: ParticleSystemShapeType.Cone, radius: 0.4f, gravity: 1.4f, angle: 25f);
            OneShot("FX_Respawn", "whoosh", "#FFE29A", "#9FF5EA", count: 36, speed: (0.5f, 1.8f), size: (0.1f, 0.25f),
                    life: (0.6f, 1.1f), shape: ParticleSystemShapeType.Sphere, radius: 0.6f, gravity: -0.4f, sparkle: true);
            OneShot("FX_Teleport", "teleport", "#C9A6FF", "#7FE8FF", count: 70, speed: (0.5f, 3.5f), size: (0.08f, 0.22f),
                    life: (0.6f, 1.4f), shape: ParticleSystemShapeType.Sphere, radius: 0.8f, gravity: -0.6f, sparkle: true);
            OneShot("FX_Checkpoint", "checkpoint", "#FFC890", "#FFE9B0", count: 30, speed: (0.6f, 2f), size: (0.1f, 0.22f),
                    life: (0.8f, 1.4f), shape: ParticleSystemShapeType.Hemisphere, radius: 0.4f, gravity: -0.3f);
            OneShot("FX_StageClear", "stage_clear", "#FFE29A", "#FFFFFF", count: 140, speed: (2f, 7f), size: (0.12f, 0.35f),
                    life: (1.0f, 2.2f), shape: ParticleSystemShapeType.Sphere, radius: 1.0f, gravity: -0.1f, sparkle: true);
            OneShot("FX_Door", "stone_door", "#D9CBB0", "#F4EBDA", count: 30, speed: (0.4f, 1.4f), size: (0.3f, 0.7f),
                    life: (1.0f, 1.8f), shape: ParticleSystemShapeType.Box, radius: 2f, gravity: -0.05f, soft: true);
            OneShot("FX_Wrong", "wrong", "#FF6A4A", "#FFB09A", count: 24, speed: (1f, 2.5f), size: (0.1f, 0.2f),
                    life: (0.4f, 0.7f), shape: ParticleSystemShapeType.Sphere, radius: 0.4f, gravity: 0.5f);
            OneShot("FX_Correct", "bell", "#FFE29A", "#FFFFFF", count: 26, speed: (1f, 2.2f), size: (0.08f, 0.18f),
                    life: (0.6f, 1.0f), shape: ParticleSystemShapeType.Sphere, radius: 0.4f, gravity: -0.3f, sparkle: true);
            OneShot("FX_Wind", "wind_gust", "#E8FBFF", "#FFFFFF", count: 16, speed: (3f, 6f), size: (0.06f, 0.14f),
                    life: (0.4f, 0.8f), shape: ParticleSystemShapeType.Circle, radius: 0.8f, gravity: -0.5f);
            OneShot("FX_BellToll", "bell_low", "#FFD27A", "#FFF2C8", count: 90, speed: (4f, 7f), size: (0.12f, 0.3f),
                    life: (0.8f, 1.4f), shape: ParticleSystemShapeType.Circle, radius: 1.2f, gravity: 0f);
            OneShot("FX_Magic", "teleport", "#7FE8FF", "#FFFFFF", count: 60, speed: (1f, 3f), size: (0.1f, 0.24f),
                    life: (0.6f, 1.2f), shape: ParticleSystemShapeType.Box, radius: 3f, gravity: -0.4f, sparkle: true);
            OneShot("FX_Fireball", "fireball", "#FF8A3D", "#FFD27A", count: 12, speed: (0.5f, 1.5f), size: (0.15f, 0.3f),
                    life: (0.4f, 0.8f), shape: ParticleSystemShapeType.Sphere, radius: 0.4f, gravity: -0.5f);

            Ambient("FX_Fireflies", "#E8FF9A", "#FFD27A", rate: 7f, life: (6f, 10f), speed: 0.25f, size: (0.05f, 0.12f),
                    box: new Vector3(36f, 4f, 36f), noise: 0.6f, gravity: 0f);
            Ambient("FX_GoldDust", "#FFE9B0", "#FFFFFF", rate: 10f, life: (5f, 8f), speed: 0.15f, size: (0.03f, 0.07f),
                    box: new Vector3(30f, 8f, 30f), noise: 0.3f, gravity: -0.01f);
            Ambient("FX_Petals", "#FFC2D8", "#FFFFFF", rate: 3f, life: (8f, 12f), speed: 0.4f, size: (0.12f, 0.2f),
                    box: new Vector3(40f, 2f, 40f), noise: 0.8f, gravity: 0.03f, soft: true);
            Ambient("FX_Stars", "#FFFFFF", "#BFD9FF", rate: 12f, life: (3f, 6f), speed: 0.05f, size: (0.08f, 0.22f),
                    box: new Vector3(60f, 20f, 60f), noise: 0.1f, gravity: 0f, sparkle: true);
            Ambient("FX_Embers", "#FFB060", "#FF6A2A", rate: 8f, life: (3f, 5f), speed: 0.6f, size: (0.04f, 0.09f),
                    box: new Vector3(30f, 1f, 30f), noise: 0.5f, gravity: -0.08f);
            var wind = Ambient("FX_WindColumn", "#E8FBFF", "#FFFFFF", rate: 22f, life: (0.8f, 1.2f), speed: 7f,
                               size: (0.04f, 0.08f), box: new Vector3(2.2f, 0.1f, 2.2f), noise: 0.2f, gravity: 0f,
                               stretch: true, coneUp: true);
            var orb = Ambient("FX_OrbTrail", "#FFE29A", "#FFFFFF", rate: 14f, life: (0.4f, 0.8f), speed: 0.1f,
                              size: (0.05f, 0.12f), box: new Vector3(0.4f, 0.4f, 0.4f), noise: 0.4f, gravity: -0.2f,
                              sparkle: true);
            AssetDatabase.SaveAssets();
            Debug.Log("[PRATEEP] FXLibrary built");
        }

        static GameObject OneShot(string name, string sfx, string c1, string c2, int count, (float, float) speed,
                                  (float, float) size, (float, float) life, ParticleSystemShapeType shape, float radius,
                                  float gravity, bool sparkle = false, bool soft = false, float angle = 0f,
                                  bool ringAxisZ = false)
        {
            var go = new GameObject(name);
            var ps = go.AddComponent<ParticleSystem>();
            var clip = Sfx(sfx);
            var main = ps.main;
            main.loop = false;
            main.playOnAwake = true;
            main.duration = Mathf.Max(life.Item2 + 0.2f, clip != null ? clip.length + 0.1f : 1f);
            main.startLifetime = new MinMaxCurve(life.Item1, life.Item2);
            main.startSpeed = new MinMaxCurve(speed.Item1, speed.Item2);
            main.startSize = new MinMaxCurve(size.Item1, size.Item2);
            main.startColor = new MinMaxGradient(C(c1), C(c2));
            main.gravityModifier = gravity;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.stopAction = ParticleSystemStopAction.Destroy;
            main.maxParticles = Mathf.Max(64, count * 2);
            var em = ps.emission;
            em.rateOverTime = 0f;
            em.SetBursts(new[] { new Burst(0f, (short)count) });
            var sh = ps.shape;
            sh.shapeType = shape;
            sh.radius = radius;
            sh.angle = angle;
            if (shape == ParticleSystemShapeType.Box)
                sh.scale = new Vector3(radius * 2f, 0.5f, radius * 2f);
            if (ringAxisZ)
                sh.rotation = new Vector3(0f, 0f, 0f);
            else if (shape == ParticleSystemShapeType.Circle)
                sh.rotation = new Vector3(90f, 0f, 0f);
            if (shape == ParticleSystemShapeType.Cone || shape == ParticleSystemShapeType.Hemisphere)
                sh.rotation = new Vector3(-90f, 0f, 0f);
            FadeOut(ps);
            var sz = ps.sizeOverLifetime;
            sz.enabled = true;
            sz.size = new MinMaxCurve(1f, AnimationCurve.EaseInOut(0f, 1f, 1f, 0.15f));
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = Mat(sparkle ? "FX_Sparkle_Additive" : soft ? "FX_Soft_Alpha" : "FX_Glow_Additive");
            if (clip != null)
            {
                var a = go.AddComponent<AudioSource>();
                a.clip = clip;
                a.playOnAwake = true;
                a.spatialBlend = 0.55f;
                a.minDistance = 6f;
                a.maxDistance = 80f;
                a.volume = 0.9f;
                a.dopplerLevel = 0f;
            }
            return Save(go);
        }

        static GameObject Ambient(string name, string c1, string c2, float rate, (float, float) life, float speed,
                                  (float, float) size, Vector3 box, float noise, float gravity, bool sparkle = false,
                                  bool soft = false, bool stretch = false, bool coneUp = false)
        {
            var go = new GameObject(name);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true;
            main.prewarm = true;
            main.playOnAwake = true;
            main.duration = 5f;
            main.startLifetime = new MinMaxCurve(life.Item1, life.Item2);
            main.startSpeed = new MinMaxCurve(speed * 0.5f, speed);
            main.startSize = new MinMaxCurve(size.Item1, size.Item2);
            main.startColor = new MinMaxGradient(C(c1), C(c2));
            main.gravityModifier = gravity;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = 600;
            var em = ps.emission;
            em.rateOverTime = rate;
            var sh = ps.shape;
            sh.shapeType = ParticleSystemShapeType.Box;
            sh.scale = box;
            if (coneUp)
                sh.rotation = new Vector3(-90f, 0f, 0f);
            var n = ps.noise;
            n.enabled = noise > 0f;
            n.strength = noise;
            n.frequency = 0.35f;
            n.scrollSpeed = 0.2f;
            FadeInOut(ps);
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = Mat(sparkle ? "FX_Sparkle_Additive" : soft ? "FX_Soft_Alpha" : "FX_Glow_Additive");
            if (stretch)
            {
                r.renderMode = ParticleSystemRenderMode.Stretch;
                r.velocityScale = 0.12f;
                r.lengthScale = 2f;
            }
            return Save(go);
        }

        static void FadeOut(ParticleSystem ps)
        {
            var col = ps.colorOverLifetime;
            col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                      new[] { new GradientAlphaKey(1f, 0f), new GradientAlphaKey(0.9f, 0.5f), new GradientAlphaKey(0f, 1f) });
            col.color = new MinMaxGradient(g);
        }

        static void FadeInOut(ParticleSystem ps)
        {
            var col = ps.colorOverLifetime;
            col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                      new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.2f), new GradientAlphaKey(1f, 0.7f),
                              new GradientAlphaKey(0f, 1f) });
            col.color = new MinMaxGradient(g);
        }

        static GameObject Save(GameObject go)
        {
            var path = $"{Dir}/{go.name}.prefab";
            var prefab = PrefabUtility.SaveAsPrefabAsset(go, path);
            Object.DestroyImmediate(go);
            return prefab;
        }
    }
}
