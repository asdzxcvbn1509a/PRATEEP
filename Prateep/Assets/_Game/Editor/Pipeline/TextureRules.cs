using UnityEditor;
using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>Import rules for generated textures, UI sprites and synthesized audio.</summary>
    public class TextureRules : AssetPostprocessor
    {
        const string TexDir = "Assets/_Game/Art/Textures";
        const string UiDir = "Assets/_Game/UI";
        const string AudioDir = "Assets/_Game/Audio";

        void OnPreprocessTexture()
        {
            var ti = (TextureImporter)assetImporter;
            if (assetPath.StartsWith(UiDir))
            {
                ti.textureType = TextureImporterType.Sprite;
                ti.spriteImportMode = SpriteImportMode.Single;
                ti.alphaIsTransparency = true;
                ti.mipmapEnabled = false;
                ti.wrapMode = TextureWrapMode.Clamp;
                if (assetPath.Contains("Frame"))
                    ti.spriteBorder = new Vector4(48, 48, 48, 48);
                return;
            }
            if (!assetPath.StartsWith(TexDir))
                return;
            ti.textureType = TextureImporterType.Default;
            ti.alphaIsTransparency = true;
            ti.mipmapEnabled = true;
            bool tiles = assetPath.Contains("Water") || assetPath.Contains("PraJamYam") || assetPath.Contains("Noise");
            ti.wrapMode = tiles ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
            ti.anisoLevel = tiles ? 4 : 1;
        }

        void OnPreprocessAudio()
        {
            if (!assetPath.StartsWith(AudioDir))
                return;
            var ai = (AudioImporter)assetImporter;
            var s = ai.defaultSampleSettings;
            bool music = assetPath.Contains("/Music/");
            s.loadType = music ? AudioClipLoadType.Streaming : AudioClipLoadType.DecompressOnLoad;
            s.compressionFormat = AudioCompressionFormat.Vorbis;
            s.quality = music ? 0.6f : 0.8f;
            ai.defaultSampleSettings = s;
            ai.forceToMono = !music;
        }

        public static void ApplyAll()
        {
            foreach (var dir in new[] { TexDir, UiDir, AudioDir })
            {
                if (!AssetDatabase.IsValidFolder(dir)) continue;
                foreach (var guid in AssetDatabase.FindAssets("t:Texture2D t:AudioClip", new[] { dir }))
                    AssetDatabase.ImportAsset(AssetDatabase.GUIDToAssetPath(guid), ImportAssetOptions.ForceUpdate);
            }
        }
    }
}
