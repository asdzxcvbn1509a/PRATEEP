using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>Entry points for batch-mode runs (Tools/unity.sh name Prateep.EditorTools.BatchEntry.X).</summary>
    public static class BatchEntry
    {
        static readonly (string preview, string icon)[] Icons =
        {
            ("Jewel.png", "Icon_Jewel.png"), ("SacredFlame.png", "Icon_Flame.png"),
            ("LotusBloom.png", "Icon_Lotus.png"), ("PlayerOrb.png", "Icon_Orb.png"),
        };

        public static void ImportAssets()
        {
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            TextureRules.ApplyAll();
            MaterialLibrary.Build();
            AssetDatabase.Refresh();
            ModelPipeline.RemapAll();
            PipelineCheck.Report();
        }

        /// <summary>Rebuild every generated library asset (fast, idempotent).</summary>
        public static void Prepare()
        {
            ProjectSetup.EnsureFolders();
            foreach (var (preview, icon) in Icons)
                UIKit.CopyIcon(preview, icon);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            MaterialLibrary.Build();
            ModelPipeline.RemapAll();
            AnimationLibrary.Build();
            FXLibrary.Build();
            UIKit.BuildFont();
            UIKit.DisableFontKerning();
            Blocks.BuildPrefabs();
            AssetDatabase.SaveAssets();
        }

        public static void BuildStage1()
        {
            Prepare();
            new Stage1Builder().Run();
            SetBuildScenes();
            CaptureTool.Stage1();
        }

        public static void CaptureStage1() => CaptureTool.Stage1();

        public static void BuildStage3()
        {
            Prepare();
            new Stage3Builder().Run();
            SetBuildScenes();
            CaptureTool.Stage3();
        }

        public static void BuildExtras()
        {
            Prepare();
            new MenuBuilder().Run();
            new GalleryBuilder().Run();
            new EndingBuilder().Run();
            SetBuildScenes();
            CaptureTool.Extras();
        }

        /// <summary>Regenerate every library asset and every scene from scratch.</summary>
        public static void BuildAll()
        {
            Prepare();
            new Stage1Builder().Run();
            new Stage2Builder().Run();
            new Stage3Builder().Run();
            new MenuBuilder().Run();
            new GalleryBuilder().Run();
            new EndingBuilder().Run();
            SetBuildScenes();
        }

        /// <summary>BuildAll, then every review capture and the GDD level maps.</summary>
        public static void BuildAllAndCapture()
        {
            BuildAll();
            CaptureTool.Stage1();
            CaptureTool.Stage2();
            CaptureTool.Stage3();
            CaptureTool.Extras();
            CaptureTool.DocMaps();
        }

        /// <summary>Refresh the library assets (font included) and every review capture, without regenerating any scene.</summary>
        public static void PrepareAndCapture()
        {
            Prepare();
            CaptureTool.Stage1();
            CaptureTool.Stage2();
            CaptureTool.Stage3();
            CaptureTool.Extras();
        }

        /// <summary>The GDD level maps only (scenes as they are).</summary>
        public static void CaptureDocMaps() => CaptureTool.DocMaps();

        public static void BuildStage2()
        {
            Prepare();
            new Stage2Builder().Run();
            SetBuildScenes();
            CaptureTool.Stage2();
        }

        /// <summary>Empty stand-in scenes so scene loads work before every stage exists.</summary>
        public static void Placeholders()
        {
            var names = new[] { SceneNames.Menu, SceneNames.Stage2, SceneNames.Stage3, SceneNames.Ending, SceneNames.Gallery };
            foreach (var n in names)
            {
                var path = $"{StageBuilder.SceneDir}/{n}.unity";
                if (System.IO.File.Exists(path)) continue;
                var scene = UnityEditor.SceneManagement.EditorSceneManager.NewScene(
                    UnityEditor.SceneManagement.NewSceneSetup.DefaultGameObjects, UnityEditor.SceneManagement.NewSceneMode.Single);
                new GameObject("Placeholder");
                UnityEditor.SceneManagement.EditorSceneManager.SaveScene(scene, path);
            }
            SetBuildScenes();
        }

        public static void BuildStage1AndPlaceholders()
        {
            BuildStage1();
            Placeholders();
        }

        public static void SetBuildScenes()
        {
            var names = new[] { SceneNames.Menu, SceneNames.Stage1, SceneNames.Stage2, SceneNames.Stage3, SceneNames.Ending, SceneNames.Gallery };
            EditorBuildSettings.scenes = names
                .Select(n => $"{StageBuilder.SceneDir}/{n}.unity")
                .Where(p => System.IO.File.Exists(p))
                .Select(p => new EditorBuildSettingsScene(p, true)).ToArray();
            Debug.Log("[PRATEEP] Build scenes: " + string.Join(", ", EditorBuildSettings.scenes.Select(s => s.path)));
        }
    }
}
