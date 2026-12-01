using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>
    /// Legacy AnimationClips (the clip type the class HitAndPlayAnimation drives through the legacy
    /// Animation component). Rotations are baked into sampled quaternion curves, like the class Spin.anim.
    /// Positions animate local space, so animated objects sit under a parent pivot.
    /// </summary>
    public static class AnimationLibrary
    {
        public const string Dir = "Assets/_Game/Animations";

        public static AnimationClip Get(string name) => AssetDatabase.LoadAssetAtPath<AnimationClip>($"{Dir}/{name}.anim");

        public static AnimationClip ClassSpin =>
            AssetDatabase.LoadAssetAtPath<AnimationClip>("Assets/Animation/Spin.anim");

        [MenuItem("PRATEEP/Library/Build Animations")]
        public static void Build()
        {
            // Stage 1: wooden bridge rises out of the pond (latched open)
            Save("Bridge_Rise", WrapMode.ClampForever, c =>
                Pos(c, "", 'y', Ease(0f, -3.2f, 2.0f, 0f), new Keyframe(2.3f, 0.1f), new Keyframe(2.6f, 0f)));
            // gong disc swing after being struck
            Save("Gong_Swing", WrapMode.Once, c =>
                Rot(c, "", t => new Vector3(Damped(t, 14f, 2.6f, 1.6f), 0f, 0f), 2.6f));
            // Stage 2: floodgate panel slides up / drops back (held while the stone is on the plate)
            Save("Floodgate_Open", WrapMode.ClampForever, c => Pos(c, "", 'y', Ease(0f, 0f, 1.4f, 3.5f)));
            Save("Floodgate_Close", WrapMode.ClampForever, c => Pos(c, "", 'y', Ease(0f, 3.5f, 0.9f, 0f)));
            // royal barge ferry: wait, cross 18 m along +Z, wait, return (loops forever)
            Save("Barge_Ferry", WrapMode.Loop, c => Pos(c, "", 'z',
                K(0f, 0f), K(5f, 0f), K(12.5f, 18f), K(17.5f, 18f), K(25f, 0f)));
            // Stage 3: temple doors swing open (one clip drives both leaves by child path)
            Save("TempleDoors_Open", WrapMode.ClampForever, c =>
            {
                Rot(c, "TempleDoor_L", t => new Vector3(0f, -105f * Smooth(t / 2.4f), 0f), 2.4f);
                Rot(c, "TempleDoor_R", t => new Vector3(0f, 105f * Smooth(t / 2.4f), 0f), 2.4f);
            });
            // Naga fireball: glows under the surface, then shoots up (relative to its emitter)
            Save("NagaFireball_Rise", WrapMode.Once, c =>
            {
                Pos(c, "", 'y', K(0f, -1.4f), K(0.7f, -1.0f), K(1.0f, 0.4f), K(2.6f, 11f));
                Scale(c, "", K(0f, 0.3f), K(0.7f, 0.65f), K(1.0f, 1.0f), K(2.6f, 0.8f));
            });
            // Yi Peng sky lantern rising with a lazy sway
            Save("KhomLoi_Rise", WrapMode.Once, c =>
            {
                var ys = new List<Keyframe>();
                var xs = new List<Keyframe>();
                for (int i = 0; i <= 26; i++)
                {
                    float t = i;
                    ys.Add(K(t, 0.9f * t + 0.012f * t * t));
                    xs.Add(K(t, 0.7f * Mathf.Sin(t * 0.45f)));
                }
                Pos(c, "", 'y', ys.ToArray());
                Pos(c, "", 'x', xs.ToArray());
            });
            // decorative loops
            Save("Bob_Gentle", WrapMode.Loop, c => Pos(c, "", 'y', K(0f, 0f), K(1.6f, 0.16f), K(3.2f, 0f)));
            Save("Bob_Water", WrapMode.Loop, c => Pos(c, "", 'y', K(0f, 0f), K(2.2f, 0.06f), K(4.4f, 0f)));
            foreach (var (suffix, secs, span) in new[] { ("A", 46f, 40f), ("B", 58f, 44f), ("C", 52f, 42f) })
                Save("Krathong_Drift_" + suffix, WrapMode.Loop, c =>
                {
                    Pos(c, "", 'x', K(0f, -span), K(secs, span));
                    Pos(c, "", 'y', K(0f, 0f), K(secs * 0.5f, 0.06f), K(secs, 0f));
                });
            // Stage 2: the naga drawbridge swings down from upright and settles with a small bounce
            Save("Drawbridge_Lower", WrapMode.ClampForever, c =>
                Rot(c, "", t => new Vector3(t < 1.6f ? -90f * (1f - Smooth(t / 1.6f)) : -4f * Mathf.Sin((t - 1.6f) * 9f) * Mathf.Exp(-(t - 1.6f) * 5f), 0f, 0f), 2.4f));
            Save("Orbit_Slow", WrapMode.Loop, c => Rot(c, "", t => new Vector3(0f, t * 3f, 0f), 120f, 2f));
            Save("Sway_Banner", WrapMode.Loop, c => Rot(c, "", t => new Vector3(0f, 0f, 4f * Mathf.Sin(t * Mathf.PI)), 2f));
            Save("Credits_Roll", WrapMode.ClampForever, c =>
                c.SetCurve("", typeof(RectTransform), "m_AnchoredPosition.y",
                    AnimationCurve.Linear(0f, -700f, 48f, 1900f)));
            AssetDatabase.SaveAssets();
            Debug.Log("[PRATEEP] AnimationLibrary built");
        }

        // ---------------------------------------------------------------------------- helpers
        // Legacy clips reset any position axis without a curve to 0, so every animated path gets all three
        // axes (unanimated ones held at 0). Animated objects therefore sit at local x/z = 0 under an anchor.
        static readonly Dictionary<string, HashSet<char>> posAxes = new Dictionary<string, HashSet<char>>();

        static void Save(string name, WrapMode wrap, Action<AnimationClip> fill)
        {
            var path = $"{Dir}/{name}.anim";
            var clip = new AnimationClip { name = name, legacy = true, frameRate = 60f };
            posAxes.Clear();
            fill(clip);
            foreach (var kv in posAxes)
            {
                float end = Mathf.Max(0.01f, clip.length);
                foreach (var a in "xyz")
                    if (!kv.Value.Contains(a))
                        clip.SetCurve(kv.Key, typeof(Transform), "m_LocalPosition." + a, AnimationCurve.Constant(0f, end, 0f));
            }
            clip.wrapMode = wrap;
            clip.EnsureQuaternionContinuity();
            var existing = AssetDatabase.LoadAssetAtPath<AnimationClip>(path);
            if (existing != null)
            {
                EditorUtility.CopySerialized(clip, existing);
                existing.name = name;
                EditorUtility.SetDirty(existing);
            }
            else
            {
                AssetDatabase.CreateAsset(clip, path);
            }
        }

        static Keyframe K(float t, float v) => new Keyframe(t, v);

        static Keyframe[] Ease(float t0, float from, float t1, float to) =>
            new[] { new Keyframe(t0, from, 0f, 0f), new Keyframe(t1, to, 0f, 0f) };

        static void Pos(AnimationClip c, string path, char axis, params Keyframe[] keys)
        {
            var curve = new AnimationCurve(keys);
            for (int i = 0; i < curve.length; i++)
            {
                AnimationUtility.SetKeyLeftTangentMode(curve, i, AnimationUtility.TangentMode.ClampedAuto);
                AnimationUtility.SetKeyRightTangentMode(curve, i, AnimationUtility.TangentMode.ClampedAuto);
            }
            c.SetCurve(path, typeof(Transform), "m_LocalPosition." + axis, curve);
            if (!posAxes.TryGetValue(path, out var set)) posAxes[path] = set = new HashSet<char>();
            set.Add(axis);
        }

        static void Pos(AnimationClip c, string path, char axis, Keyframe[] keys, params Keyframe[] more)
        {
            var all = new List<Keyframe>(keys);
            all.AddRange(more);
            Pos(c, path, axis, all.ToArray());
        }

        static void Scale(AnimationClip c, string path, params Keyframe[] keys)
        {
            foreach (var a in "xyz")
                c.SetCurve(path, typeof(Transform), "m_LocalScale." + a, new AnimationCurve(keys));
        }

        /// <summary>Bake an Euler-angle function into sampled quaternion curves (60 samples/s).</summary>
        static void Rot(AnimationClip c, string path, Func<float, Vector3> euler, float seconds, float step = 1f / 60f)
        {
            var xs = new List<Keyframe>(); var ys = new List<Keyframe>();
            var zs = new List<Keyframe>(); var ws = new List<Keyframe>();
            for (float t = 0f; t <= seconds + 1e-4f; t += step)
            {
                var q = Quaternion.Euler(euler(t));
                xs.Add(K(t, q.x)); ys.Add(K(t, q.y)); zs.Add(K(t, q.z)); ws.Add(K(t, q.w));
            }
            c.SetCurve(path, typeof(Transform), "m_LocalRotation.x", new AnimationCurve(xs.ToArray()));
            c.SetCurve(path, typeof(Transform), "m_LocalRotation.y", new AnimationCurve(ys.ToArray()));
            c.SetCurve(path, typeof(Transform), "m_LocalRotation.z", new AnimationCurve(zs.ToArray()));
            c.SetCurve(path, typeof(Transform), "m_LocalRotation.w", new AnimationCurve(ws.ToArray()));
        }

        static float Damped(float t, float amp, float duration, float freq) =>
            amp * Mathf.Exp(-t * 2.2f) * Mathf.Sin(t * freq * Mathf.PI * 2f) * Mathf.Clamp01(1f - t / duration);

        static float Smooth(float x) => Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(x));
    }
}
