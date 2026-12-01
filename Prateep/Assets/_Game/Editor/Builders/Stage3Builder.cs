using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Prateep.EditorTools
{
    /// <summary>
    /// Stage 3 — Yi Peng Sky Temple (วิหารลอยฟ้าคืนยี่เป็ง). Logic and perception, hub-and-spoke above a sea of clouds.
    /// Three trials each give a sacred flame; every flame removes one shelf under the golden bell (physics AND gate,
    /// after the class TimerSample). The falling bell strikes its altar and the temple doors open (HitAndPlayAnimation).
    ///   South-west: Kala water clock (gong resets the sinking kala; when it reaches the bottom the moon gate closes)
    ///   West:       Path of Faith (seer stone reveals an invisible path and an overhead camera, cancelOnExit)
    ///   East:       Lantern order (SequenceLock; the mural shows red → gold → blue)
    /// </summary>
    public class Stage3Builder : StageBuilder
    {
        public override string SceneName => SceneNames.Stage3;
        const string P = Blocks.PlayerName;
        static readonly Vector3 HubReturn = new Vector3(0f, 0.6f, 21f);

        GameObject[] shelves;
        GameObject[] pedestalFlames;

        protected override void Build()
        {
            ClassCandles.BuildMaterials();
            Look(new Kit.Look
            {
                // moonlight comes from behind the camera so the facades the player faces are readable;
                // the painted moon in the sky is placed ahead, above the temple (stylised, like a stage light)
                sky = "Sky_Night", sunHex = "#AFC4FF", sunIntensity = 0.8f, sunEuler = new Vector3(40f, 24f, 0f),
                ambientSky = "#46549E", ambientEquator = "#5C4A8A", ambientGround = "#1C1832", ambientIntensity = 1.35f,
                fogHex = "#24214F", fogStart = 50f, fogEnd = 200f,
                bloomIntensity = 1.3f, bloomThreshold = 0.85f, postExposure = 0.15f, contrast = 16f, saturation = 4f,
                colorFilter = "#F0EEFF", vignette = 0.3f, temperature = -3f,
                shadowsHex = "#4A4C9A", highlightsHex = "#FFC890", splitBalance = 15f,
            }, "Stage3");
            var sky = RenderSettings.skybox;
            sky.SetVector("_MoonDir", new Vector3(-0.32f, 0.42f, 0.85f).normalized);
            ui = UIKit.BuildGameUI("Stage 3", "Yi Peng Sky Temple", "Icon_Flame.png", 3, "PRATEEP IS LIT",
                                   "Himmapan shines again", "stage3_yi_peng", "amb_night");
            SpawnPlayer(new Vector3(0f, 0.6f, -1f), new Vector3(0f, 8f, -12.5f), new Vector3(0f, 22f, -34f));

            Hub();
            KalaTrial();
            FaithTrial();
            LanternTrial();
            Temple();
            SkyLanterns();
            Scenery();
            Solution();
        }

        // ------------------------------------------------------------------------- hub + counterweight tower
        void Hub()
        {
            Blocks.Floor("Tile_8x8", level, new Vector3(0f, 0f, 0f));
            Blocks.Floor("Tile_4x8", level, new Vector3(0f, 0f, 8f));
            foreach (var x in new[] { -8f, 0f, 8f })
                foreach (var z in new[] { 16f, 24f, 32f })
                    Blocks.Floor("Tile_8x8", level, new Vector3(x, 0f, z));
            Kit.Model("Island_L", new Vector3(0f, -0.7f, 24f), decor, 0f, Col.None, 1.25f);
            Kit.Model("Island_M", new Vector3(0f, -0.7f, 2f), decor, 40f, Col.None, 0.8f);
            Blocks.Checkpoint(level, new Vector3(3f, 0f, 1.6f), new Vector3(0f, 0.1f, 1f));
            Blocks.Checkpoint(level, new Vector3(-3.4f, 0f, 14.2f), new Vector3(0f, 0.1f, 19f));
            Kit.Sign(decor, new Vector3(2.4f, 0f, 14.6f), 180f, "THREE TRIALS", "West - East - South west");
            var view = Kit.Trigger("HubView", new Vector3(0f, 2f, 24f), new Vector3(24f, 5f, 24f), logic);
            Kit.Add<HitAndCameraZone>(view, c => { c.offset = new Vector3(0f, 13f, -14f); c.blendTime = 1.6f; });

            // counterweight tower: the golden bell rests on three shelves (class TimerSample AND gate)
            var tower = Kit.Model("CounterweightTower", new Vector3(-7.5f, 0f, 32.5f), level, 0f, Col.None, 1f, "BellTower");
            Kit.AddColliders(Kit.Child(tower, "CounterweightTower").gameObject, Col.Mesh);
            var shelfSrc = Kit.Child(tower, "Tower_Shelf").gameObject;
            shelves = new GameObject[3];
            float[] heights = { 3.6f, 5.6f, 7.6f };
            for (int i = 0; i < 3; i++)
            {
                var s = i == 0 ? shelfSrc : Object.Instantiate(shelfSrc, tower.transform);
                s.name = "Shelf" + (i + 1);
                s.transform.position = new Vector3(-7.5f, heights[i], 32.5f);
                s.AddComponent<BoxCollider>();
                shelves[i] = s;
            }
            var bell = Kit.Child(tower, "GoldenBell").gameObject;
            bell.transform.SetParent(level, true);
            bell.transform.position = new Vector3(-7.5f, 7.7f, 32.5f);
            var mc = bell.AddComponent<MeshCollider>();
            mc.sharedMesh = bell.GetComponent<MeshFilter>().sharedMesh;
            mc.convex = true;
            var brb = bell.AddComponent<Rigidbody>();
            brb.mass = 3f;
            brb.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
            Kit.Point("BellGlow", new Vector3(0f, 0.8f, 0f), bell.transform, "#FFC060", 2.2f, 6f);
            var altar = Kit.Child(tower, "BellAltar").gameObject;
            altar.transform.position = new Vector3(-7.5f, 0f, 32.5f);
            altar.AddComponent<BoxCollider>();
            altarGo = altar;

            // pedestals that show each collected flame (visual progress)
            pedestalFlames = new GameObject[3];
            var spots = new[] { new Vector3(-11.4f, 0f, 29f), new Vector3(-7.5f, 0f, 27.6f), new Vector3(-3.6f, 0f, 29f) };
            for (int i = 0; i < 3; i++)
            {
                var ped = Kit.Model("FlamePedestal", spots[i], decor, 0f, Col.Box);
                var f = Kit.Model("SacredFlame", new Vector3(0f, 1.95f, 0f), ped.transform, 0f, Col.None, 0.9f, "Flame", false);
                Kit.Point("FlameLight", Vector3.zero, f.transform, "#FFB040", 2.4f, 6f, flicker: true);
                f.SetActive(false);
                pedestalFlames[i] = f;
            }
        }

        GameObject altarGo;

        /// <summary>A sacred flame pickup (class scripts): hides one tower shelf, lights its pedestal and HUD icon.</summary>
        GameObject Flame(int i, Vector3 pos)
        {
            var root = Kit.Empty("SacredFlame" + (i + 1), pos, level);
            var sc = root.AddComponent<SphereCollider>();
            sc.isTrigger = true;
            sc.radius = 1f;
            var bob = Kit.Empty("Bob", Vector3.zero, root.transform);
            Kit.LegacyAnim(bob, true, "Bob_Gentle");
            var spin = Kit.Empty("Spin", Vector3.zero, bob.transform);
            Kit.LegacyAnim(spin, true, "Spin");
            Kit.Model("SacredFlame", Vector3.zero, spin.transform, 0f, Col.None, 1.2f, "Visual", false);
            Kit.Point("Glow", Vector3.zero, root.transform, "#FFB040", 2.6f, 6f, flicker: true);
            Kit.Fx(root, P, "FX_Collect", root.transform);
            Kit.ShowHide(root, P, shelves[i], show: false);       // one support gone
            Kit.ShowHide(root, P, pedestalFlames[i], show: true);
            Kit.ShowHide(root, P, ui.litIcons[i], show: true);
            Kit.DestroyHit(root, P, root);
            return root;
        }

        // ------------------------------------------------------------------------- south-west: kala water clock
        void KalaTrial()
        {
            Blocks.Floor("Tile_4x8", level, new Vector3(-6f, 0f, 6f), 90f);
            Blocks.Floor("Tile_8x8", level, new Vector3(-14f, 0f, 6f));
            Blocks.Floor("Tile_4x8", level, new Vector3(-22f, 0f, 6f), 90f);
            Kit.Model("Platform_Round", new Vector3(-29f, 0f, 6f), level);
            Blocks.Checkpoint(level, new Vector3(-16.6f, 0f, 2.6f), new Vector3(-14f, 0.1f, 4f));
            Kit.Sign(decor, new Vector3(-9.2f, 0f, 2.6f), 160f, "KALA WATER CLOCK", "Gong, then race the kala");

            // the clock: a glass column; the kala sinks slowly (physics on the hidden Logic layer, visual on Default)
            var clock = Kit.Model("WaterClock", new Vector3(-14f, 0f, 9.4f), level, 0f, Col.None, 1f, "WaterClock");
            Kit.SwapMaterial(clock, "Water", "Glass"); // see-through water so the sinking kala reads as the timer
            var col = clock.AddComponent<CapsuleCollider>();
            col.radius = 1.3f;
            col.height = 5.6f;
            col.center = new Vector3(0f, 2.8f, 0f);
            var top = new Vector3(-14f, 4.2f, 9.4f);
            var kala = Kit.Empty("Kala", new Vector3(-14f, 1.0f, 9.4f), level);
            kala.layer = Kit.LogicLayer;
            var ks = kala.AddComponent<SphereCollider>();
            ks.radius = 0.3f;
            var krb = kala.AddComponent<Rigidbody>();
            krb.linearDamping = 22f; // sinks ~0.45 m/s: about 8 s from top to bottom
            krb.constraints = RigidbodyConstraints.FreezePositionX | RigidbodyConstraints.FreezePositionZ | RigidbodyConstraints.FreezeRotation;
            Kit.Model("Kala", Vector3.zero, kala.transform, 0f, Col.None, 1f, "Visual", false);
            Kit.Solid("KalaFloor", new Vector3(-14f, 0.55f, 9.4f), new Vector3(1.6f, 0.2f, 1.6f), logic, logic: true);
            var bottom = Kit.Trigger("KalaBottom", new Vector3(-14f, 0.95f, 9.4f), new Vector3(1.6f, 0.3f, 1.6f), logic, logic: true);

            // the moon gate: a seal membrane shown/hidden by the class HitAndShowHide
            var gate = Blocks.Seal(level, new Vector3(-25.2f, 0f, 6f), "Blue", 0f);
            gate.name = "MoonGate";
            gate.transform.localRotation = Quaternion.Euler(0f, 90f, 0f);
            Kit.Model("Pillar_Thai", new Vector3(-25.2f, 0f, 3.8f), level, 0f, Col.Box);
            Kit.Model("Pillar_Thai", new Vector3(-25.2f, 0f, 8.2f), level, 0f, Col.Box);
            Kit.ShowHide(bottom, "Kala", gate, show: true); // kala reaches the bottom -> gate closes

            Blocks.Gong(level, new Vector3(-11.6f, 0f, 2.6f), 0f, out var strike); // disc faces into the platform
            Kit.SetTransform(strike, P, kala.transform, false, top, Vector3.zero); // reset the kala to the top
            Kit.ShowHide(strike, P, gate, show: false);                              // open the gate

            Flame(0, new Vector3(-29f, 1.3f, 6f));
            Blocks.NagaWell(level, new Vector3(-29f, 0f, 8.3f), HubReturn);
        }

        // ------------------------------------------------------------------------- west: path of faith
        void FaithTrial()
        {
            var bridge = Kit.Model("Bridge_Wood", new Vector3(-17f, 0f, 24f), level, 90f, Col.Mesh);
            Kit.Model("Platform_Round", new Vector3(-25f, 0f, 24f), level);
            var seer = Kit.Model("LanternStone", new Vector3(-25f, 0f, 24f), level, 0f, Col.Mesh, 1f, "SeerStone");
            Kit.Point("SeerLight", new Vector3(0f, 2.2f, 1.25f), seer.transform, "#FFC070", 2f, 6f, flicker: true);
            Blocks.Checkpoint(level, new Vector3(-23f, 0f, 21.6f), new Vector3(-25f, 0.1f, 24f));
            Kit.Sign(decor, new Vector3(-21.4f, 0f, 26.6f), 160f, "PATH OF FAITH", "Glowing squares mark each turn");

            // invisible path (colliders only) + glowing tiles revealed while standing on the stone (the respawn point
            // is on the stone, so every retry shows the path again). Kept gentle for grading: 3.4 m wide, and the four
            // turn squares stay faintly lit, so crossing is rolling straight from one lit square to the next.
            var glow = Kit.Group("PathGlow", level);
            var segs = new[] { (new Vector3(-28f, 0f, 24f), new Vector3(-32f, 0f, 24f)),
                               (new Vector3(-32f, 0f, 24f), new Vector3(-32f, 0f, 30f)),
                               (new Vector3(-32f, 0f, 30f), new Vector3(-38f, 0f, 30f)),
                               (new Vector3(-38f, 0f, 30f), new Vector3(-38f, 0f, 22f)),
                               (new Vector3(-38f, 0f, 22f), new Vector3(-43.2f, 0f, 22f)) };
            const float width = 3.4f;
            foreach (var (a, b) in segs)
            {
                var c = (a + b) / 2f;
                var d = b - a;
                var size = new Vector3(Mathf.Abs(d.x) + width, 0.6f, Mathf.Abs(d.z) + width);
                Kit.Solid("FaithStep", c + Vector3.down * 0.3f, size, level);
                for (float t = 0f; t <= 1.001f; t += 1f / Mathf.Max(1f, d.magnitude / 2f))
                {
                    var tile = Kit.Model("Tile_2x2", Vector3.Lerp(a, b, t) + Vector3.up * 0.02f, glow, 0f, Col.None,
                                         width / 2f, "GlowTile", false);
                    Kit.SetMaterial(tile, "PathGlow");
                }
                var hint = Kit.FxInstance("FX_Fireflies", c + Vector3.up * 1.2f, decor);
                hint.transform.localScale = new Vector3(Mathf.Abs(d.x) / 36f + 0.06f, 0.15f, Mathf.Abs(d.z) / 36f + 0.06f);
            }
            glow.gameObject.SetActive(false);
            // the turns stay faintly lit; only the straight stretches between them are crossed on faith
            for (int i = 1; i < segs.Length; i++)
            {
                var turn = Kit.Model("Tile_2x2", segs[i].Item1 + Vector3.up * 0.03f, decor, 0f, Col.None, width / 2f,
                                     "TurnTile", false);
                Kit.SetMaterial(turn, "PathGlow_Faint");
            }

            // overhead camera shown while standing on the stone (renders above the main camera)
            var camGo = new GameObject("SeerCamera");
            camGo.transform.SetParent(logic, false);
            camGo.transform.position = new Vector3(-35f, 30f, 14f);
            camGo.transform.LookAt(new Vector3(-35f, 0f, 26f));
            var cam = camGo.AddComponent<Camera>();
            cam.depth = 5f;
            cam.fieldOfView = 48f;
            cam.cullingMask = ~((1 << ProjectSetup.LogicLayer) | (1 << ProjectSetup.MapOnlyLayer));
            var cd = camGo.AddComponent<UniversalAdditionalCameraData>();
            cd.renderPostProcessing = true;
            camGo.SetActive(false);

            var zone = Kit.Trigger("SeerZone", new Vector3(-25f, 0.9f, 24f), new Vector3(2.6f, 1.4f, 2.6f), level);
            Kit.ShowHide(zone, P, glow.gameObject, show: true, cancelOnExit: true);
            Kit.ShowHide(zone, P, camGo, show: true, cancelOnExit: true);
            Kit.Fx(zone, P, "FX_Correct", seer.transform);

            Kit.Model("Platform_Round", new Vector3(-46f, 0f, 22f), level);
            Blocks.Checkpoint(level, new Vector3(-46f, 0f, 19.3f), new Vector3(-46f, 0.1f, 22f));
            Flame(1, new Vector3(-46f, 1.3f, 21.2f));
            // the well sits on the far (west) side so landing from the path never touches it
            Blocks.NagaWell(level, new Vector3(-48f, 0f, 22.8f), HubReturn);
        }

        // ------------------------------------------------------------------------- east: lantern order
        void LanternTrial()
        {
            Kit.Model("Bridge_Wood", new Vector3(17f, 0f, 24f), level, 90f, Col.Mesh);
            Blocks.Floor("Tile_8x8", level, new Vector3(26f, 0f, 20f));
            Blocks.Floor("Tile_8x8", level, new Vector3(26f, 0f, 28f));
            Blocks.Checkpoint(level, new Vector3(23f, 0f, 17f), new Vector3(24f, 0.1f, 24f));
            var mural = Kit.Model("MuralFrame", new Vector3(26f, 0f, 31.3f), decor, 180f, Col.Box);
            Kit.Point("MuralLight", new Vector3(26f, 3.4f, 29.6f), decor, "#FFD8A0", 2.2f, 6f);
            Kit.Sign(decor, new Vector3(29.4f, 0f, 17.6f), 200f, "THREE LANTERNS", "Light them as the mural shows");
            foreach (var z in new[] { 18f, 22f, 26f, 30f })
                Kit.Model("TempleWall_4", new Vector3(30.3f, 0f, z), level, 90f);

            var lockGo = Kit.Empty("LanternLock", new Vector3(26f, 0f, 24f), logic);
            var seq = lockGo.AddComponent<SequenceLock>();
            seq.correctOrder = new[] { 0, 1, 2 }; // red, gold, blue (the mural)
            seq.correctFxPrefab = FXLibrary.Get("FX_Correct");
            seq.wrongFxPrefab = FXLibrary.Get("FX_Wrong");
            seq.completeFxPrefab = FXLibrary.Get("FX_StageClear");
            // spatial order differs from the mural order: blue (left), red (middle), gold (right)
            var posts = new[] { (0, "Red", new Vector3(26f, 0f, 22.6f)), (1, "Gold", new Vector3(28.6f, 0f, 26.2f)),
                                (2, "Blue", new Vector3(23.4f, 0f, 26.2f)) };
            seq.buttonLitObjects = new GameObject[3];
            foreach (var (id, color, pos) in posts)
            {
                var post = Kit.Model("Pillar_Thai", pos + new Vector3(0f, 0f, 1.6f), level, 0f, Col.Box, 0.8f);
                var lantern = Kit.Model("KhomLanna", new Vector3(0f, 2.6f, 0f), post.transform, 0f, Col.None, 1.6f / 0.8f);
                Kit.SwapMaterial(lantern, "LanternPaper", "Lantern_" + color + "_Off");
                var lit = Kit.Model("KhomLanna", new Vector3(0f, 2.6f, 0f), post.transform, 0f, Col.None, 1.65f / 0.8f, "Lit", false);
                Kit.SwapMaterial(lit, "LanternPaper", "Lantern_" + color + "_On");
                Kit.Point("Light", new Vector3(0f, 2.6f, 0f), lit.transform, color == "Red" ? "#FF5A40" : color == "Gold" ? "#FFC050" : "#5A8CFF",
                          3f, 7f, flicker: true);
                lit.SetActive(false);
                seq.buttonLitObjects[id] = lit;
                var plate = Blocks.Plate(level, pos, "LanternPlate_" + color);
                Kit.Add<HitAndSequence>(plate, h => { h.objectName = P; h.sequenceLock = seq; h.buttonId = id; });
            }
            var flame = Flame(2, new Vector3(26f, 1.3f, 24f));
            flame.SetActive(false);
            seq.showOnComplete = new[] { flame };
            seq.hideOnComplete = new GameObject[0];
            Blocks.NagaWell(level, new Vector3(28.6f, 0f, 18f), HubReturn);
        }

        // ------------------------------------------------------------------------- temple + final ascent
        void Temple()
        {
            Blocks.Floor("Tile_4x4", level, new Vector3(0f, 0f, 38f));
            // models face +Z after import, so the facade (doors, windows) is turned 180 deg toward the hub
            var hall = Kit.Model("TempleHall", new Vector3(0f, 0f, 44f), level, 180f, Col.None, 1f, "TempleGate");
            Kit.AddColliders(Kit.Child(hall, "TempleHall").gameObject, Col.Mesh);
            foreach (var n in new[] { "TempleDoor_L", "TempleDoor_R" })
            {
                var leaf = Kit.Child(hall, n).gameObject;
                var bc = leaf.AddComponent<BoxCollider>();
                var mb = leaf.GetComponent<MeshFilter>().sharedMesh.bounds; // the leaf as modelled (hinge = pivot)
                bc.center = mb.center;
                bc.size = mb.size + new Vector3(0.02f, 0f, 0.12f);
                Kit.Kinematic(leaf);
            }
            var doors = Kit.LegacyAnim(hall, false, "TempleDoors_Open");
            // the falling golden bell strikes its altar (class Collision condition) -> doors open
            Kit.PlayAnim(altarGo, "GoldenBell", doors, "TempleDoors_Open", trigger: false);
            Kit.Clone(altarGo, "GoldenBell", FXLibrary.Get("FX_BellToll"), altarGo.transform, null, false, 1f, false, trigger: false);
            Kit.Clone(altarGo, "GoldenBell", FXLibrary.Get("FX_Door"), hall.transform, null, false, 1f, false, trigger: false);
            // warm welcome on the facade: flanking lanterns + a gable light (the hall faces the player)
            foreach (var x in new[] { -3.4f, 3.4f })
            {
                var post = Kit.Model("Pillar_Thai", new Vector3(x, 0f, 38.6f), decor, 0f, Col.Box, 0.9f);
                Kit.Model("KhomLanna", new Vector3(0f, 2.9f, 0f), post.transform, 0f, Col.None, 1.3f);
                Kit.Point("Lantern", new Vector3(0f, 2.9f, 0f), post.transform, "#FFA850", 3f, 9f, flicker: true);
            }
            Kit.Point("GableLight", new Vector3(0f, 6.6f, 36.2f), decor, "#FFB870", 1.7f, 11f);
            var beams = Kit.Group("DoorLight", level);
            beams.position = new Vector3(0f, 0f, 40.5f);
            Kit.Point("Inner", new Vector3(0f, 2.4f, 2f), beams, "#FFD080", 4f, 12f);
            beams.gameObject.SetActive(false);
            Kit.Add<HitAndShowHide>(altarGo, c =>
            {
                c.checkType = HitAndShowHide.CheckType.Collision;
                c.objectName = "GoldenBell";
                c.target = beams.gameObject;
                c.action = HitAndShowHide.ShowHide.Show;
            });

            Kit.Model("Ramp_4x8", new Vector3(0f, 0f, 52f), level);
            Kit.Model("Ramp_4x8", new Vector3(0f, 2f, 60f), level);
            foreach (var (z, y) in new[] { (52f, 0f), (60f, 2f) })
                foreach (var x in new[] { -2.35f, 2.35f })
                    Kit.Model("NagaBalustrade", new Vector3(x, y, z), decor, 0f, Col.Mesh);
            Blocks.Floor("Tile_8x8", level, new Vector3(0f, 4f, 68f));
            Kit.Model("Island_M", new Vector3(0f, 3.3f, 70f), decor, 0f, Col.None);
            Blocks.Checkpoint(level, new Vector3(3f, 4f, 65f), new Vector3(0f, 4.1f, 65f));
            Blocks.Altar(level, new Vector3(0f, 4f, 69f), ui, SceneNames.Ending, new Vector3(100f, -60f, 0f));
            Kit.Model("Prang", new Vector3(0f, 3.4f, 80f), decor, 0f, Col.None);
            Kit.Model("Island_L", new Vector3(0f, 3.4f, 80f), decor, 0f, Col.None, 0.8f);
            foreach (var x in new[] { -7f, 7f })
                Kit.Model("Chedi_Small", new Vector3(x, 3.4f, 77f), decor, 0f, Col.None, 1.4f);
        }

        // ------------------------------------------------------------------------- sky lanterns (class HitAndClone/HitAndDestroy)
        void SkyLanterns()
        {
            var start = Kit.Trigger("LanternRelease", new Vector3(0f, 1f, -1f), new Vector3(3f, 2f, 3f), logic);
            var prefab = Blocks.PrefabAt("KhomLoi");
            var spots = new[] { (new Vector3(-18f, -14f, 10f), 2.2f), (new Vector3(16f, -14f, 6f), 2.7f), (new Vector3(-30f, -14f, 34f), 3.1f),
                                (new Vector3(34f, -14f, 36f), 2.4f), (new Vector3(-6f, -14f, 52f), 2.9f), (new Vector3(20f, -14f, 58f), 1.9f),
                                (new Vector3(-40f, -14f, 10f), 3.4f), (new Vector3(8f, -14f, -14f), 2.6f) };
            foreach (var (p, interval) in spots)
            {
                var e = Kit.Empty("LanternEmitter", p, logic);
                Kit.Clone(start, P, prefab, e.transform, e.transform, repeat: true, interval: interval, cancelWhenExit: false);
            }
            var ceiling = Kit.Trigger("SkyCeiling", new Vector3(0f, 16f, 25f), new Vector3(200f, 1f, 200f), logic);
            Kit.DestroyHit(ceiling, "KhomLoi(Clone)", null, destroyOther: true);
        }

        void Scenery()
        {
            Blocks.KillVolume(logic, new Vector3(0f, -30f, 25f), new Vector3(400f, 1f, 400f));
            for (int i = 0; i < 14; i++)
            {
                float a = i * 0.9f;
                Kit.Model(i % 2 == 0 ? "Cloud_A" : "Cloud_B", new Vector3(Mathf.Cos(a) * (40f + i * 4f), -16f - (i % 3) * 3f,
                          25f + Mathf.Sin(a) * (40f + i * 4f)), decor, i * 33f, Col.None, 3f + (i % 3));
            }
            foreach (var p in new[] { new Vector3(-50f, -4f, 60f), new Vector3(46f, -2f, 58f), new Vector3(-36f, 6f, -20f),
                                      new Vector3(40f, 4f, -10f) })
            {
                Kit.Model("Island_M", p, decor, p.x, Col.None);
                Kit.Model(p.x < 0 ? "Chedi_Small" : "Tree_Bodhi", p, decor, 0f, Col.None, 1.2f);
            }
            Ambient("FX_Stars", new Vector3(0f, 10f, 30f), new Vector3(1.6f, 1f, 1.6f));
            Ambient("FX_Fireflies", new Vector3(0f, 2f, 24f), new Vector3(0.8f, 1f, 0.8f));
            // class candles (create_world package) with CameraFacing flames, on the hub altars
            foreach (var p in new[] { new Vector3(-2.6f, 0f, 36f), new Vector3(2.6f, 0f, 36f), new Vector3(-11f, 0f, 35.4f),
                                      new Vector3(-4f, 0f, 35.4f), new Vector3(-27f, 0f, 21.6f), new Vector3(-23f, 0f, 26.4f),
                                      new Vector3(-2.6f, 4f, 71f), new Vector3(2.6f, 4f, 71f) })
                ClassCandles.Place(decor, p);
            foreach (var p in new[] { new Vector3(-11.4f, 0f, 13f), new Vector3(11.4f, 0f, 13f), new Vector3(-11.4f, 0f, 35f),
                                      new Vector3(11.4f, 0f, 35f) })
            {
                var post = Kit.Model("Pillar_Thai", p, decor, 0f, Col.Box, 0.9f);
                Kit.Model("KhomLanna", new Vector3(0f, 2.9f, 0f), post.transform, 0f, Col.None, 1.3f);
                Kit.Point("Lantern", new Vector3(0f, 2.9f, 0f), post.transform, "#FFA850", 2.6f, 8f, flicker: true);
            }
            Kit.Model("Tung", new Vector3(-4f, 0f, 3.6f), decor, 180f, Col.None);
            Kit.Model("Tung", new Vector3(4f, 0f, 3.6f), decor, 180f, Col.None);
        }

        // ------------------------------------------------------------------------- autopilot route
        void Solution()
        {
            Waypoint("start", new Vector3(0f, 0.5f, 1.5f));
            Waypoint("to kala", new Vector3(0f, 0.5f, 6f));
            Waypoint("kala walk", new Vector3(-6f, 0.5f, 6f));
            Waypoint("gong", new Vector3(-11.6f, 0.5f, 3.4f));
            Waypoint("run west", new Vector3(-18f, 0.5f, 6f));
            Waypoint("moon gate", new Vector3(-24f, 0.5f, 6f));
            Waypoint("flame shot", new Vector3(-29f, 0.5f, 6f));
            Waypoint("well", new Vector3(-29f, 0.5f, 8.3f));
            Waypoint("wait 1", new Vector3(0f, 0.5f, 21f));
            Waypoint("west", new Vector3(-10f, 0.5f, 24f));
            Waypoint("bridge", new Vector3(-17f, 0.5f, 24f));
            Waypoint("seer", new Vector3(-25f, 0.5f, 24f));
            Waypoint("wait 3", new Vector3(-25f, 0.5f, 24f));
            Waypoint("precise path", new Vector3(-29.5f, 0.5f, 24f));
            Waypoint("precise corner 1", new Vector3(-32f, 0.5f, 24f));
            Waypoint("precise corner 2", new Vector3(-32f, 0.5f, 30f));
            Waypoint("precise corner 3", new Vector3(-38f, 0.5f, 30f));
            Waypoint("precise corner 4", new Vector3(-38f, 0.5f, 22f));
            Waypoint("precise end", new Vector3(-43.5f, 0.5f, 22f));
            Waypoint("flame shot", new Vector3(-46f, 0.5f, 21.2f));
            Waypoint("well", new Vector3(-48f, 0.5f, 22.8f));
            Waypoint("wait 1", new Vector3(0f, 0.5f, 21f));
            Waypoint("east", new Vector3(10f, 0.5f, 24f));
            Waypoint("bridge", new Vector3(17f, 0.5f, 24f));
            Waypoint("courtyard", new Vector3(24f, 0.5f, 20f));
            Waypoint("red", new Vector3(26f, 0.5f, 22.6f));
            Waypoint("between", new Vector3(26f, 0.5f, 20.5f));
            Waypoint("gold", new Vector3(28.6f, 0.5f, 26.2f));
            Waypoint("between", new Vector3(26f, 0.5f, 27.6f));
            Waypoint("blue", new Vector3(23.4f, 0.5f, 26.2f));
            Waypoint("flame shot", new Vector3(26f, 0.5f, 24f));
            Waypoint("well", new Vector3(28.6f, 0.5f, 18f));
            Waypoint("wait 4", new Vector3(0f, 0.5f, 24f));
            Waypoint("doors shot", new Vector3(0f, 0.5f, 37.5f));
            Waypoint("through temple", new Vector3(0f, 0.5f, 47f));
            Waypoint("ascent", new Vector3(0f, 2.5f, 56f));
            Waypoint("summit", new Vector3(0f, 4.5f, 64.5f));
            Waypoint("altar", new Vector3(0f, 4.5f, 66.4f));
            Waypoint("wait 6", new Vector3(0f, 4.5f, 66.4f));
        }
    }

    /// <summary>URP copies of the class candle materials + placement of the class candle prefabs.</summary>
    public static class ClassCandles
    {
        const string Dir = "Assets/Session2/Laterns and candles";
        static readonly string[] Sources = { "Candle1", "Candle2_colormap", "Candle3_colormap", "LittleLamp" };

        public static void BuildMaterials()
        {
            foreach (var name in Sources)
            {
                var src = AssetDatabase.LoadAssetAtPath<Material>($"{Dir}/Materials/{name}.mat");
                if (src == null) continue;
                var path = $"{MaterialLibrary.Dir}/Class_{name}.mat";
                var m = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (m == null)
                {
                    m = new Material(Shader.Find("Universal Render Pipeline/Lit"));
                    AssetDatabase.CreateAsset(m, path);
                }
                var emission = src.HasProperty("_EmissionMap") ? src.GetTexture("_EmissionMap") : null;
                MaterialLibrary.SetupLit(m, src.HasProperty("_Color") ? src.GetColor("_Color") : Color.white, 0f, 0.35f, 1f,
                                         emission != null ? Color.white * 1.4f : (Color?)null);
                m.SetTexture("_BaseMap", src.GetTexture("_MainTex"));
                if (emission != null) m.SetTexture("_EmissionMap", emission);
                UnityEditor.BaseShaderGUI.SetMaterialKeywords(m, UnityEditor.Rendering.Universal.ShaderGUI.LitGUI.SetMaterialKeywords);
                EditorUtility.SetDirty(m);
            }
            AssetDatabase.SaveAssets();
        }

        public static void Place(Transform parent, Vector3 pos)
        {
            string[] prefabs = { "Candle1", "Candle2", "Candle3 1" };
            var stand = Kit.Model("Pedestal", pos, parent, 0f, Col.Box, 0.7f);
            for (int i = 0; i < 3; i++)
            {
                var src = AssetDatabase.LoadAssetAtPath<GameObject>($"{Dir}/Prefabs/{prefabs[i]}.prefab");
                var c = (GameObject)PrefabUtility.InstantiatePrefab(src, stand.transform);
                c.transform.localPosition = new Vector3(-0.32f + i * 0.32f, 1.2f, (i % 2) * 0.18f - 0.09f);
                c.transform.localScale = Vector3.one * (3.0f + i * 0.4f) / 0.7f;
                foreach (var r in c.GetComponentsInChildren<MeshRenderer>(true))
                    r.sharedMaterials = r.sharedMaterials.Select(m => m != null && AssetDatabase.LoadAssetAtPath<Material>(
                        $"{MaterialLibrary.Dir}/Class_{m.name}.mat") is Material u ? u : m).ToArray();
            }
            Kit.Point("CandleLight", pos + new Vector3(0f, 1.4f, 0f), parent, "#FFB050", 1.8f, 5f, flicker: true);
        }
    }
}
