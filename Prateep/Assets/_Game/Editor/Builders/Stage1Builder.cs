using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>
    /// Stage 1 — Lotus Dawn (สระบัวยามรุ่ง). Teaches roll, jump, switch, collect and the AND-gate seals.
    /// Layout runs along +Z: landing (z 0) → jump (z 13) → lotus pads → gong platform (z 40)
    /// → rising bridge → jewel garden (z 54–78) → sealed gate → Prateep altar (z 89).
    /// </summary>
    public class Stage1Builder : StageBuilder
    {
        public override string SceneName => SceneNames.Stage1;

        protected override void Build()
        {
            Look(new Kit.Look
            {
                sky = "Sky_Dawn", sunHex = "#FFE0BC", sunIntensity = 1.75f, sunEuler = new Vector3(34f, -128f, 0f),
                ambientSky = "#B9D6F2", ambientEquator = "#F6CDB8", ambientGround = "#8E7E70", ambientIntensity = 1.05f,
                fogHex = "#F4D6C4", fogStart = 70f, fogEnd = 280f,
                bloomIntensity = 0.85f, bloomThreshold = 0.95f, postExposure = -0.05f, contrast = 14f, saturation = 20f,
                colorFilter = "#FFF6EE", vignette = 0.22f, temperature = 6f,
                shadowsHex = "#9FB8E0", highlightsHex = "#FFD9B0", splitBalance = -10f,
            }, "Stage1");

            ui = UIKit.BuildGameUI("Stage 1", "Lotus Dawn", "Icon_Jewel.png", 3, "LAMP LIT",
                                   "The first light of Himmapan returns", "stage1_lotus_dawn", "amb_water");
            SpawnPlayer(new Vector3(0f, 0.6f, -1f), new Vector3(0f, 7.2f, -12f), new Vector3(0f, 18f, -30f));

            Landing();
            JumpAndPads();
            GongAndBridge(out var bridgeAnim);
            Garden(out var seals);
            GateAndAltar(seals);
            Water();
            Scenery();
            Solution();
        }

        // ----------------------------------------------------------------------- A. landing + path
        void Landing()
        {
            Blocks.Floor("Tile_8x8", level, new Vector3(0f, 0f, 0f));
            Blocks.Floor("Tile_4x8", level, new Vector3(0f, 0f, 8f));
            // curbs keep the orb on the landing while the player learns to roll
            Kit.Model("Curb_4", new Vector3(-2f, 0f, -4.1f), level);
            Kit.Model("Curb_4", new Vector3(2f, 0f, -4.1f), level);
            foreach (var x in new[] { -4.1f, 4.1f })
                foreach (var z in new[] { -2f, 2f })
                    Kit.Model("Curb_4", new Vector3(x, 0f, z), level, 90f);
            foreach (var x in new[] { -2.1f, 2.1f })
                Kit.Model("Curb_4", new Vector3(x, 0f, 6.5f), level, 90f);
            Blocks.ArrowGuide(level, new Vector3(0f, 0f, 5.6f));
            Blocks.ArrowGuide(level, new Vector3(0f, 0f, 9.4f));
            Kit.Model("HongsaPole", new Vector3(-3.3f, 0f, 3.3f), decor, 180f, Col.Box);
            Kit.Model("HongsaPole", new Vector3(3.3f, 0f, 3.3f), decor, 180f, Col.Box);
            Blocks.Floor("Tile_2x2", level, new Vector3(3.2f, 0f, 1.2f));
            Kit.Sign(decor, new Vector3(5.2f, 0f, 1.5f), 180f, "ROLL", "WASD / Arrow keys");
        }

        // ----------------------------------------------------------------------- B/C. jump + lotus pads
        void JumpAndPads()
        {
            Blocks.Floor("Tile_2x2", level, new Vector3(-3.2f, 0f, 10.5f));
            Kit.Sign(decor, new Vector3(-3.2f, 0f, 10.9f), 180f, "JUMP", "Press Space");
            Blocks.Floor("Tile_4x4", level, new Vector3(0f, 0f, 16.5f));       // 2.5 m water gap before it
            Blocks.Checkpoint(level, new Vector3(1.5f, 0f, 17.8f), new Vector3(0f, 0.1f, 16.2f));
            var pads = new[] { new Vector3(-1.2f, 0f, 21.2f), new Vector3(1.4f, 0f, 24.6f), new Vector3(-1.0f, 0f, 28.0f),
                               new Vector3(1.2f, 0f, 31.4f), new Vector3(0f, 0f, 34.8f) };
            float[] spins = { 30f, 150f, 260f, 80f, 200f };
            for (int i = 0; i < pads.Length; i++)
                Kit.Model("LotusPad", pads[i], level, spins[i], Col.Mesh, 1f, "LotusPad" + (i + 1));
            // decorative small pads that gently bob on the water (legacy loop clip)
            var rnd = new System.Random(7);
            for (int i = 0; i < 16; i++)
            {
                var p = new Vector3((float)(rnd.NextDouble() * 18 - 9), -0.52f, (float)(rnd.NextDouble() * 22 + 14));
                if (Mathf.Abs(p.x) < 3.2f) p.x = Mathf.Sign(p.x + 0.01f) * (3.2f + Mathf.Abs(p.x));
                var spot = Kit.Empty("FloatingPad", p, decor, (float)(rnd.NextDouble() * 360));
                var bob = Kit.Empty("Bob", Vector3.zero, spot.transform);
                Kit.LegacyAnim(bob, true, "Bob_Water");
                Kit.Model("LotusPad_Small", Vector3.zero, bob.transform, 0f, Col.None, 0.8f + (float)rnd.NextDouble() * 0.6f);
                if (i % 3 == 0)
                    Kit.Model("LotusBud", new Vector3(0.2f, 0f, 0.1f), bob.transform, 0f, Col.None, 1.1f);
            }
            foreach (var p in new[] { new Vector3(-7f, -0.6f, 2f), new Vector3(-6.2f, -0.6f, 9f), new Vector3(6.6f, -0.6f, 5f),
                                      new Vector3(7.2f, -0.6f, 11f), new Vector3(-5.5f, -0.6f, 20f), new Vector3(5.8f, -0.6f, 27f),
                                      new Vector3(-5.2f, -0.6f, 31f), new Vector3(5f, -0.6f, 36f) })
                Blocks.LotusWatcher(decor, p, playerT, 1.25f);
        }

        // ----------------------------------------------------------------------- D. gong + bridge
        void GongAndBridge(out Animation bridgeAnim)
        {
            Kit.Model("Platform_Round", new Vector3(0f, 0f, 40.6f), level);
            Blocks.Checkpoint(level, new Vector3(-2.3f, 0f, 39.0f), new Vector3(0f, 0.1f, 39.2f));
            Kit.Sign(decor, new Vector3(2.1f, 0f, 39.4f), 160f, "STRIKE THE GONG", "Roll into it");
            var gong = Blocks.Gong(level, new Vector3(-1.3f, 0f, 42.3f), 180f, out var strike);
            gong.transform.localScale = Vector3.one * 0.85f;

            var anchor = Kit.Empty("BridgeAnchor", new Vector3(1.4f, 0f, 48.6f), level);
            var pivot = Kit.Empty("BridgePivot", new Vector3(0f, -3.2f, 0f), anchor.transform); // starts under water
            Kit.Model("Bridge_Wood", Vector3.zero, pivot.transform, 0f, Col.Mesh, 1f, "Bridge", false);
            Kit.Kinematic(pivot);
            bridgeAnim = Kit.LegacyAnim(pivot, false, "Bridge_Rise");
            // class Condition/Action: gong strike -> raise the bridge, splash, then the strike zone hides itself
            Kit.PlayAnim(strike, Blocks.PlayerName, bridgeAnim, "Bridge_Rise");
            Kit.Fx(strike, Blocks.PlayerName, "FX_Splash", pivot.transform);
            Kit.ShowHide(strike, Blocks.PlayerName, strike, show: false); // one-shot (must stay last)
        }

        // ----------------------------------------------------------------------- E. jewel garden
        void Garden(out GameObject[] seals)
        {
            foreach (var x in new[] { -8f, 0f, 8f })
                foreach (var z in new[] { 57.6f, 65.6f, 73.6f })
                    Blocks.Floor("Tile_8x8", level, new Vector3(x, 0f, z));
            foreach (var z in new[] { 57.6f, 65.6f, 73.6f })
            {
                Kit.Model("TempleWall_4", new Vector3(-12.2f, 0f, z - 2f), level, 90f);
                Kit.Model("TempleWall_4", new Vector3(12.2f, 0f, z + 2f), level, 90f);
            }
            Kit.Model("TempleWall_4", new Vector3(-8f, 0f, 53.4f), level);
            Kit.Model("TempleWall_4", new Vector3(8f, 0f, 53.4f), level);
            Blocks.Checkpoint(level, new Vector3(-2.6f, 0f, 55.4f), new Vector3(0f, 0.1f, 56.2f));
            var zone = Kit.Trigger("GardenView", new Vector3(0f, 2f, 65.6f), new Vector3(24f, 6f, 24f), logic);
            Kit.Add<HitAndCameraZone>(zone, c => { c.offset = new Vector3(0f, 12.5f, -12.5f); c.blendTime = 1.6f; });

            // seals on the gate (built here so jewels can reference them)
            var gate = Kit.Group("Gate", level);
            seals = new[]
            {
                Blocks.Seal(gate, new Vector3(0f, 0f, 79.2f), "Blue", -1.05f),
                Blocks.Seal(gate, new Vector3(0f, 0f, 79.6f), "Green", 0f),
                Blocks.Seal(gate, new Vector3(0f, 0f, 80.0f), "Pink", 1.05f),
            };

            // Jewel 1: on the main path
            Blocks.Jewel(level, new Vector3(3.5f, 1.1f, 59.5f), "Blue", seals[0], ui.litIcons[0]);
            Blocks.ArrowGuide(level, new Vector3(0f, 0f, 57f));
            // Jewel 2: on a raised terrace reached by two jumps (0.8 m steps)
            Blocks.Floor("Tile_4x4", level, new Vector3(8f, 0.8f, 62f), 0f, 0.8f / 0.6f);
            Blocks.Floor("Tile_4x4", level, new Vector3(8f, 1.6f, 66f), 0f, 1.6f / 0.6f);
            Blocks.Jewel(level, new Vector3(8f, 2.7f, 66.5f), "Green", seals[1], ui.litIcons[1]);
            Kit.Sign(decor, new Vector3(4.6f, 0f, 61.2f), 200f, "UP THE TERRACE", "Jump step by step");
            // Jewel 3: in a bamboo alcove behind a secret wall opened by the pink lotus switch
            var secret = Kit.Model("Bamboo_Wall", new Vector3(-9f, 0f, 68.2f), level, 0f, Col.None, 1f, "SecretBambooWall");
            secret.transform.localScale = new Vector3(1.3f, 1.45f, 1f);
            Kit.Solid("WallCollider", new Vector3(0f, 1.9f, 0f), new Vector3(4.2f, 3.8f, 0.5f), secret.transform);
            foreach (var z in new[] { 70.2f, 74.2f })
            {
                var w = Kit.Model("Bamboo_Wall", new Vector3(-6.9f, 0f, z), level, 90f, Col.None);
                w.transform.localScale = new Vector3(1f, 1.45f, 1f);
                Kit.Solid("WallCollider", new Vector3(0f, 1.9f, 0f), new Vector3(4.2f, 3.8f, 0.5f), w.transform);
            }
            var back = Kit.Model("Bamboo_Wall", new Vector3(-9f, 0f, 77.3f), level, 0f, Col.None);
            back.transform.localScale = new Vector3(1.5f, 1.45f, 1f);
            Kit.Solid("WallCollider", new Vector3(0f, 1.9f, 0f), new Vector3(4.2f, 3.8f, 0.5f), back.transform);
            Blocks.Jewel(level, new Vector3(-9.5f, 1.1f, 73.5f), "Pink", seals[2], ui.litIcons[2]);
            Blocks.LotusSwitch(level, new Vector3(-4.2f, 0f, 63.2f), out var sw);
            Kit.Fx(sw, Blocks.PlayerName, "FX_Click", sw.transform);
            Kit.Fx(sw, Blocks.PlayerName, "FX_Magic", secret.transform);
            Kit.ShowHide(sw, Blocks.PlayerName, secret, show: false);
            Kit.ShowHide(sw, Blocks.PlayerName, sw, show: false); // one-shot, last
            Kit.Sign(decor, new Vector3(-4.4f, 0f, 60.4f), 165f, "PINK LOTUS", "Opens hidden ways");

            Kit.Model("Sala", new Vector3(8f, 0f, 73.5f), decor, 180f, Col.Mesh);
            Kit.Model("Tree_Bodhi", new Vector3(-9f, 0f, 59.5f), decor, 30f, Col.None);
            Kit.Solid("TrunkCol", new Vector3(-9f, 1.5f, 59.5f), new Vector3(1.2f, 3f, 1.2f), decor);
            Kit.Model("Tree_Frangipani", new Vector3(10.2f, 0f, 56.4f), decor, 0f, Col.None);
            Kit.Model("Tree_Frangipani", new Vector3(3.2f, 0f, 75.6f), decor, 140f, Col.None);
            foreach (var p in new[] { new Vector3(-5.4f, 0f, 76f), new Vector3(10.6f, 0f, 69f), new Vector3(-10.6f, 0f, 63.4f) })
                Kit.Model("Bush", p, decor, p.x * 20f, Col.None);
            for (int i = 0; i < 10; i++)
                Kit.Model("Grass_Tuft", new Vector3(-11f + i * 2.4f, 0f, 54.3f + (i % 3) * 0.3f), decor, i * 37f, Col.None);
        }

        // ----------------------------------------------------------------------- F. gate + altar
        void GateAndAltar(GameObject[] seals)
        {
            Kit.Model("SumPratu", new Vector3(0f, 0f, 79.6f), level, 0f, Col.Mesh);
            Blocks.Floor("Tile_4x8", level, new Vector3(0f, 0f, 81.6f));
            Kit.Model("Platform_Round", new Vector3(0f, 0f, 88.6f), level);
            // bamboo groves either side of the gate so the seals cannot be bypassed
            foreach (var side in new[] { -1f, 1f })
            {
                Kit.Solid("GroveWall", new Vector3(side * 7.5f, 3f, 79.6f), new Vector3(9.2f, 6f, 2f), level);
                for (int i = 0; i < 4; i++)
                    Kit.Model("Bamboo_Clump", new Vector3(side * (4.0f + i * 2.3f), 0f, 79.4f + (i % 2) * 0.6f), decor,
                              i * 70f, Col.None);
                Kit.Model("HongsaPole", new Vector3(side * 2.4f, 0f, 77.2f), decor, 180f, Col.Box);
            }
            Blocks.Checkpoint(level, new Vector3(1.6f, 0f, 83.6f), new Vector3(0f, 0.1f, 83.2f));
            Blocks.Altar(level, new Vector3(0f, 0f, 88.6f), ui, SceneNames.Stage2, new Vector3(80f, -60f, 0f));
            Kit.Model("Island_M", new Vector3(0f, -0.6f, 100f), decor, 20f, Col.None);
            Kit.Model("Chedi_Large", new Vector3(0f, -0.6f, 100f), decor, 0f, Col.None);
            foreach (var x in new[] { -4.5f, 4.5f })
                Kit.Model("Chedi_Small", new Vector3(x, -0.6f, 97f), decor, 0f, Col.None);
        }

        // ----------------------------------------------------------------------- G. water + kill volume
        void Water()
        {
            Blocks.Water(level, new Vector3(0f, -0.55f, 45f), new Vector2(160f, 200f), "Water_Dawn");
            Blocks.KillVolume(logic, new Vector3(0f, -1.6f, 45f), new Vector3(220f, 1f, 260f));
        }

        // ----------------------------------------------------------------------- H. scenery + ambience
        void Scenery()
        {
            Kit.Model("Island_L", new Vector3(-48f, 6f, 70f), decor, 0f, Col.None);
            Kit.Model("Tree_Bodhi", new Vector3(-48f, 6f, 70f), decor, 0f, Col.None, 1.6f);
            Kit.Model("Island_M", new Vector3(42f, 10f, 46f), decor, 60f, Col.None);
            Kit.Model("Chedi_Small", new Vector3(42f, 10f, 46f), decor, 0f, Col.None, 1.4f);
            Kit.Model("Island_S", new Vector3(30f, 18f, 110f), decor, 0f, Col.None);
            Kit.Model("Island_S", new Vector3(-26f, 14f, 120f), decor, 90f, Col.None, 1.3f);
            var clouds = new[] { new Vector3(-30f, 22f, 40f), new Vector3(26f, 26f, 80f), new Vector3(-10f, 30f, 130f),
                                 new Vector3(40f, 20f, 10f), new Vector3(-44f, 18f, 110f) };
            for (int i = 0; i < clouds.Length; i++)
                Kit.Model(i % 2 == 0 ? "Cloud_A" : "Cloud_B", clouds[i], decor, i * 50f, Col.None, 1.6f + i * 0.2f);
            foreach (var z in new[] { 10f, 45f, 70f, 92f })
                Ambient("FX_GoldDust", new Vector3(0f, 3f, z));
            Ambient("FX_Petals", new Vector3(0f, 8f, 50f), new Vector3(1.6f, 1f, 2.4f));
            Kit.Model("Reeds", new Vector3(-4.6f, -0.6f, 13f), decor, 0f, Col.None);
            Kit.Model("Reeds", new Vector3(4.4f, -0.6f, 15f), decor, 90f, Col.None);
            Kit.Model("Reeds", new Vector3(-3.8f, -0.6f, 37f), decor, 30f, Col.None);
            Kit.Model("Reeds", new Vector3(4.2f, -0.6f, 45f), decor, 70f, Col.None);
            Kit.Model("Rock_A", new Vector3(-6f, -0.8f, 44f), decor, 10f, Col.None);
            Kit.Model("Rock_C", new Vector3(7f, -0.9f, 20f), decor, 70f, Col.None);
        }

        // ----------------------------------------------------------------------- autopilot route
        void Solution()
        {
            Waypoint("start", new Vector3(0f, 0.5f, 2f));
            Waypoint("run", new Vector3(0f, 0.5f, 11.2f));
            Waypoint("jump", new Vector3(0f, 0.5f, 12.2f));
            Waypoint("land", new Vector3(0f, 0.5f, 17.4f));
            Waypoint("jump", new Vector3(-0.4f, 0.5f, 18.3f));
            Waypoint("pad1", new Vector3(-1.2f, 0.5f, 21.4f));
            Waypoint("jump", new Vector3(-0.2f, 0.5f, 22.7f));
            Waypoint("pad2", new Vector3(1.4f, 0.5f, 24.8f));
            Waypoint("jump", new Vector3(0.6f, 0.5f, 26.0f));
            Waypoint("pad3", new Vector3(-1.0f, 0.5f, 28.2f));
            Waypoint("jump", new Vector3(-0.2f, 0.5f, 29.4f));
            Waypoint("pad4", new Vector3(1.2f, 0.5f, 31.6f));
            Waypoint("jump", new Vector3(0.6f, 0.5f, 32.9f));
            Waypoint("pad5", new Vector3(0f, 0.5f, 35.0f));
            Waypoint("jump", new Vector3(0f, 0.5f, 36.2f));
            Waypoint("platform", new Vector3(0f, 0.5f, 39.6f));
            Waypoint("gong", new Vector3(-1.3f, 0.5f, 41.2f));
            Waypoint("wait 3", new Vector3(0.6f, 0.5f, 41.0f));
            Waypoint("bridge start", new Vector3(1.4f, 0.5f, 44.5f));
            Waypoint("bridge", new Vector3(1.4f, 0.5f, 50f));
            Waypoint("garden", new Vector3(0f, 0.5f, 56.5f));
            Waypoint("jewel blue", new Vector3(3.5f, 0.5f, 59.5f));
            Waypoint("below terrace", new Vector3(8f, 0.5f, 57.8f));
            Waypoint("jump", new Vector3(8f, 0.5f, 59.2f));
            Waypoint("step 1", new Vector3(8f, 1.3f, 61.8f));
            Waypoint("jump", new Vector3(8f, 1.3f, 63.0f));
            Waypoint("jewel green", new Vector3(8f, 2.1f, 65.8f));
            Waypoint("off terrace", new Vector3(5.0f, 0.5f, 66.4f));
            Waypoint("switch", new Vector3(-4.2f, 0.5f, 63.2f));
            Waypoint("wait 1", new Vector3(-6.0f, 0.5f, 65.5f));
            Waypoint("alcove door", new Vector3(-9f, 0.5f, 67f));
            Waypoint("jewel pink", new Vector3(-9.5f, 0.5f, 73.5f));
            Waypoint("alcove out", new Vector3(-9f, 0.5f, 66.5f));
            Waypoint("garden centre", new Vector3(-1f, 0.5f, 70f));
            Waypoint("gate", new Vector3(0f, 0.5f, 77.4f));
            Waypoint("through gate", new Vector3(0f, 0.5f, 83f));
            Waypoint("altar", new Vector3(0f, 0.5f, 86.2f));
            Waypoint("wait 6", new Vector3(0f, 0.5f, 86.2f));
        }
    }
}
