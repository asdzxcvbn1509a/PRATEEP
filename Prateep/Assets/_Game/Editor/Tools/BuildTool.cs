using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>Windows 64-bit player build of every scene in Build Settings (menu first).</summary>
    public static class BuildTool
    {
        public const string OutPath = "../Build/Windows/Prateep.exe";

        public static void BuildWindows()
        {
            BatchEntry.SetBuildScenes();
            var scenes = EditorBuildSettings.scenes.Where(s => s.enabled).Select(s => s.path).ToArray();
            Directory.CreateDirectory(Path.GetDirectoryName(OutPath));
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = scenes,
                locationPathName = OutPath,
                target = BuildTarget.StandaloneWindows64,
                targetGroup = BuildTargetGroup.Standalone,
                options = BuildOptions.None,
            });
            var s = report.summary;
            Debug.Log($"[PRATEEP] Build {s.result}: {scenes.Length} scenes, {s.totalSize / (1024f * 1024f):F0} MB, " +
                      $"{s.totalErrors} errors, {s.totalWarnings} warnings, {s.totalTime.TotalSeconds:F0} s -> {Path.GetFullPath(OutPath)}");
            if (s.result != BuildResult.Succeeded)
                EditorApplication.Exit(1);
        }
    }
}
