using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>Common scaffolding for every scene builder.</summary>
    public abstract class StageBuilder
    {
        public const string SceneDir = "Assets/_Game/Scenes";

        protected Transform level, decor, logic, solution;
        protected GameObject player;
        protected Transform playerT;
        protected UIKit.GameUI ui;
        protected Light sun;

        public abstract string SceneName { get; }
        protected abstract void Build();

        public void Run()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            level = Kit.Group("Level");
            decor = Kit.Group("Decor");
            logic = Kit.Group("Logic");
            solution = Kit.Group("_Solution");
            solution.gameObject.tag = "EditorOnly"; // stripped from builds; used by the autopilot tests
            Build();
            int unstatic = Kit.UnstaticMovers();
            if (unstatic > 0)
                Debug.Log($"[PRATEEP] {SceneName}: {unstatic} moving objects taken out of static batching");
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene, $"{SceneDir}/{SceneName}.unity");
            BakeEnvironment();
            EditorSceneManager.SaveScene(scene);
            Debug.Log($"[PRATEEP] Built scene {SceneName}");
        }

        protected void Look(Kit.Look look, string profile)
        {
            sun = Kit.Environment(look, profile);
            var sky = RenderSettings.skybox;
            if (sky != null && sky.HasProperty("_SunDir") && look.sunIntensity > 0.05f)
                sky.SetVector("_SunDir", -sun.transform.forward);
        }

        protected void SpawnPlayer(Vector3 pos, Vector3 cameraOffset, Vector3 cameraStartOffset)
        {
            player = Blocks.Player(pos);
            playerT = player.transform;
            Kit.MainCamera(playerT, cameraOffset, pos + cameraStartOffset);
        }

        protected void Waypoint(string name, Vector3 pos)
        {
            var wp = Kit.Empty($"WP{solution.childCount:00} {name}", pos, solution);
            wp.tag = "EditorOnly";
        }

        protected GameObject Ambient(string fx, Vector3 pos, Vector3? scale = null)
        {
            var go = Kit.FxInstance(fx, pos, decor);
            if (scale.HasValue) go.transform.localScale = scale.Value;
            return go;
        }

        static void BakeEnvironment()
        {
            // Realtime lighting only; the bake just captures the sky into the ambient/reflection probes.
            var settings = new LightingSettings { bakedGI = false, realtimeGI = false };
            Lightmapping.lightingSettings = settings;
            Lightmapping.Bake();
        }
    }
}
