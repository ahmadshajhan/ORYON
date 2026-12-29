#nullable enable
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Universal ground, water, and tree-canopy safety validator shared by Hero, Companions,
    /// NPCs, Animals, and Vehicles across ALL ORYON Earth worlds.
    /// Prevents walking into lakes/oceans, climbing onto tree crowns/roofs, or sinking below decks.
    /// </summary>
    public static class OryonWorldBounds
    {
        public static bool IsWaterCollider(Collider col)
        {
            if (col == null) return false;
            string n = col.gameObject.name.ToLowerInvariant();
            if (n.Contains("frozenpond") || n.Contains("ice")) return false;
            return n.Contains("ocean") || n.Contains("water") || n.Contains("pond")
                || n.Contains("lake") || n.Contains("river") || n.Contains("lagoon")
                || n.Contains("pool") || n.Contains("sea_surface") || n.Contains("surf_plane");
        }

        public static bool IsTreeOrRoofCollider(Collider col)
        {
            if (col == null) return false;
            string n = col.gameObject.name.ToLowerInvariant();
            return n.Contains("canopy") || n.Contains("leaf") || n.Contains("leaves")
                || n.Contains("foliage") || n.Contains("crown") || n.Contains("frond")
                || n.Contains("bush") || n.Contains("branch") || n.Contains("tree_")
                || n.Contains("oak_") || n.Contains("pine_") || n.Contains("palm_")
                || n.Contains("roof") || n.Contains("roofing") || n.Contains("shingle");
        }

        public static bool IsWalkableSurface(Collider col)
        {
            if (col == null || col.isTrigger) return false;
            if (IsWaterCollider(col) || IsTreeOrRoofCollider(col)) return false;
            string n = col.gameObject.name.ToLowerInvariant();
            return n.Contains("ground") || n.Contains("terrain") || n.Contains("road")
                || n.Contains("highway") || n.Contains("boulevard") || n.Contains("driveway")
                || n.Contains("sidewalk") || n.Contains("lot") || n.Contains("deck")
                || n.Contains("pier") || n.Contains("bridge") || n.Contains("ramp")
                || n.Contains("floor") || n.Contains("shore") || n.Contains("sand")
                || n.Contains("beach") || n.Contains("snow") || n.Contains("base")
                || n.Contains("track") || n.Contains("citadel_deck") || n.Contains("skydeck")
                || n.Contains("platform") || n.Contains("frozenpond") || n.Contains("plaza");
        }

        /// <summary>
        /// Checks whether worldPos is directly over open water (pond/lake/ocean) using scene raycast + bounds.
        /// </summary>
        public static bool IsOverWater(Vector3 worldPos, Transform? ignoreSelf = null)
        {
            // Known Cobalt City ocean boundary (north of seawall z < -11.5 unless on elevated Citadel Deck or bridge!)
            string active = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
            if (active == "Earth_CobaltCity")
            {
                bool onBridge = Mathf.Abs(worldPos.x) <= 5.5f && worldPos.z <= -8f && worldPos.z >= -92f;
                bool onCitadel = Mathf.Abs(worldPos.x) <= 18f && worldPos.z <= -70f && worldPos.z >= -100f && worldPos.y >= 10f;
                if (worldPos.z < -11.2f && !onBridge && !onCitadel) return true;
            }
            if (active == "Earth_LastTide" && worldPos.z < -26f)
                return true;

            var hits = Physics.RaycastAll(new Vector3(worldPos.x, worldPos.y + 4.0f, worldPos.z), Vector3.down, 10.0f, ~0, QueryTriggerInteraction.Collide);
            float bestSolidY = -999f;
            float bestWaterY = -999f;
            for (int i = 0; i < hits.Length; i++)
            {
                var c = hits[i].collider;
                if (c == null) continue;
                if (ignoreSelf != null && (c.transform == ignoreSelf || c.transform.IsChildOf(ignoreSelf))) continue;
                if (IsWaterCollider(c) && hits[i].point.y > bestWaterY) bestWaterY = hits[i].point.y;
                else if (IsWalkableSurface(c) && hits[i].point.y > bestSolidY) bestSolidY = hits[i].point.y;
            }
            return bestWaterY > -100f && bestWaterY > bestSolidY + 0.02f;
        }

        /// <summary>
        /// Samples safe walkable dry ground height, strictly rejecting water & tree crowns/roofs.
        /// Max step-up height prevents snapping characters onto tree tops or tall roofs!
        /// </summary>
        public static bool TrySampleSafeGround(Vector3 worldPos, Transform? ignoreSelf, out float safeY, out bool overWater, float maxStepUp = 1.6f)
        {
            safeY = 0f;
            overWater = IsOverWater(worldPos, ignoreSelf);
            if (overWater) return false;

            // Furnished interior rooms (Home at x~180, secondary interiors at x~380, Cobalt Citadel Command Room at x~540)
            if (worldPos.x >= 165f && worldPos.x <= 195f && worldPos.z >= -15f && worldPos.z <= 15f)
            {
                safeY = 0.02f;
                return true;
            }
            if (worldPos.x >= 365f && worldPos.x <= 395f && worldPos.z >= -395f && worldPos.z <= -365f)
            {
                safeY = 0.02f;
                return true;
            }
            if (worldPos.x >= 520f && worldPos.x <= 560f && worldPos.z >= -160f && worldPos.z <= -110f)
            {
                safeY = 14.05f;
                return true;
            }

            string active = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
            if (active == "Earth_Home")
            {
                if (worldPos.z >= 19.2f && worldPos.z <= 22.0f) { safeY = 0.06f; return true; }
                if (worldPos.z >= 32.0f && worldPos.z <= 34.8f) { safeY = 0.06f; return true; }
            }

            // Cast down from a modest height above foot level so canopies/roofs high overhead are never hit
            float castTop = worldPos.y + maxStepUp;
            var hits = Physics.RaycastAll(new Vector3(worldPos.x, castTop, worldPos.z), Vector3.down, maxStepUp + 4.5f, ~0, QueryTriggerInteraction.Ignore);
            float best = -999f;
            for (int i = 0; i < hits.Length; i++)
            {
                var h = hits[i];
                if (h.collider == null) continue;
                if (ignoreSelf != null && (h.collider.transform == ignoreSelf || h.collider.transform.IsChildOf(ignoreSelf))) continue;
                if (!IsWalkableSurface(h.collider)) continue;
                if (h.normal.y < 0.55f) continue; // reject vertical walls!
                if (h.point.y <= worldPos.y + maxStepUp && h.point.y > best)
                    best = h.point.y;
            }
            if (best > -100f)
            {
                safeY = best;
                return true;
            }
            safeY = Mathf.Max(0f, worldPos.y < 0.5f ? 0f : worldPos.y);
            return true;
        }
    }
}
