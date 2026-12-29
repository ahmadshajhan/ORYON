#nullable enable
using System.Collections.Generic;
using Oryon.World;
using UnityEngine;

namespace Oryon.AI
{
    /// <summary>
    /// Fast, lightweight 2D A* pathfinding grid built dynamically per world scene.
    /// Marks water bodies, pond/ocean regions, and solid buildings/trunks as unwalkable
    /// so NPCs, companions, and animals genuinely plan curved routes around obstacles & water!
    /// </summary>
    public class OryonAStarGrid : MonoBehaviour
    {
        public static OryonAStarGrid? Current { get; private set; }

        public float CellSize = 2.0f;
        public float HalfExtentX = 56f;
        public float HalfExtentZ = 48f;

        private int _nx, _nz;
        private bool[] _walkable = new bool[0];
        private bool _built;

        private void Awake()
        {
            Current = this;
            Rebuild();
        }

        private void OnDestroy()
        {
            if (Current == this) Current = null;
        }

        public void Rebuild()
        {
            _nx = Mathf.Max(8, Mathf.CeilToInt((HalfExtentX * 2f) / CellSize));
            _nz = Mathf.Max(8, Mathf.CeilToInt((HalfExtentZ * 2f) / CellSize));
            _walkable = new bool[_nx * _nz];
            Physics.SyncTransforms();

            for (int iz = 0; iz < _nz; iz++)
            {
                for (int ix = 0; ix < _nx; ix++)
                {
                    Vector3 wp = GridToWorld(ix, iz);
                    if (OryonWorldBounds.IsOverWater(wp, null))
                    {
                        _walkable[iz * _nx + ix] = false;
                        continue;
                    }
                    // Reject cells occupied by solid walls, houses, or tree trunks
                    var cols = Physics.OverlapSphere(new Vector3(wp.x, 1.0f, wp.z), CellSize * 0.34f, ~0, QueryTriggerInteraction.Ignore);
                    bool blocked = false;
                    for (int i = 0; i < cols.Length; i++)
                    {
                        var c = cols[i];
                        if (c == null || c.isTrigger) continue;
                        if (OryonWorldBounds.IsWalkableSurface(c)) continue;
                        string n = c.gameObject.name.ToLowerInvariant();
                        if (n.Contains("hero") || n.Contains("companion") || n.Contains("npc") || n.Contains("vehicle")) continue;
                        if (c.bounds.min.y <= 1.8f && c.bounds.max.y >= 0.4f)
                        {
                            blocked = true;
                            break;
                        }
                    }
                    _walkable[iz * _nx + ix] = !blocked;
                }
            }
            _built = true;
        }

        public bool FindPath(Vector3 start, Vector3 goal, List<Vector3> outPath, int maxExpansions = 420)
        {
            outPath.Clear();
            if (!_built) Rebuild();

            var (sx, sz) = WorldToGrid(start);
            var (gx, gz) = WorldToGrid(goal);
            if (!InBounds(sx, sz) || !InBounds(gx, gz)) return false;
            if (!IsCellWalkable(gx, gz) && !TryNearestWalkable(ref gx, ref gz, 3)) return false;

            int total = _nx * _nz;
            float[] gScore = new float[total];
            int[] parent = new int[total];
            bool[] closed = new bool[total];
            for (int i = 0; i < total; i++) { gScore[i] = float.MaxValue; parent[i] = -1; }

            int sIdx = sz * _nx + sx;
            int gIdx = gz * _nx + gx;
            gScore[sIdx] = 0f;

            var open = new List<(int idx, float f)>(64) { (sIdx, Heuristic(sx, sz, gx, gz)) };
            int[] dx = { 1, -1, 0, 0, 1, 1, -1, -1 };
            int[] dz = { 0, 0, 1, -1, 1, -1, 1, -1 };
            float[] cost = { 1f, 1f, 1f, 1f, 1.414f, 1.414f, 1.414f, 1.414f };

            int expanded = 0;
            while (open.Count > 0 && expanded++ < maxExpansions)
            {
                int bestPos = 0;
                for (int i = 1; i < open.Count; i++)
                    if (open[i].f < open[bestPos].f) bestPos = i;
                int cur = open[bestPos].idx;
                open.RemoveAt(bestPos);

                if (cur == gIdx)
                {
                    int trace = cur;
                    while (trace >= 0 && trace != sIdx)
                    {
                        int tx = trace % _nx;
                        int tz = trace / _nx;
                        outPath.Add(GridToWorld(tx, tz));
                        trace = parent[trace];
                    }
                    outPath.Reverse();
                    return outPath.Count > 0;
                }
                if (closed[cur]) continue;
                closed[cur] = true;

                int cx = cur % _nx;
                int cz = cur / _nx;
                for (int d = 0; d < 8; d++)
                {
                    int nx = cx + dx[d];
                    int nz = cz + dz[d];
                    if (!InBounds(nx, nz) || !IsCellWalkable(nx, nz)) continue;
                    int nIdx = nz * _nx + nx;
                    if (closed[nIdx]) continue;
                    float ng = gScore[cur] + cost[d];
                    if (ng < gScore[nIdx])
                    {
                        gScore[nIdx] = ng;
                        parent[nIdx] = cur;
                        open.Add((nIdx, ng + Heuristic(nx, nz, gx, gz)));
                    }
                }
            }
            return false;
        }

        private bool TryNearestWalkable(ref int x, ref int z, int radius)
        {
            for (int r = 1; r <= radius; r++)
                for (int dz = -r; dz <= r; dz++)
                    for (int dx = -r; dx <= r; dx++)
                        if (InBounds(x + dx, z + dz) && IsCellWalkable(x + dx, z + dz))
                        { x += dx; z += dz; return true; }
            return false;
        }

        private static float Heuristic(int x0, int z0, int x1, int z1)
        {
            float dx = x1 - x0, dz = z1 - z0;
            return Mathf.Sqrt(dx * dx + dz * dz);
        }

        private bool InBounds(int x, int z) => x >= 0 && z >= 0 && x < _nx && z < _nz;
        private bool IsCellWalkable(int x, int z) => _walkable[z * _nx + x];
        private (int, int) WorldToGrid(Vector3 wp) =>
            (Mathf.Clamp(Mathf.RoundToInt((wp.x + HalfExtentX) / CellSize), 0, _nx - 1),
             Mathf.Clamp(Mathf.RoundToInt((wp.z + HalfExtentZ) / CellSize), 0, _nz - 1));
        private Vector3 GridToWorld(int ix, int iz) =>
            new Vector3(ix * CellSize - HalfExtentX, 0.05f, iz * CellSize - HalfExtentZ);
    }
}
