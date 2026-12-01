using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;

namespace Prateep.EditorTools
{
    /// <summary>Prints how Blender models landed in Unity space (axes, scale, pivots, materials).</summary>
    public static class PipelineCheck
    {
        [MenuItem("PRATEEP/Pipeline/Report Models")]
        public static void Report()
        {
            var sb = new StringBuilder("[PRATEEP] PipelineCheck\n");
            foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { ModelImportRules.ModelDir }))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                var go = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                var t = go.transform;
                sb.Append($"{go.name}: rot={t.localEulerAngles} scale={t.localScale}");
                var b = new Bounds();
                bool first = true;
                foreach (var mf in go.GetComponentsInChildren<MeshFilter>())
                {
                    var mb = mf.sharedMesh.bounds;
                    var wb = TransformBounds(mf.transform, mb);
                    if (first) { b = wb; first = false; } else b.Encapsulate(wb);
                }
                sb.Append($" bounds min={b.min:F2} max={b.max:F2}");
                var mats = go.GetComponentsInChildren<Renderer>().SelectMany(r => r.sharedMaterials)
                    .Where(m => m != null).Select(m => m.name + (AssetDatabase.GetAssetPath(m).StartsWith(MaterialLibrary.Dir) ? "" : "(!)"))
                    .Distinct();
                sb.Append(" mats=[" + string.Join(",", mats) + "]");
                if (t.childCount > 0)
                    sb.Append(" children=[" + string.Join(",", t.Cast<Transform>().Select(c => $"{c.name}@{c.localPosition:F2}")) + "]");
                sb.AppendLine();
            }
            sb.AppendLine(Probe("Ramp_4x8", "high end", m => AvgY(m, v => v.z > 3.5f) - AvgY(m, v => v.z < -3.5f)));
            sb.AppendLine(Probe("Gong", "boss toward +Z (expect >0)", m => SubmeshCenter(m, "Gold").z));
            sb.AppendLine(Probe("LotusBloom", "pod toward +Z (expect >0)", m => SubmeshCenter(m, "Glow_Gold").z));
            Debug.Log(sb.ToString());
        }

        static Bounds TransformBounds(Transform tr, Bounds b)
        {
            var wb = new Bounds(tr.TransformPoint(b.center), Vector3.zero);
            for (int i = 0; i < 8; i++)
            {
                var c = b.center + Vector3.Scale(b.extents, new Vector3((i & 1) * 2 - 1, (i & 2) - 1, (i & 4) / 2 - 1));
                wb.Encapsulate(tr.TransformPoint(c));
            }
            return wb;
        }

        static string Probe(string model, string label, System.Func<GameObject, float> f)
        {
            var go = ModelPipeline.Model(model);
            return go == null ? $"  {model}: missing" : $"  {model} {label}: {f(go):F2}";
        }

        static float AvgY(GameObject go, System.Func<Vector3, bool> pred)
        {
            var mf = go.GetComponentInChildren<MeshFilter>();
            var vs = mf.sharedMesh.vertices.Select(v => mf.transform.TransformPoint(v)).Where(pred).ToList();
            return vs.Count == 0 ? float.NaN : vs.Average(v => v.y);
        }

        static Vector3 SubmeshCenter(GameObject go, string materialName)
        {
            foreach (var r in go.GetComponentsInChildren<MeshRenderer>())
            {
                var mesh = r.GetComponent<MeshFilter>().sharedMesh;
                for (int s = 0; s < r.sharedMaterials.Length && s < mesh.subMeshCount; s++)
                {
                    if (r.sharedMaterials[s] == null || r.sharedMaterials[s].name != materialName) continue;
                    var idx = mesh.GetIndices(s);
                    var verts = mesh.vertices;
                    var sum = Vector3.zero;
                    foreach (var i in idx) sum += r.transform.TransformPoint(verts[i]);
                    return sum / Mathf.Max(1, idx.Length);
                }
            }
            return Vector3.positiveInfinity;
        }
    }
}
