using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Prateep.EditorTools
{
    /// <summary>
    /// One-time (idempotent) project configuration: folders, layers, physics,
    /// player settings, URP pipeline asset and TextMesh Pro resources.
    /// Run from the menu PRATEEP/Setup or in batch mode with
    /// -executeMethod Prateep.EditorTools.ProjectSetup.Run
    /// </summary>
    public static class ProjectSetup
    {
        public const string Root = "Assets/_Game";
        public const string SettingsDir = Root + "/Settings";
        public const int LogicLayer = 8;      // hidden mechanisms (timer weights, AND-gate shafts)
        public const int MapOnlyLayer = 9;    // markers drawn only by the documentation map camera

        static readonly string[] Folders =
        {
            "Art/Models", "Art/Materials", "Art/Textures", "Shaders", "Animations",
            "Audio/SFX", "Audio/Music", "Prefabs/Logic", "Prefabs/Props", "Prefabs/FX",
            "Scripts/Mechanics", "Scripts/Flow", "Scenes", "Settings", "UI/Fonts", "Tests/PlayMode",
        };

        [MenuItem("PRATEEP/Setup/Run Project Setup")]
        public static void Run()
        {
            EnsureFolders();
            SetupLayers();
            SetupPhysics();
            SetupPlayer();
            var urp = SetupUrp();
            SetupQuality(urp);
            MoveUrpDefaults();
            ImportTmpEssentials();
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log("[PRATEEP] ProjectSetup done");
        }

        public static void EnsureFolders()
        {
            foreach (var f in Folders)
            {
                var path = Root;
                foreach (var part in f.Split('/'))
                {
                    var next = path + "/" + part;
                    if (!AssetDatabase.IsValidFolder(next))
                        AssetDatabase.CreateFolder(path, part);
                    path = next;
                }
            }
        }

        static void SetupLayers()
        {
            var tagManager = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/TagManager.asset")[0]);
            var layers = tagManager.FindProperty("layers");
            layers.GetArrayElementAtIndex(LogicLayer).stringValue = "Logic";
            layers.GetArrayElementAtIndex(MapOnlyLayer).stringValue = "MapOnly";
            tagManager.ApplyModifiedPropertiesWithoutUndo();
        }

        static void SetupPhysics()
        {
            var dynamics = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/DynamicsManager.asset")[0]);
            var matrix = dynamics.FindProperty("m_LayerCollisionMatrix");
            for (int i = 0; i < 32; i++)
            {
                var row = matrix.GetArrayElementAtIndex(i);
                long bits = row.longValue & 0xFFFFFFFFL;
                // Logic collides only with Logic; MapOnly collides with nothing.
                bits &= ~(1L << LogicLayer);
                bits &= ~(1L << MapOnlyLayer);
                if (i == LogicLayer) bits = 1L << LogicLayer;
                if (i == MapOnlyLayer) bits = 0;
                row.longValue = bits;
            }
            SetInt(dynamics, "m_DefaultSolverIterations", 12);
            SetInt(dynamics, "m_DefaultSolverVelocityIterations", 4);
            dynamics.ApplyModifiedPropertiesWithoutUndo();
        }

        static void SetupPlayer()
        {
            PlayerSettings.companyName = "Himmapan Studio";
            PlayerSettings.productName = "PRATEEP";
            PlayerSettings.colorSpace = ColorSpace.Linear;
            PlayerSettings.defaultScreenWidth = 1600;
            PlayerSettings.defaultScreenHeight = 900;
            PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
            PlayerSettings.resizableWindow = true;
            PlayerSettings.runInBackground = true;
            PlayerSettings.SplashScreen.show = false;
        }

        static UniversalRenderPipelineAsset SetupUrp()
        {
            string rendererPath = SettingsDir + "/URP_Renderer.asset";
            string pipelinePath = SettingsDir + "/URP_Pipeline.asset";

            var renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(rendererPath);
            if (renderer == null)
            {
                renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
                AssetDatabase.CreateAsset(renderer, rendererPath);
            }
            renderer.renderingMode = RenderingMode.ForwardPlus;
            if (renderer.postProcessData == null)
                renderer.postProcessData = AssetDatabase.LoadAssetAtPath<PostProcessData>(
                    "Packages/com.unity.render-pipelines.universal/Runtime/Data/PostProcessData.asset");

            if (!renderer.rendererFeatures.Any(f => f is ScreenSpaceAmbientOcclusion))
            {
                var ssao = ScriptableObject.CreateInstance<ScreenSpaceAmbientOcclusion>();
                ssao.name = "SSAO";
                AssetDatabase.AddObjectToAsset(ssao, renderer);
                renderer.rendererFeatures.Add(ssao);
                typeof(ScriptableRendererData)
                    .GetMethod("UpdateMap", BindingFlags.NonPublic | BindingFlags.Instance)
                    ?.Invoke(renderer, null);
                var so = new SerializedObject(ssao);
                SetFloat(so, "m_Settings.Intensity", 1.2f);
                SetFloat(so, "m_Settings.Radius", 0.3f);
                SetFloat(so, "m_Settings.DirectLightingStrength", 0.35f);
                so.ApplyModifiedPropertiesWithoutUndo();
            }
            EditorUtility.SetDirty(renderer);

            var pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(pipelinePath);
            if (pipeline == null)
            {
                pipeline = UniversalRenderPipelineAsset.Create(renderer);
                AssetDatabase.CreateAsset(pipeline, pipelinePath);
            }
            pipeline.supportsHDR = true;
            pipeline.msaaSampleCount = 4;
            pipeline.shadowDistance = 90f;
            pipeline.shadowCascadeCount = 2;
            pipeline.supportsCameraDepthTexture = true;
            pipeline.supportsCameraOpaqueTexture = true;
            var p = new SerializedObject(pipeline);
            SetBool(p, "m_SoftShadowsSupported", true);
            SetInt(p, "m_MainLightShadowmapResolution", 2048);
            SetInt(p, "m_AdditionalLightsRenderingMode", 1); // per pixel
            SetInt(p, "m_AdditionalLightsPerObjectLimit", 8);
            SetInt(p, "m_ColorGradingMode", 1);              // HDR grading (ACES)
            p.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(pipeline);

            GraphicsSettings.defaultRenderPipeline = pipeline;
            return pipeline;
        }

        static void SetupQuality(RenderPipelineAsset pipeline)
        {
            int current = QualitySettings.GetQualityLevel();
            for (int i = 0; i < QualitySettings.names.Length; i++)
            {
                QualitySettings.SetQualityLevel(i, false);
                QualitySettings.renderPipeline = pipeline;
                QualitySettings.vSyncCount = 1;
            }
            QualitySettings.SetQualityLevel(current, true);
        }

        static void MoveUrpDefaults()
        {
            foreach (var name in new[] { "DefaultVolumeProfile.asset", "UniversalRenderPipelineGlobalSettings.asset" })
            {
                var from = "Assets/" + name;
                var to = SettingsDir + "/" + name;
                if (File.Exists(from) && !File.Exists(to))
                    AssetDatabase.MoveAsset(from, to);
            }
        }

        static void ImportTmpEssentials()
        {
            if (Directory.Exists("Assets/TextMesh Pro/Resources"))
                return;
            TMPro.TMP_PackageResourceImporter.ImportResources(true, false, false);
        }

        static void SetInt(SerializedObject so, string prop, int value)
        {
            var p = so.FindProperty(prop);
            if (p != null) p.intValue = value; else Debug.LogWarning("[PRATEEP] missing property " + prop);
        }

        static void SetFloat(SerializedObject so, string prop, float value)
        {
            var p = so.FindProperty(prop);
            if (p != null) p.floatValue = value; else Debug.LogWarning("[PRATEEP] missing property " + prop);
        }

        static void SetBool(SerializedObject so, string prop, bool value)
        {
            var p = so.FindProperty(prop);
            if (p != null) p.boolValue = value; else Debug.LogWarning("[PRATEEP] missing property " + prop);
        }
    }
}
