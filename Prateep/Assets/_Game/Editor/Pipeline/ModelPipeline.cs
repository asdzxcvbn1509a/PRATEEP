using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>Import rules for FBX files exported by the Blender scripts.</summary>
    public class ModelImportRules : AssetPostprocessor
    {
        public const string ModelDir = "Assets/_Game/Art/Models";

        void OnPreprocessModel()
        {
            if (!assetPath.StartsWith(ModelDir))
                return;
            var mi = (ModelImporter)assetImporter;
            mi.globalScale = 1f;
            mi.useFileScale = true;
            mi.importCameras = false;
            mi.importLights = false;
            mi.importVisibility = false;
            mi.importBlendShapes = false;
            mi.animationType = ModelImporterAnimationType.None;
            mi.importAnimation = false;
            mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
            mi.isReadable = true;
            mi.importNormals = ModelImporterNormals.Import;
            mi.importTangents = ModelImporterTangents.None;
            mi.meshCompression = ModelImporterMeshCompression.Off;
            mi.addCollider = false;
        }
    }

    public static class ModelPipeline
    {
        /// <summary>Remap every embedded Blender material to the library material of the same name.</summary>
        [MenuItem("PRATEEP/Pipeline/Remap Model Materials")]
        public static void RemapAll()
        {
            int models = 0, remaps = 0;
            var missing = new HashSet<string>();
            foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { ModelImportRules.ModelDir }))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                var mi = AssetImporter.GetAtPath(path) as ModelImporter;
                if (mi == null) continue;
                var map = mi.GetExternalObjectMap();
                var names = AssetDatabase.LoadAllAssetRepresentationsAtPath(path).OfType<Material>().Select(m => m.name)
                    .Concat(map.Keys.Where(k => k.type == typeof(Material)).Select(k => k.name))
                    .Distinct().ToList();
                bool changed = false;
                foreach (var n in names)
                {
                    var lib = MaterialLibrary.Get(n);
                    if (lib == null) { missing.Add(n); continue; }
                    var id = new AssetImporter.SourceAssetIdentifier(typeof(Material), n);
                    if (!map.TryGetValue(id, out var cur) || cur != lib)
                    {
                        mi.AddRemap(id, lib);
                        changed = true;
                        remaps++;
                    }
                }
                if (changed) mi.SaveAndReimport();
                models++;
            }
            Debug.Log($"[PRATEEP] RemapAll: {models} models, {remaps} new remaps" +
                      (missing.Count > 0 ? ", missing: " + string.Join(", ", missing) : ""));
        }

        public static GameObject Model(string name) =>
            AssetDatabase.LoadAssetAtPath<GameObject>($"{ModelImportRules.ModelDir}/{name}.fbx");
    }
}
