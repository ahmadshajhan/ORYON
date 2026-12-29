using System;
using System.Collections.Generic;
using UnityEngine;

namespace Oryon.Core
{
    [Serializable]
    public struct WorldPlaceInfo
    {
        public string Id;
        public string Name;
        public string Region; // "Earth" | "Space"
        public Vector3 Position;
        public string SceneName;

        public WorldPlaceInfo(string id, string name, string region, Vector3 pos, string scene)
        {
            Id = id;
            Name = name;
            Region = region;
            Position = pos;
            SceneName = scene;
        }
    }

    public static class OryonWorldCatalog
    {
        public static readonly WorldPlaceInfo[] Places = new[]
        {
            new WorldPlaceInfo("home", "Home", "Earth", new Vector3(0, 0, 0), "Earth_Home"),
            new WorldPlaceInfo("puranadu", "Puranadu", "Earth", new Vector3(320, 0, 40), "Earth_Puranadu"),
            new WorldPlaceInfo("camping", "Camping", "Earth", new Vector3(-280, 0, 260), "Earth_Camping"),
            new WorldPlaceInfo("meadow", "Meadow", "Earth", new Vector3(160, 0, 320), "Earth_Meadow"),
            new WorldPlaceInfo("lion_plains", "Lion Plains", "Earth", new Vector3(-140, 0, -340), "Earth_LionPlains"),
            new WorldPlaceInfo("highlands", "Highlands", "Earth", new Vector3(-540, 0, -120), "Earth_Highlands"),
            new WorldPlaceInfo("motel_road", "Motel Road", "Earth", new Vector3(240, 0, -380), "Earth_MotelRoad"),
            new WorldPlaceInfo("greenridge", "Greenridge", "Earth", new Vector3(-480, 0, 460), "Earth_SnowPeak"),
            new WorldPlaceInfo("snow_peak", "Snow Peak", "Earth", new Vector3(-560, 0, 560), "Earth_SnowPeak"),
            new WorldPlaceInfo("last_tide", "Last Tide", "Earth", new Vector3(680, 0, 440), "Earth_LastTide"),
            new WorldPlaceInfo("bridge_bay", "Bridge Bay", "Earth", new Vector3(840, 0, 120), "Earth_BridgeBay"),
            new WorldPlaceInfo("fantastic_city", "Fantastic City", "Earth", new Vector3(980, 0, 260), "Earth_FantasticCity"),
            new WorldPlaceInfo("abandoned_city", "Abandoned City", "Earth", new Vector3(1120, 0, -140), "Earth_AbandonedCity"),
            new WorldPlaceInfo("fantasy_village", "Fantasy Village", "Earth", new Vector3(-760, 0, 180), "Earth_FantasyVillage"),
            new WorldPlaceInfo("port_rustiko", "Port Rustiko", "Earth", new Vector3(640, 0, -260), "Earth_LastTide"),
            new WorldPlaceInfo("cobalt_city", "Cobalt City", "Earth", new Vector3(-60, 0, 740), "Earth_CobaltCity"),
            new WorldPlaceInfo("neon_city", "Neon City", "Earth", new Vector3(440, 0, -760), "Earth_NeonCity"),
            new WorldPlaceInfo("enlanda", "Solar System", "Space", new Vector3(0, 2000, 0), "Space_SolarSystem"),
            new WorldPlaceInfo("solar_system", "Space Solar System", "Space", new Vector3(0, 2000, 0), "Space_SolarSystem"),
            new WorldPlaceInfo("orbit_station", "Orbit Station", "Space", new Vector3(180, 2050, 120), "Space_OrbitStation"),
            new WorldPlaceInfo("babbage_station", "Babbage Station", "Space", new Vector3(-260, 2080, 200), "Space_OrbitStation"),
            new WorldPlaceInfo("up_base", "Up Base", "Space", new Vector3(280, 2120, -200), "Space_OrbitStation"),
            new WorldPlaceInfo("moon", "Moon Base", "Space", new Vector3(420, 2020, 240), "Space_Moon"),
            new WorldPlaceInfo("taris", "Taris Metropolis", "Space", new Vector3(-520, 2180, 480), "Space_Taris"),
            new WorldPlaceInfo("blue_moon", "Blue Moon", "Space", new Vector3(580, 2240, -400), "Space_Moon"),
            new WorldPlaceInfo("black_hole", "Black Hole Horizon", "Space", new Vector3(0, 2400, 900), "Space_SolarSystem"),
        };

        public static bool TryFind(string idOrName, out WorldPlaceInfo info)
        {
            string key = (idOrName ?? "").Trim().ToLowerInvariant().Replace(" ", "_");
            foreach (var p in Places)
            {
                if (p.Id == key || p.Name.ToLowerInvariant() == (idOrName ?? "").Trim().ToLowerInvariant())
                {
                    info = p;
                    return true;
                }
            }
            info = default;
            return false;
        }
    }
}
