using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>
    /// Stage 2 — Naga River at dusk (สายน้ำพญานาคยามสนธยา). Physics and hazards.
    /// Vertical flow: landing (y 0) → naga stairs (y 2) → Garuda wind up the cliff (y 7) → push the Sila stone
    /// onto the heavy plate to hold the floodgate → naga ramps down (y 1.4) → stepping stones through rising
    /// naga fireballs → royal barge ferry → naga drawbridge → shrine altar.
    /// </summary>
    public class Stage2Builder : StageBuilder
    {
        public override string SceneName => SceneNames.Stage2;
        const string P = Blocks.PlayerName;

        protected override void Build()
        {
            Look(new Kit.Look
            {
                sky = "Sky_Dusk", sunHex = "#FFB070", sunIntensity = 1.5f, sunEuler = new Vector3(14f, -118f, 0f),
                ambientSky = "#8A7CB8", ambientEquator = "#E8A080", ambientGround = "#4A3A48", ambientIntensity = 1.1f,
                fogHex = "#D9957E", fogStart = 55f, fogEnd = 230f,
                bloomIntensity = 1.1f, bloomThreshold = 0.9f, contrast = 12f, saturation = 6f,
                colorFilter = "#FFF4EA", vignette = 0.26f, temperature = 6f,
                shadowsHex = "#7A72B8", highlightsHex = "#FFC090", splitBalance = -10f,
            }, "Stage2");
            ui = UIKit.BuildGameUI("Stage 2", "Naga River", "Icon_Flame.png", 0, "NAGA'S BLESSING",
                                   "The river guardians bow to your flame", "stage2_naga_river", "amb_water");
            SpawnPlayer(new Vector3(0f, 0.6f, -1f), new Vector3(0f, 7.6f, -12.5f), new Vector3(-14f, 16f, -24f));

            Landing();
            WindCliff();
            SilaFloodgate();
            Descent();
            FireballCrossing();
            Barge();
            Drawbridge();
            River();
            Scenery();
            Solution();
        }

        void Landing()
        {
            Blocks.Floor("Tile_8x8", level, new Vector3(0f, 0f, 0f));
            Kit.Model("Curb_4", new Vector3(-2f, 0f, -4.1f), level);
            Kit.Model("Curb_4", new Vector3(2f, 0f, -4.1f), level);
            var vista = Kit.Trigger("RiverVista", new Vector3(0f, 2f, 0f), new Vector3(8f, 4f, 8f), logic);
            Kit.Add<HitAndCameraZone>(vista, c => { c.offset = new Vector3(4f, 10.5f, -17f); c.blendTime = 1.4f; });
            // naga stairs: a ramp up to the first terrace, flanked by serpent rails whose heads watch the orb
            Kit.Model("Ramp_4x8", new Vector3(0f, 0f, 8f), level);
            foreach (var x in new[] { -2.35f, 2.35f })
            {
                Kit.Model("NagaBalustrade", new Vector3(x, 0f, 8f), decor, 0f, Col.Mesh);
                var pivot = Kit.Empty("NagaWatcher", new Vector3(x, 0f, 3.6f), decor);
                var head = Kit.Model("NagaHead", Vector3.zero, pivot.transform, 0f, Col.None, 1f, "Head", false);
                pivot.AddComponent<LookAtTarget>().target = playerT; // class script: the naga turns to follow
                Kit.Solid("NeckCol", new Vector3(x, 1f, 3.9f), new Vector3(0.7f, 2f, 0.7f), decor);
            }
            Blocks.Floor("Tile_8x8", level, new Vector3(0f, 2f, 16f));
            Blocks.Checkpoint(level, new Vector3(3f, 2f, 13.4f), new Vector3(0f, 2.1f, 14.2f));
            for (int i = 0; i < 4; i++)
            {
                var side = i % 2 == 0 ? -1f : 1f;
                var post = Kit.Model("Pillar_Thai", new Vector3(side * 5.2f, 0f, 2f + (i / 2) * 6f), decor, 0f, Col.Box, 0.8f);
                var lantern = Kit.Model("KhomLanna", new Vector3(0f, 3.3f, 0f), post.transform, 0f, Col.None, 1.2f / 0.8f);
                Kit.Point("LanternLight", new Vector3(0f, 2.9f, 0f), post.transform, "#FFA850", 2.2f, 7f, flicker: true);
            }
        }

        void WindCliff()
        {
            // the Garuda wind (new mechanic): pushes up and toward the cliff, so the orb climbs the face and tips over
            var vent = Blocks.WindVent(level, new Vector3(0f, 2f, 18.6f), 7.6f);
            var col = Kit.Child(vent, "WindColumn").GetComponent<HitAndAddForce>();
            col.direction = new Vector3(0f, 1f, 0.35f);
            var cliff = Blocks.Floor("Tile_8x8", level, new Vector3(0f, 7f, 24f), 0f, 7f / 0.6f);
            cliff.name = "Cliff";
            Kit.Sign(decor, new Vector3(-2.6f, 2f, 15.4f), 180f, "GARUDA WIND", "Roll in - it lifts you");
            Kit.Model("WindVent", new Vector3(0f, 4.6f, 19.85f), decor, 0f, Col.None, 1.6f).transform.rotation =
                Quaternion.Euler(-90f, 0f, 0f); // emblem on the cliff face
            Blocks.Checkpoint(level, new Vector3(3f, 7f, 21.6f), new Vector3(0f, 7.1f, 22.4f));
        }

        void SilaFloodgate()
        {
            foreach (var x in new[] { -4f, 4f })
                foreach (var z in new[] { 32f, 40f })
                    Blocks.Floor("Tile_8x8", level, new Vector3(x, 7f, z), collider: false);
            Kit.Solid("TerraceCollider", new Vector3(0f, 6.7f, 36f), new Vector3(16f, 0.6f, 16f), level); // seamless
            var zone = Kit.Trigger("PuzzleView", new Vector3(0f, 9f, 35f), new Vector3(16f, 5f, 16f), logic);
            Kit.Add<HitAndCameraZone>(zone, c => { c.offset = new Vector3(0f, 13.5f, -11f); c.blendTime = 1.5f; });
            // channel that guides the stone (left lane)
            foreach (var x in new[] { -6.35f, -1.65f })
                foreach (var z in new[] { 31f, 35f, 39f })
                    Kit.Model("TempleWall_4", new Vector3(x, 7f, z), level, 90f);
            Kit.Model("TempleWall_4", new Vector3(-4f, 7f, 41.6f), level);

            var sila = new GameObject("SilaStone");
            sila.transform.SetParent(level, false);
            sila.transform.localPosition = new Vector3(-4f, 7.81f, 31.6f);
            var rb = sila.AddComponent<Rigidbody>();
            rb.mass = 2f;
            rb.linearDamping = 0.35f;
            rb.angularDamping = 5f;
            rb.constraints = RigidbodyConstraints.FreezeRotation;
            rb.collisionDetectionMode = CollisionDetectionMode.Continuous;
            var bc = sila.AddComponent<BoxCollider>();
            bc.size = Vector3.one * 1.6f;
            bc.sharedMaterial = Blocks.PM("PM_Stone", 0.07f, 0.09f, 0f, PhysicsMaterialCombine.Minimum);
            sila.AddComponent<Respawnable>().dropHeight = 0.1f;
            Kit.Model("SilaStone", Vector3.zero, sila.transform, 0f, Col.None, 1f, "Visual", false);

            // heavy plate (class HitAndPlayAnimation): gate opens while the stone sits on it, closes when it leaves
            // no collider, so the stone slides on the terrace collider (top y 7.0) with no lip to catch on; the 0.12 m plate
            // sits with its top 1.5 cm above the paving so its teal ring shows (at y 6.87 it was hidden under the tiles)
            var plate = Blocks.Plate(level, new Vector3(-4f, 6.895f, 39.4f), "HeavyPlate", solid: false);
            // the dusk grade bleaches the shared Glow_Teal to white on pale paving; a deeper teal keeps the target readable
            Kit.SwapMaterial(plate.transform.parent.gameObject, "Glow_Teal", "Glow_TealDeep");
            var gate = Kit.Model("Floodgate", new Vector3(4f, 7f, 43.6f), level, 0f, Col.None, 1f, "Floodgate");
            var frame = Kit.Child(gate, "Floodgate_Frame").gameObject;
            Kit.AddColliders(frame, Col.Mesh);
            var panel = Kit.Child(gate, "Floodgate_Panel").gameObject;
            var pc = panel.AddComponent<BoxCollider>();
            pc.size = new Vector3(4.4f, 3.4f, 0.4f);
            pc.center = new Vector3(0f, 1.7f, 0f);
            Kit.Kinematic(panel);
            var anim = Kit.LegacyAnim(panel, false, "Floodgate_Open", "Floodgate_Close");
            Kit.PlayAnim(plate, "SilaStone", anim, "Floodgate_Open", "Floodgate_Close");
            Kit.Fx(plate, "SilaStone", "FX_Door", panel.transform);
            // a soft teal pool: close and bright, it washed the plate out to white and hid its teal ring
            Kit.Point("PlateGlow", new Vector3(-4f, 8.6f, 39.4f), level, "#4FF0DC", 0.9f, 5f);
            // tall walls either side of the gate: the floodgate is the only way on
            var wall = Kit.Model("TempleWall_4", new Vector3(-1.2f, 7f, 43.7f), level, 0f, Col.Mesh, 1f);
            wall.transform.localScale = new Vector3(1.05f, 3.2f, 1f);
            var wall2 = Kit.Model("TempleWall_4", new Vector3(-5.4f, 7f, 43.7f), level, 0f, Col.Mesh, 1f);
            wall2.transform.localScale = new Vector3(1.05f, 3.2f, 1f);
            var wall3 = Kit.Model("TempleWall_4", new Vector3(7.6f, 7f, 43.7f), level, 0f, Col.Mesh, 1f);
            wall3.transform.localScale = new Vector3(0.36f, 3.2f, 1f);

            // reset switch: the class HitAndSetTransform puts the stone back at its start
            Blocks.LotusSwitch(level, new Vector3(-2.6f, 7f, 25.2f), out var reset);
            Kit.SetTransform(reset, P, sila.transform, false, new Vector3(-4f, 7.81f, 31.6f), Vector3.zero);
            Kit.Fx(reset, P, "FX_Magic", sila.transform);
            Kit.Sign(decor, new Vector3(2.6f, 7f, 25.6f), 180f, "HEAVY STONE", "Push it onto the plate");
            Kit.Sign(decor, new Vector3(-6.2f, 7f, 25.6f), 180f, "LOTUS", "Returns the stone");
        }

        void Descent()
        {
            foreach (var (z, y) in new[] { (48.0f, 4.2f), (56.0f, 1.4f) })
            {
                Kit.Model("Ramp_4x8_Steep", new Vector3(4f, y, z), level, 180f);
                foreach (var x in new[] { 1.65f, 6.35f })
                    Kit.Model("NagaBalustrade", new Vector3(x, y, z), decor, 180f, Col.Mesh, 1f);
            }
            Blocks.Floor("Tile_4x8", level, new Vector3(4f, 1.4f, 64.0f));
            Blocks.Checkpoint(level, new Vector3(5.6f, 1.4f, 66.8f), new Vector3(4f, 1.5f, 65.6f));
            Kit.Sign(decor, new Vector3(1.0f, 1.4f, 62.6f), 160f, "NAGA FIREBALLS", "Watch the glow, then jump");
        }

        void FireballCrossing()
        {
            // big stones, short hops: the challenge is timing the fireballs, not the jumps (kept gentle for grading)
            var stones = new[] { new Vector3(4f, 1.4f, 70.4f), new Vector3(2.8f, 1.4f, 74.0f), new Vector3(4.2f, 1.4f, 77.6f),
                                 new Vector3(3.0f, 1.4f, 81.2f) };
            for (int i = 0; i < stones.Length; i++)
                Kit.Model("StepStone", stones[i], level, i * 70f, Col.Mesh, 1.3f, "StepStone" + (i + 1));
            Blocks.Floor("Tile_4x8", level, new Vector3(3.5f, 1.4f, 88.4f));
            // class HitAndClone: while the orb is in the crossing, each emitter launches a fireball on its own rhythm
            var zone = Kit.Trigger("FireballZone", new Vector3(3.5f, 4f, 73f), new Vector3(16f, 10f, 26f), logic); // starts on the landing
            // vents at the gap centres, ~1.9 m from where the orb stands on each stone
            // a gauntlet: vents beside the path frame it; one slow vent on the line is the timing beat
            var emitters = new[] { (new Vector3(0.6f, -0.55f, 72.2f), 3.1f), (new Vector3(6.4f, -0.55f, 73.6f), 3.6f),
                                   (new Vector3(3.5f, -0.55f, 75.8f), 6.5f), (new Vector3(0.8f, -0.55f, 78.6f), 3.4f),
                                   (new Vector3(6.3f, -0.55f, 80.4f), 2.9f) };
            var fireball = Blocks.PrefabAt("NagaFireball");
            for (int i = 0; i < emitters.Length; i++)
            {
                var e = Kit.Empty("Emitter" + (i + 1), emitters[i].Item1, logic);
                Kit.Clone(zone, P, fireball, e.transform, e.transform, repeat: true, interval: emitters[i].Item2,
                          cancelWhenExit: true);
                Kit.Point("EmitterGlow", emitters[i].Item1 + Vector3.up * 0.4f, decor, "#FF6A2A", 1.2f, 3.5f, flicker: true);
            }
            // class HitAndDestroy: the sky ceiling removes spent fireballs (destroySelf = destroy the arriving clone)
            var ceiling = Kit.Trigger("FireCeiling", new Vector3(3.5f, 10f, 76f), new Vector3(40f, 1f, 40f), logic);
            Kit.DestroyHit(ceiling, "NagaFireball(Clone)", null, destroyOther: true);
            Ambient("FX_Embers", new Vector3(3.5f, 0f, 76f), new Vector3(0.6f, 1f, 0.7f));
        }

        void Barge()
        {
            Kit.Model("Ramp_4x8", new Vector3(3.5f, 0.2f, 96.4f), level, 180f).transform.localScale = new Vector3(1f, 0.6f, 1f);
            Blocks.Floor("Tile_4x8", level, new Vector3(4.9f, 0.2f, 104.4f));
            Blocks.Checkpoint(level, new Vector3(3.3f, 0.2f, 107.6f), new Vector3(4.6f, 0.3f, 103f));
            Kit.Sign(decor, new Vector3(1.6f, 0.2f, 101.4f), 160f, "ROYAL BARGE", "Board through a gap");
            // the Suphannahong barge ferries back and forth on a looping legacy clip
            var anchor = Kit.Empty("BargeAnchor", new Vector3(8.6f, -0.55f, 104.4f), level);
            var pivot = Kit.Empty("BargePivot", Vector3.zero, anchor.transform);
            Kit.Model("RoyalBarge", Vector3.zero, pivot.transform, 0f, Col.Mesh, 1f, "RoyalBarge", false);
            // full rail on the river side: board and leave only from the dock side
            Kit.Solid("RiverSideRail", new Vector3(1.25f, 1.1f, 0f), new Vector3(0.2f, 1.2f, 11f), pivot.transform);
            Kit.Kinematic(pivot);
            Kit.LegacyAnim(pivot, true, "Barge_Ferry");
            Kit.Point("BargeLamp", new Vector3(0f, 3.6f, -6.2f), pivot.transform, "#FFC060", 2.5f, 8f, flicker: true);
            Blocks.Floor("Tile_4x8", level, new Vector3(4.9f, 0.2f, 122.4f));
        }

        void Drawbridge()
        {
            Blocks.Floor("Tile_8x8", level, new Vector3(4.9f, 0.2f, 130.4f));
            Blocks.Checkpoint(level, new Vector3(1.6f, 0.2f, 127.4f), new Vector3(4.6f, 0.3f, 127.6f));
            var pivot = Kit.Empty("DrawbridgePivot", new Vector3(7.0f, 0.2f, 134.6f), level);
            pivot.transform.localRotation = Quaternion.Euler(-90f, 0f, 0f); // standing upright = closed
            var bridge = Kit.Model("Bridge_Naga", new Vector3(0f, 0f, 7f), pivot.transform, 0f, Col.Mesh, 1f, "Bridge", false);
            bridge.transform.localScale = new Vector3(1f, 1f, 1.4f);
            Kit.Kinematic(pivot);
            var anim = Kit.LegacyAnim(pivot, false, "Drawbridge_Lower");
            Blocks.LotusSwitch(level, new Vector3(2.4f, 0.2f, 131.4f), out var sw);
            Kit.PlayAnim(sw, P, anim, "Drawbridge_Lower");
            Kit.Fx(sw, P, "FX_Magic", pivot.transform);
            Kit.Fx(sw, P, "FX_Door", pivot.transform);
            Kit.ShowHide(sw, P, sw, show: false); // one-shot, last
            Kit.Sign(decor, new Vector3(1.2f, 0.2f, 128.8f), 165f, "NAGA BRIDGE", "Wake it with the lotus");

            Kit.Model("Platform_Round", new Vector3(7.0f, 0.2f, 151.8f), level);
            foreach (var x in new[] { 4.3f, 9.7f })
            {
                var pv = Kit.Empty("NagaWatcher", new Vector3(x, 0.2f, 150.0f), decor);
                Kit.Model("NagaHead", Vector3.zero, pv.transform, 0f, Col.None, 1.2f, "Head", false);
                pv.AddComponent<LookAtTarget>().target = playerT;
                Kit.Solid("NeckCol", new Vector3(x, 1.2f, 150.3f), new Vector3(0.8f, 2.4f, 0.8f), decor);
            }
            Blocks.Altar(level, new Vector3(7.0f, 0.2f, 151.8f), ui, SceneNames.Stage3, new Vector3(90f, -60f, 0f));
            Kit.Model("Island_M", new Vector3(7f, -0.6f, 164f), decor, 0f, Col.None);
            Kit.Model("Sala", new Vector3(7f, -0.6f, 164f), decor, 180f, Col.None, 1.4f);
            Kit.Model("Chedi_Small", new Vector3(1f, -0.6f, 161f), decor, 0f, Col.None, 1.2f);
            Kit.Model("Chedi_Small", new Vector3(13f, -0.6f, 161f), decor, 0f, Col.None, 1.2f);
        }

        void River()
        {
            Blocks.Water(level, new Vector3(0f, -0.55f, 80f), new Vector2(200f, 280f), "Water_Dusk",
                         new Vector2(-0.03f, 0.008f));
            Blocks.KillVolume(logic, new Vector3(0f, -1.6f, 80f), new Vector3(260f, 1f, 320f));
            // krathongs drift down the river on three desynchronised loops
            var rnd = new System.Random(3);
            string[] clips = { "Krathong_Drift_A", "Krathong_Drift_B", "Krathong_Drift_C" };
            for (int i = 0; i < 18; i++)
            {
                float z = -6f + i * 9f + (float)rnd.NextDouble() * 4f;
                var anchor = Kit.Empty("Krathong", new Vector3(0f, -0.5f, z), decor);
                var drift = Kit.Empty("Drift", Vector3.zero, anchor.transform);
                Kit.LegacyAnim(drift, true, clips[i % 3]);
                Kit.Model("Krathong", Vector3.zero, drift.transform, (float)rnd.NextDouble() * 360f, Col.None, 1.3f);
                if (i % 3 == 0)
                    Kit.Point("CandleLight", new Vector3(0f, 0.6f, 0f), drift.transform, "#FFB060", 1.2f, 3f, flicker: true);
            }
        }

        void Scenery()
        {
            Kit.Model("Island_L", new Vector3(-40f, 4f, 60f), decor, 30f, Col.None);
            Kit.Model("Tree_Bodhi", new Vector3(-40f, 4f, 60f), decor, 0f, Col.None, 1.5f);
            Kit.Model("Island_M", new Vector3(36f, 9f, 40f), decor, 0f, Col.None);
            Kit.Model("Sala", new Vector3(36f, 9f, 40f), decor, 200f, Col.None);
            Kit.Model("Island_S", new Vector3(30f, 14f, 100f), decor, 0f, Col.None);
            Kit.Model("Chedi_Small", new Vector3(30f, 14f, 100f), decor, 0f, Col.None);
            Kit.Model("Island_M", new Vector3(-30f, 6f, 120f), decor, 60f, Col.None, 1.2f);
            Kit.Model("Bamboo_Clump", new Vector3(-30f, 6f, 120f), decor, 0f, Col.None, 1.4f);
            for (int i = 0; i < 6; i++)
                Kit.Model(i % 2 == 0 ? "Cloud_A" : "Cloud_B", new Vector3(-45f + i * 18f, 22f + (i % 3) * 5f, 30f + i * 25f),
                          decor, i * 40f, Col.None, 1.8f);
            foreach (var z in new[] { 30f, 75f, 120f })
                Ambient("FX_Fireflies", new Vector3(4f, 4f, z));
            foreach (var p in new[] { new Vector3(-6f, 0f, 30f), new Vector3(12f, 0f, 60f), new Vector3(-4f, 0f, 92f),
                                      new Vector3(14f, 0f, 116f) })
            {
                Kit.Model("Rock_C", p + Vector3.down * 0.8f, decor, p.z * 3f, Col.None, 1.3f);
                Kit.Model("Reeds", p + new Vector3(1.6f, -0.6f, 0.8f), decor, 0f, Col.None);
            }
            Kit.Model("Tung", new Vector3(-3.4f, 7f, 22f), decor, 180f, Col.None);
            Kit.Model("Tung", new Vector3(7.2f, 7f, 30f), decor, 180f, Col.None);
            Kit.Model("Tung", new Vector3(0.6f, 0.2f, 126f), decor, 180f, Col.None);
        }

        void Solution()
        {
            Waypoint("start", new Vector3(0f, 0.5f, 1f));
            Waypoint("ramp bottom", new Vector3(0f, 0.5f, 4.4f));
            Waypoint("ramp top", new Vector3(0f, 2.5f, 12.8f));
            Waypoint("terrace", new Vector3(0f, 2.5f, 15.4f));
            Waypoint("vent", new Vector3(0f, 2.5f, 18.4f));
            Waypoint("plateau shot", new Vector3(0f, 7.5f, 22.6f));
            Waypoint("behind stone", new Vector3(-4f, 7.5f, 28.8f));
            Waypoint("push", new Vector3(-4f, 7.5f, 38.2f));
            Waypoint("wait 2", new Vector3(-4f, 7.5f, 37.6f));
            Waypoint("back", new Vector3(-4f, 7.5f, 33.5f));
            Waypoint("channel exit", new Vector3(-4f, 7.5f, 28.0f));
            Waypoint("cross lanes", new Vector3(0.6f, 7.5f, 28.0f));
            Waypoint("right lane", new Vector3(4f, 7.5f, 34f));
            Waypoint("gate shot", new Vector3(4f, 7.5f, 42.4f));
            Waypoint("through gate", new Vector3(4f, 7.5f, 45.6f));
            Waypoint("ramp 1", new Vector3(4f, 5.3f, 50.1f));
            Waypoint("ramp 2", new Vector3(4f, 2.4f, 58.1f));
            Waypoint("landing", new Vector3(4f, 1.9f, 64.4f));
            Waypoint("jump", new Vector3(4f, 1.9f, 66.6f));
            Waypoint("stone 1", new Vector3(4.22f, 1.9f, 69.74f));
            Waypoint("jump", new Vector3(3.78f, 1.9f, 71.06f));
            Waypoint("stone 2", new Vector3(2.55f, 1.9f, 73.35f));
            Waypoint("jump", new Vector3(3.05f, 1.9f, 74.65f));
            Waypoint("stone 3", new Vector3(4.42f, 1.9f, 76.94f));
            Waypoint("jump", new Vector3(3.98f, 1.9f, 78.26f));
            Waypoint("stone 4", new Vector3(2.94f, 1.9f, 80.50f));
            Waypoint("jump", new Vector3(3.06f, 1.9f, 81.90f));
            Waypoint("far bank", new Vector3(3.5f, 1.9f, 87f));
            Waypoint("dock ramp", new Vector3(3.5f, 1.2f, 96.4f));
            Waypoint("dock", new Vector3(5.0f, 0.7f, 105.9f));
            Waypoint("board", new Vector3(8.2f, 0.7f, 106.0f));
            Waypoint("ride 12", new Vector3(8.5f, 0.7f, 104.6f));
            Waypoint("exit gap", new Vector3(8.1f, 0.7f, 124.0f));
            Waypoint("exit shot", new Vector3(5.2f, 0.7f, 124.0f));
            Waypoint("platform", new Vector3(4.6f, 0.7f, 128.4f));
            Waypoint("switch", new Vector3(2.4f, 0.7f, 131.4f));
            Waypoint("wait 3", new Vector3(5.6f, 0.7f, 132.6f));
            Waypoint("bridge start", new Vector3(7.0f, 0.7f, 135.6f));
            Waypoint("bridge", new Vector3(7.0f, 0.7f, 143f));
            Waypoint("altar", new Vector3(7.0f, 0.7f, 149.4f));
            Waypoint("wait 6", new Vector3(7.0f, 0.7f, 149.4f));
        }
    }
}
