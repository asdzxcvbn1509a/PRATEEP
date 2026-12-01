using UnityEditor;
using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>
    /// Gameplay building blocks ("Logic Blocks"). Each block is a Blender model wired with the class
    /// Condition/Action scripts (and the new HitAnd* mechanics) exactly as a student would in the Inspector.
    /// </summary>
    public static class Blocks
    {
        public const string PrefabDir = "Assets/_Game/Prefabs";
        public const string PlayerName = "Player";
        public const string Movers = "Player|SilaStone";

        public static GameObject PrefabAt(string name) => AssetDatabase.LoadAssetAtPath<GameObject>($"{PrefabDir}/{name}.prefab");

        // ---------------------------------------------------------------------------- physics materials
        public static PhysicsMaterial PM(string name, float dyn, float stat, float bounce,
                                         PhysicsMaterialCombine friction = PhysicsMaterialCombine.Average)
        {
            var path = $"{ProjectSetup.SettingsDir}/{name}.physicMaterial";
            var pm = AssetDatabase.LoadAssetAtPath<PhysicsMaterial>(path);
            if (pm == null)
            {
                pm = new PhysicsMaterial(name);
                AssetDatabase.CreateAsset(pm, path);
            }
            pm.dynamicFriction = dyn;
            pm.staticFriction = stat;
            pm.bounciness = bounce;
            pm.frictionCombine = friction;
            pm.bounceCombine = PhysicsMaterialCombine.Minimum;
            EditorUtility.SetDirty(pm);
            return pm;
        }

        // ---------------------------------------------------------------------------- prefab assets
        [MenuItem("PRATEEP/Library/Build Prefabs")]
        public static void BuildPrefabs()
        {
            // Player: the class BallController + CanJump drive it; Respawnable is the new checkpoint mechanic.
            var player = new GameObject(PlayerName);
            var rb = player.AddComponent<Rigidbody>();
            rb.mass = 1f;
            rb.linearDamping = 0.1f;
            rb.angularDamping = 0.6f;
            rb.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
            var sc = player.AddComponent<SphereCollider>();
            sc.radius = 0.5f;
            sc.sharedMaterial = PM("PM_Orb", 0.7f, 0.7f, 0f, PhysicsMaterialCombine.Average); // Minimum (stone) wins on the stone face: no climbing
            var bc = player.AddComponent<BallController>();
            bc.power = 10f;
            bc.maxSpeed = 15f;
            var cj = player.AddComponent<CanJump>();
            cj.jumpPower = 1500f; // 400 at the class default 0.02 s step; this keeps the same jump at 0.005 s
            var resp = player.AddComponent<Respawnable>();
            resp.respawnFxPrefab = FXLibrary.Get("FX_Respawn");
            Kit.Model("PlayerOrb", Vector3.zero, player.transform, 0f, Col.None, 1f, "Visual", false);
            Kit.Point("Glow", Vector3.zero, player.transform, "#FFC870", 2.2f, 7f, flicker: true)
               .GetComponent<LightFlicker>().amount = 0.07f;
            var trailGo = Kit.Empty("Trail", Vector3.zero, player.transform);
            var trail = trailGo.AddComponent<TrailRenderer>();
            trail.time = 0.35f;
            trail.widthCurve = AnimationCurve.EaseInOut(0f, 0.5f, 1f, 0f);
            trail.sharedMaterial = MaterialLibrary.Get("FX_Glow_Additive");
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(MaterialLibrary.Hex("#FFD27A"), 0f), new GradientColorKey(MaterialLibrary.Hex("#FF9A4A"), 1f) },
                      new[] { new GradientAlphaKey(0.55f, 0f), new GradientAlphaKey(0f, 1f) });
            trail.colorGradient = g;
            trail.minVertexDistance = 0.1f;
            trail.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            Kit.FxInstance("FX_OrbTrail", Vector3.zero, player.transform).name = "Sparkles";
            Save(player, "Player");

            // Naga fireball: cloned by the class HitAndClone; touching it respawns the orb (new mechanic);
            // it is destroyed at the sky ceiling by the class HitAndDestroy.
            var fb = new GameObject("NagaFireball");
            var fsc = fb.AddComponent<SphereCollider>();
            fsc.isTrigger = true;
            fsc.radius = 0.55f;
            Kit.Kinematic(fb);
            var hr = fb.AddComponent<HitAndRespawn>();
            hr.objectName = PlayerName;
            hr.fxPrefab = FXLibrary.Get("FX_Splash");
            Kit.LegacyAnim(fb, true, "NagaFireball_Rise");
            var vis = Kit.Model("Fireball", Vector3.zero, fb.transform, 0f, Col.None, 1f, "Visual", false);
            var scroll = vis.GetComponentInChildren<MeshRenderer>().gameObject.AddComponent<ScrollingUVs>();
            scroll.uvAnimationRate = new Vector2(0.15f, 0.55f); // class script scrolls the Lava texture
            Kit.Point("FireLight", Vector3.zero, fb.transform, "#FF7A2A", 4f, 7f, flicker: true);
            var au = fb.AddComponent<AudioSource>();
            au.clip = AssetDatabase.LoadAssetAtPath<AudioClip>("Assets/_Game/Audio/SFX/fireball.wav");
            au.playOnAwake = true;
            au.spatialBlend = 0.8f;
            au.minDistance = 4f;
            au.maxDistance = 45f;
            au.volume = 0.7f;
            Save(fb, "NagaFireball");

            // Sky lantern (โคมลอย): cloned forever by the class HitAndClone, rises by a legacy clip,
            // removed at the sky ceiling by the class HitAndDestroy.
            var lan = new GameObject("KhomLoi");
            var lbc = lan.AddComponent<BoxCollider>();
            lbc.isTrigger = true;
            lbc.size = new Vector3(0.9f, 1f, 0.9f);
            lbc.center = new Vector3(0f, 0.5f, 0f);
            Kit.Kinematic(lan);
            Kit.LegacyAnim(lan, true, "KhomLoi_Rise");
            Kit.Model("KhomLoi", Vector3.zero, lan.transform, 0f, Col.None, 1f, "Visual", false);
            Save(lan, "KhomLoi");
            AssetDatabase.SaveAssets();
            Debug.Log("[PRATEEP] Prefabs built");
        }

        static void Save(GameObject go, string name)
        {
            PrefabUtility.SaveAsPrefabAsset(go, $"{PrefabDir}/{name}.prefab");
            Object.DestroyImmediate(go);
        }

        public static GameObject Player(Vector3 pos)
        {
            var p = (GameObject)PrefabUtility.InstantiatePrefab(PrefabAt("Player"));
            p.transform.position = pos;
            return p;
        }

        // ---------------------------------------------------------------------------- scene blocks
        /// <summary>Paving block whose top is at `top`; scaleY stretches it down to make raised terraces.</summary>
        public static GameObject Floor(string model, Transform parent, Vector3 pos, float rotY = 0f, float scaleY = 1f,
                                       bool collider = true)
        {
            // box colliders: one flat face per slab (mesh colliders' internal grout edges snag sliding blocks)
            var go = Kit.Model(model, pos, parent, rotY, collider ? Col.Box : Col.None);
            go.transform.localScale = new Vector3(1f, scaleY, 1f);
            return go;
        }

        public static GameObject Checkpoint(Transform parent, Vector3 lampPos, Vector3 spawnPos, float rotY = 0f)
        {
            var root = Kit.Model("CheckpointLamp", lampPos, parent, rotY, Col.None, 1f, "Checkpoint");
            var post = Kit.Child(root, "CheckpointLamp_Base").gameObject;
            var cap = post.AddComponent<CapsuleCollider>();
            cap.radius = 0.4f;
            cap.height = 1.4f;
            cap.center = new Vector3(0f, 0.7f, 0f);
            var flame = Kit.Child(root, "CheckpointLamp_Flame").gameObject;
            Kit.Point("LampLight", new Vector3(0f, 1.5f, 0f), flame.transform, "#FFB060", 2.6f, 6f, flicker: true);
            flame.SetActive(false);
            var trig = Kit.Trigger("CheckpointZone", new Vector3(0f, 0.8f, 0f), new Vector3(5f, 2.4f, 5f), root.transform);
            var sp = Kit.Empty("SpawnPoint", Vector3.zero, root.transform);
            sp.transform.position = spawnPos;
            Kit.Add<HitAndCheckpoint>(trig, c =>
            {
                c.objectName = PlayerName;
                c.spawnPoint = sp.transform;
                c.showWhenActive = flame;
                c.activationFxPrefab = FXLibrary.Get("FX_Checkpoint");
            });
            return root;
        }

        public static GameObject KillVolume(Transform parent, Vector3 center, Vector3 size)
        {
            var kv = Kit.Trigger("KillVolume", center, size, parent);
            Kit.Add<HitAndRespawn>(kv, c =>
            {
                c.objectName = Movers;
                c.fxPrefab = FXLibrary.Get("FX_Splash");
            });
            return kv;
        }

        /// <summary>Water surface: Blender plane + stage water material scrolled by the class ScrollingUVs.</summary>
        public static GameObject Water(Transform parent, Vector3 center, Vector2 size, string material,
                                       Vector2? rate = null)
        {
            var root = Kit.Empty("Water", center, parent);
            int nx = Mathf.CeilToInt(size.x / 40f), nz = Mathf.CeilToInt(size.y / 40f);
            for (int i = 0; i < nx; i++)
                for (int j = 0; j < nz; j++)
                {
                    var pos = new Vector3((i - (nx - 1) / 2f) * 40f, 0f, (j - (nz - 1) / 2f) * 40f);
                    var w = Kit.Model("Water_Plane", pos, root.transform, 0f, Col.None, 1f, "WaterTile", false);
                    Kit.SetMaterial(w, material);
                    var r = w.GetComponentInChildren<MeshRenderer>();
                    r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    var s = r.gameObject.AddComponent<ScrollingUVs>(); // class script scrolls the water
                    s.uvAnimationRate = rate ?? new Vector2(0.012f, 0.02f);
                }
            return root;
        }

        /// <summary>Scrolling arrow guide: class Arrow_White.png on a Blender strip, scrolled by ScrollingUVs.</summary>
        public static GameObject ArrowGuide(Transform parent, Vector3 pos, float rotY = 0f)
        {
            var a = Kit.Model("Decal_Strip", pos, parent, rotY, Col.None, 1f, "ArrowGuide", false);
            Kit.SetMaterial(a, "ArrowGlow");
            var r = a.GetComponentInChildren<MeshRenderer>();
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            r.gameObject.AddComponent<ScrollingUVs>().uvAnimationRate = new Vector2(0f, -0.55f);
            return a;
        }

        /// <summary>A golden lotus on a stem whose head turns to face the orb (class LookAtTarget).</summary>
        public static GameObject LotusWatcher(Transform parent, Vector3 pos, Transform player, float scale = 1f)
        {
            var root = Kit.Empty("LotusWatcher", pos, parent);
            Kit.Model("LotusStem", Vector3.zero, root.transform, 0f, Col.None, scale, "Stem");
            var head = Kit.Empty("Head", new Vector3(0f, 2.1f * scale, 0f), root.transform);
            Kit.Model("LotusBloom", Vector3.zero, head.transform, 0f, Col.None, scale, "Bloom", false);
            var look = head.AddComponent<LookAtTarget>();
            look.target = player;
            Kit.Model("LotusPad_Small", new Vector3(0.6f, 0.02f, 0.3f), root.transform, 40f, Col.None, scale);
            return root;
        }

        public static GameObject Jewel(Transform parent, Vector3 pos, string color, GameObject seal, GameObject hudIcon)
        {
            var root = Kit.Empty("Jewel_" + color, pos, parent);
            var sc = root.AddComponent<SphereCollider>();
            sc.isTrigger = true;
            sc.radius = 0.9f;
            var bob = Kit.Empty("Bob", Vector3.zero, root.transform);
            Kit.LegacyAnim(bob, true, "Bob_Gentle");
            var spin = Kit.Empty("Spin", Vector3.zero, bob.transform);
            Kit.LegacyAnim(spin, true, "Spin"); // the class Spin.anim from the first lesson
            var gem = Kit.Model("Jewel", Vector3.zero, spin.transform, 0f, Col.None, 1.1f, "Gem", false);
            Kit.SetMaterial(gem, "Jewel_" + color);
            var hex = color == "Blue" ? "#4F9BFF" : color == "Green" ? "#5BE36A" : "#FF6FA8";
            Kit.Point("Glow", Vector3.zero, root.transform, hex, 1.4f, 4.5f);
            // class Condition/Action wiring: touch -> FX, hide its seal, light its HUD icon, then vanish
            Kit.Fx(root, PlayerName, "FX_Collect", root.transform);
            if (seal != null) Kit.ShowHide(root, PlayerName, seal, show: false);
            if (hudIcon != null) Kit.ShowHide(root, PlayerName, hudIcon, show: true);
            Kit.DestroyHit(root, PlayerName, root);
            return root;
        }

        public static GameObject Seal(Transform parent, Vector3 pos, string color, float emblemX)
        {
            var root = Kit.Model("Seal_Barrier", pos, parent, 0f, Col.None, 1f, "Seal_" + color, false);
            Kit.SetMaterial(root, "Seal_" + color);
            var bc = root.AddComponent<BoxCollider>();
            bc.size = new Vector3(3.3f, 4.4f, 0.4f);
            bc.center = new Vector3(0f, 2.2f, 0f);
            var em = Kit.Model("Seal_Emblem", new Vector3(emblemX, 2.3f, -0.12f), root.transform, 180f, Col.None, 0.9f,
                               "Emblem", false);
            Kit.SwapMaterial(em, "Glow_White", "Jewel_" + color); // same material as its jewel: colour = key
            return root;
        }

        /// <summary>Gong switch (class): strike -> swing clip + FX + target animation, then the strike zone hides itself.</summary>
        public static GameObject Gong(Transform parent, Vector3 pos, float rotY, out GameObject strike)
        {
            var g = Kit.Model("Gong", pos, parent, rotY, Col.None, 1f, "Gong");
            var frame = Kit.Child(g, "Gong_Frame").gameObject;
            foreach (var x in new[] { -1.2f, 1.2f })
                Kit.Solid("PostCol", new Vector3(x, 1.4f, 0f), new Vector3(0.3f, 2.8f, 0.3f), frame.transform);
            var disc = Kit.Child(g, "Gong_Disc").gameObject;
            Kit.Solid("DiscCol", new Vector3(0f, -1.15f, 0f), new Vector3(1.6f, 1.6f, 0.15f), disc.transform);
            Kit.LegacyAnim(disc, false, "Gong_Swing");
            strike = Kit.Trigger("GongStrike", new Vector3(0f, 1.0f, 1.0f), new Vector3(2.4f, 2.0f, 1.6f), g.transform);
            Kit.PlayAnim(strike, PlayerName, disc.GetComponent<Animation>(), "Gong_Swing");
            Kit.Fx(strike, PlayerName, "FX_Gong", disc.transform);
            return g;
        }

        /// <summary>Pressure plate with a trigger volume above it (top of the stone at y = 0.12).</summary>
        public static GameObject Plate(Transform parent, Vector3 pos, string name, Vector3? zone = null, bool solid = true)
        {
            var p = Kit.Model("PressurePlate", pos, parent, 0f, solid ? Col.Box : Col.None, 1f, name);
            var t = Kit.Trigger(name + "Zone", new Vector3(0f, 0.6f, 0f), zone ?? new Vector3(1.6f, 1.0f, 1.6f), p.transform);
            return t;
        }

        public static GameObject LotusSwitch(Transform parent, Vector3 pos, out GameObject zone)
        {
            var s = Kit.Model("LotusSwitch", pos, parent, 0f, Col.None, 1f, "LotusSwitch");
            var bc = s.AddComponent<BoxCollider>();
            bc.size = new Vector3(1.5f, 0.2f, 1.5f);
            bc.center = new Vector3(0f, 0.1f, 0f);
            zone = Kit.Trigger("SwitchZone", new Vector3(0f, 0.6f, 0f), new Vector3(1.6f, 1.2f, 1.6f), s.transform);
            Kit.Point("Glow", new Vector3(0f, 0.6f, 0f), s.transform, "#4FF0DC", 1.6f, 4f);
            return s;
        }

        /// <summary>Garuda wind column (new mechanic HitAndAddForce) with a rising-streak particle effect.</summary>
        public static GameObject WindVent(Transform parent, Vector3 pos, float height = 7f)
        {
            var v = Kit.Model("WindVent", pos, parent, 0f, Col.Mesh, 1f, "WindVent");
            var col = Kit.Trigger("WindColumn", new Vector3(0f, height / 2f, 0f), new Vector3(2.4f, height, 2.4f), v.transform);
            Kit.Add<HitAndAddForce>(col, c =>
            {
                c.objectName = Movers;
                c.mode = HitAndAddForce.Mode.Continuous;
                c.acceleration = 26f;
                c.maxSpeed = 6.5f;
                c.fxPrefab = FXLibrary.Get("FX_Wind");
            });
            var fx = Kit.FxInstance("FX_WindColumn", new Vector3(0f, 0.2f, 0f), v.transform);
            var main = fx.GetComponent<ParticleSystem>().main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(height / 7.5f, height / 6f);
            Kit.Point("VentGlow", new Vector3(0f, 0.6f, 0f), v.transform, "#9FF5EA", 2f, 5f);
            return v;
        }

        /// <summary>Naga well: roll in -> class HitAndSetTransform teleports the orb to `destination`.</summary>
        public static GameObject NagaWell(Transform parent, Vector3 pos, Vector3 destination)
        {
            var w = Kit.Model("NagaWell", pos, parent, 0f, Col.Mesh, 1f, "NagaWell");
            // covers the rim too: touching the well is enough (rolling over the 25 cm lip is not required)
            var t = Kit.Trigger("WellZone", new Vector3(0f, 0.6f, 0f), new Vector3(3.2f, 1.2f, 3.2f), w.transform);
            var dest = Kit.Empty("WellExit", Vector3.zero, parent);
            dest.transform.position = destination;
            Kit.Fx(t, PlayerName, "FX_Teleport", w.transform);
            Kit.SetTransform(t, PlayerName, null, true, destination, Vector3.zero);
            Kit.Fx(t, PlayerName, "FX_Respawn", dest.transform);
            Kit.Point("WellGlow", new Vector3(0f, 0.8f, 0f), w.transform, "#A070FF", 2.5f, 5f);
            return w;
        }

        // ---------------------------------------------------------------------------- goal + delay timer
        /// <summary>
        /// Physics timer in the style of the class TimerSample: a weight on the hidden Logic layer rests on a
        /// support. Hiding the support (HitAndShowHide) lets it fall; it first passes a trigger that shows the
        /// fade overlay, then lands on a HitAndLoadScene trigger.
        /// </summary>
        public static GameObject DelayTimer(Transform parent, Vector3 origin, GameObject fadeOverlay, string nextScene,
                                            float fadeDepth = 9f, float loadDepth = 11.5f)
        {
            var root = Kit.Group("DelayTimer (Logic layer)", parent);
            root.position = origin;
            var weight = Kit.Empty("TimerWeight", new Vector3(0f, 0.6f, 0f), root);
            weight.layer = Kit.LogicLayer;
            var wsc = weight.AddComponent<SphereCollider>();
            wsc.radius = 0.4f;
            var wrb = weight.AddComponent<Rigidbody>();
            wrb.mass = 1f;
            wrb.linearDamping = 3f; // falls slowly: ~3.5 s to the load trigger
            var support = Kit.Solid("TimerSupport", new Vector3(0f, 0f, 0f), new Vector3(1.6f, 0.2f, 1.6f), root, logic: true);
            var fade = Kit.Trigger("FadeTrigger", new Vector3(0f, -fadeDepth, 0f), new Vector3(3f, 0.6f, 3f), root, logic: true);
            Kit.ShowHide(fade, "TimerWeight", fadeOverlay, show: true);
            var load = Kit.Trigger("LoadTrigger", new Vector3(0f, -loadDepth, 0f), new Vector3(3f, 0.6f, 3f), root, logic: true);
            Kit.LoadScene(load, "TimerWeight", nextScene);
            Kit.Solid("TimerFloor", new Vector3(0f, -loadDepth - 1f, 0f), new Vector3(3f, 0.4f, 3f), root, logic: true);
            return support;
        }

        /// <summary>
        /// Prateep altar goal. Touching it (class scripts only): the orb is set into the lamp (HitAndSetTransform),
        /// the great flame + light appear, a stage-clear burst plays, the banner shows and the delay timer starts.
        /// </summary>
        public static GameObject Altar(Transform parent, Vector3 pos, UIKit.GameUI ui, string nextScene, Vector3 timerOrigin,
                                       string clearFx = "FX_StageClear")
        {
            var altar = Kit.Model("PrateepAltar", pos, parent, 0f, Col.Mesh, 1f, "PrateepAltar");
            Kit.Model("LampChimney", Vector3.zero, altar.transform, 0f, Col.Mesh, 1f, "LampChimney");
            var cradle = Kit.Empty("Cradle", new Vector3(0f, 2.15f, 0f), altar.transform);
            var flame = Kit.Empty("GreatFlame", new Vector3(0f, 2.2f, 0f), altar.transform);
            Kit.Point("FlameLight", Vector3.zero, flame.transform, "#FFC060", 6f, 18f, flicker: true);
            var beam = Kit.Model("Fireball", new Vector3(0f, 0.6f, 0f), flame.transform, 0f, Col.None, 0.9f, "FlameCore", false);
            Kit.SetMaterial(beam, "Glow_Gold");
            Kit.FxInstance("FX_GoldDust", new Vector3(0f, 2f, 0f), flame.transform).transform.localScale = Vector3.one * 0.15f;
            flame.SetActive(false);
            var support = DelayTimer(parent, timerOrigin, ui.fadeOverlay, nextScene);
            var trig = Kit.Trigger("AltarTouch", new Vector3(0f, 0.7f, 0f), new Vector3(4.4f, 1.4f, 4.4f), altar.transform);
            Kit.Fx(trig, PlayerName, clearFx, cradle.transform);
            Kit.ShowHide(trig, PlayerName, flame, show: true);
            Kit.ShowHide(trig, PlayerName, ui.stageClear, show: true);
            Kit.ShowHide(trig, PlayerName, support, show: false);
            Kit.SetTransform(trig, PlayerName, null, true, cradle.transform.position, Vector3.zero);
            return altar;
        }
    }
}
