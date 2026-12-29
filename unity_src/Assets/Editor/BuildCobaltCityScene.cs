#nullable enable
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Oryon.AI;
using Oryon.Core;
using Oryon.Input;
using Oryon.Vehicles;
using Oryon.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Editor
{
    /// <summary>
    /// Phase 10 v2: Earth_CobaltCity — Upgraded futuristic floating ocean citadel powered by the REAL
    /// D:\3d\cobalt_city.zip (CobaltCity.glb, 59,850 polys, 5 original embedded JPG textures).
    /// v2 polish:
    /// - Citadel sunk cleanly (y=-13.4, z=-132, scale=1.18) so flat grey base disc sits beneath the waves.
    /// - Infinite normal-mapped ocean (zero pond foam ring, zero horizon seam) + scrolling waves.
    /// - Sleek slate harbor deck, crisp dark asphalt avenue, real Meadow-textured park lawns with curbing.
    /// - Animated motion graphics: 3 sculpted hovering shuttle drones, counter-rotating holographic citadel rings,
    ///   glowing cyan/amber harbor bollards, ambient sea-spray motes, pulsing beacons.
    /// - Warm inviting Control Room interior with wood floor, panoramic skyline viewport & Cobalt_SmartTV.
    /// </summary>
    public static class BuildCobaltCityScene
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_CobaltCity.unity";
        private const string ShotDir = @"C:\Assistant\data";
        private const string MatDir = "Assets/ThirdParty/CobaltCity/Materials";
        private const string CityGlbPath = "Assets/ThirdParty/CobaltCity/CobaltCity.glb";

        public static void Run()
        {
            Directory.CreateDirectory(ShotDir);
            Directory.CreateDirectory(MatDir);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            bool prevAsync = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false;
            try { BuildInternal(); }
            finally { ShaderUtil.allowAsyncCompilation = prevAsync; }
        }

        private static void BuildInternal()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            // 1. Coastal Golden-Twilight Skybox matching Deep Ocean Horizon (zero green seam!)
            var skyShader = Shader.Find("Skybox/Procedural");
            if (skyShader != null)
            {
                var skyMat = new Material(skyShader) { name = "Mat_CobaltSky" };
                if (skyMat.HasProperty("_SunSize")) skyMat.SetFloat("_SunSize", 0.036f);
                if (skyMat.HasProperty("_AtmosphereThickness")) skyMat.SetFloat("_AtmosphereThickness", 0.88f);
                if (skyMat.HasProperty("_SkyTint")) skyMat.SetColor("_SkyTint", new Color(0.42f, 0.58f, 0.80f));
                if (skyMat.HasProperty("_GroundColor")) skyMat.SetColor("_GroundColor", new Color(0.10f, 0.24f, 0.38f));
                if (skyMat.HasProperty("_Exposure")) skyMat.SetFloat("_Exposure", 1.18f);
                SaveMat(skyMat, $"{MatDir}/Mat_CobaltSky.mat");
                RenderSettings.skybox = skyMat;
            }

            var sunGo = new GameObject("SunLight");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1.0f, 0.88f, 0.70f);
            sun.intensity = 1.78f;
            sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(22f, -38f, 0f);

            var fillGo = new GameObject("SeaBounceFill");
            var fill = fillGo.AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.color = new Color(0.38f, 0.68f, 0.90f);
            fill.intensity = 0.62f;
            fillGo.transform.rotation = Quaternion.Euler(48f, 146f, 0f);

            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.48f, 0.64f, 0.84f);
            RenderSettings.ambientEquatorColor = new Color(0.36f, 0.52f, 0.66f);
            RenderSettings.ambientGroundColor = new Color(0.16f, 0.26f, 0.38f);
            RenderSettings.fog = true;
            RenderSettings.fogColor = new Color(0.48f, 0.63f, 0.78f);
            RenderSettings.fogDensity = 0.0020f;

            // 2. Vast Shimmering Infinite Ocean (URP Lit normal-mapped — NO circular pond ring!)
            var envRoot = new GameObject("Cobalt_Environment");
            var seaNrm = LoadNormal("Assets/ThirdParty/Camping/Textures/land_dirt_nrm.jpg");
            var meadowDiff = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/ThirdParty/Meadow/Textures/meadow_grass_diff.jpg");
            var meadowNrm = LoadNormal("Assets/ThirdParty/Meadow/Textures/meadow_grass_nrm.jpg");
            var woodDiff = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/ThirdParty/Meadow/Textures/cabin_wood_diff.jpg");
            var woodNrm = LoadNormal("Assets/ThirdParty/Meadow/Textures/cabin_wood_nrm.jpg");

            var oceanShader = Shader.Find("Oryon/OceanWater") ?? urpLit;
            var oceanMat = new Material(oceanShader) { name = "Mat_CobaltOcean" };
            if (oceanMat.HasProperty("_DeepColor")) oceanMat.SetColor("_DeepColor", new Color(0.015f, 0.11f, 0.22f, 1f));
            if (oceanMat.HasProperty("_ShallowColor")) oceanMat.SetColor("_ShallowColor", new Color(0.05f, 0.38f, 0.50f, 1f));
            if (oceanMat.HasProperty("_SkyColor")) oceanMat.SetColor("_SkyColor", new Color(0.50f, 0.68f, 0.88f, 1f));
            if (oceanMat.HasProperty("_ShoreZ")) oceanMat.SetFloat("_ShoreZ", -10.7f);
            if (oceanMat.HasProperty("_ShoreWidth")) oceanMat.SetFloat("_ShoreWidth", 22.0f);
            if (oceanMat.HasProperty("_WaveHeight")) oceanMat.SetFloat("_WaveHeight", 0.26f);
            if (oceanMat.HasProperty("_NormalStrength")) oceanMat.SetFloat("_NormalStrength", 0.68f);
            SaveMat(oceanMat, $"{MatDir}/Mat_CobaltOcean.mat");

            var ocean = new GameObject("Cobalt_Ocean");
            ocean.transform.SetParent(envRoot.transform, false);
            ocean.transform.position = new Vector3(0f, -1.48f, -160f);
            var omf = ocean.AddComponent<MeshFilter>();
            omf.sharedMesh = BuildOceanGridMesh("CobaltOceanGrid", 1800f, 1800f, 72);
            var omr = ocean.AddComponent<MeshRenderer>();
            omr.sharedMaterial = oceanMat;

            // Sleek Architectural Slate Harbor Deck (clean matte concrete — zero mud cracks!)
            var deckMat = CreateSimpleMat(urpLit, "Mat_CobaltDeck", new Color(0.56f, 0.59f, 0.63f), 0.24f, 0.06f);
            var roadMat = CreateSimpleMat(urpLit, "Mat_CobaltRoad", new Color(0.16f, 0.17f, 0.20f), 0.32f, 0.04f);
            var wallMat = CreateSimpleMat(urpLit, "Mat_CobaltSeawall", new Color(0.36f, 0.39f, 0.44f), 0.26f, 0.18f);
            var curbMat = CreateSimpleMat(urpLit, "Mat_CobaltCurb", new Color(0.72f, 0.75f, 0.79f), 0.22f, 0.08f);
            var stripeMat = CreateEmissiveMat(urpLit, "Mat_CobaltAmberStripe", new Color(1.0f, 0.74f, 0.22f), new Color(1.9f, 1.15f, 0.25f));
            var cyanGlowMat = CreateEmissiveMat(urpLit, "Mat_CobaltCyanGlow", new Color(0.16f, 0.88f, 1.0f), new Color(0.28f, 2.2f, 2.8f));
            var whiteMat = CreateSimpleMat(urpLit, "Mat_CobaltLine", new Color(0.88f, 0.90f, 0.93f), 0.14f);
            var jointMat = CreateSimpleMat(urpLit, "Mat_CobaltJoint", new Color(0.45f, 0.48f, 0.53f), 0.20f);
            var lawnMat = CreateSimpleMat(urpLit, "Mat_CobaltParkLawn", new Color(0.95f, 1.0f, 0.90f), 0.10f);
            if (meadowDiff != null)
            {
                lawnMat.SetTexture("_BaseMap", meadowDiff);
                lawnMat.SetTextureScale("_BaseMap", new Vector2(10f, 4f));
            }
            if (meadowNrm != null)
            {
                lawnMat.SetTexture("_BumpMap", meadowNrm);
                lawnMat.SetTextureScale("_BumpMap", new Vector2(10f, 4f));
                lawnMat.SetFloat("_BumpScale", 0.35f);
                lawnMat.EnableKeyword("_NORMALMAP");
            }
            EditorUtility.SetDirty(lawnMat);

            GameObject Slab(string nm, Vector3 p, Vector3 sc, Material m, bool col = true)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = nm;
                g.transform.SetParent(envRoot.transform, false); g.transform.position = p; g.transform.localScale = sc;
                g.GetComponent<Renderer>().sharedMaterial = m;
                if (!col) Object.DestroyImmediate(g.GetComponent<Collider>());
                return g;
            }
            // Main playable Harbor Island (x=-90..90, z=-11..42, top surface exactly y=0.0!)
            Slab("Cobalt_HarborDeck", new Vector3(0f, -0.90f, 15.5f), new Vector3(180f, 1.80f, 53f), deckMat, true);
            // Architectural paving joints along promenade for scale & polish
            for (int px = -60; px <= 60; px += 12)
                Slab($"DeckJoint_{px}", new Vector3(px, 0.008f, -0.5f), new Vector3(0.14f, 0.01f, 20.4f), jointMat, false);
            // Seawall coping edge, sleek glow rail & safety curb
            Slab("Cobalt_Seawall_N", new Vector3(0f, 0.35f, -10.7f), new Vector3(180f, 0.70f, 0.78f), wallMat, true);
            Slab("Cobalt_GlowRail_N", new Vector3(0f, 0.76f, -10.7f), new Vector3(180f, 0.10f, 0.30f), cyanGlowMat, false);
            Slab("Cobalt_TrimAmber_N", new Vector3(0f, 0.56f, -10.30f), new Vector3(180f, 0.06f, 0.06f), stripeMat, false);

            // Real Meadow-textured waterfront park lawns framed with concrete curbing!
            Slab("Cobalt_ParkLawn_W", new Vector3(-24f, 0.025f, 30f), new Vector3(38f, 0.05f, 14f), lawnMat, false);
            Slab("Cobalt_ParkLawn_E", new Vector3( 24f, 0.025f, 30f), new Vector3(38f, 0.05f, 14f), lawnMat, false);
            foreach (float cx in new[] { -24f, 24f })
            {
                Slab($"LawnCurbN_{cx:0}", new Vector3(cx, 0.08f, 22.9f), new Vector3(38.5f, 0.16f, 0.35f), curbMat, false);
                Slab($"LawnCurbS_{cx:0}", new Vector3(cx, 0.08f, 37.1f), new Vector3(38.5f, 0.16f, 0.35f), curbMat, false);
                Slab($"LawnCurbW_{cx:0}", new Vector3(cx - 19.15f, 0.08f, 30f), new Vector3(0.35f, 0.16f, 14.4f), curbMat, false);
                Slab($"LawnCurbE_{cx:0}", new Vector3(cx + 19.15f, 0.08f, 30f), new Vector3(0.35f, 0.16f, 14.4f), curbMat, false);
            }

            // Wide Coastal Boulevard (z=16.5, width 10.6m)
            Slab("Cobalt_Boulevard", new Vector3(0f, 0.015f, 16.5f), new Vector3(178f, 0.03f, 10.6f), roadMat, false);
            for (int x = -80; x <= 80; x += 8)
                Slab($"BlvdDash_{x}", new Vector3(x, 0.036f, 16.5f), new Vector3(3.8f, 0.015f, 0.22f), stripeMat, false);
            Slab("BlvdEdgeN", new Vector3(0f, 0.036f, 11.6f), new Vector3(178f, 0.015f, 0.18f), whiteMat, false);
            Slab("BlvdEdgeS", new Vector3(0f, 0.036f, 21.4f), new Vector3(178f, 0.015f, 0.18f), whiteMat, false);
            for (float px = -14f; px <= 14f; px += 4.6f)
                Slab($"HarborPark_{px:0}", new Vector3(px, 0.032f, 4.5f), new Vector3(0.14f, 0.01f, 5.2f), whiteMat, false);

            // Sleek Futuristic Glowing Seawall Bollards every 12m
            var pulseLights = new List<Light>();
            var poleMat = CreateSimpleMat(urpLit, "Mat_CobaltPole", new Color(0.18f, 0.21f, 0.26f), 0.62f, 0.78f);
            for (int bx = -42; bx <= 42; bx += 12)
            {
                var bPost = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                bPost.name = $"HarborBollard_{bx}"; bPost.transform.SetParent(envRoot.transform, false);
                bPost.transform.position = new Vector3(bx, 0.55f, -9.85f);
                bPost.transform.localScale = new Vector3(0.24f, 0.55f, 0.24f);
                bPost.GetComponent<Renderer>().sharedMaterial = poleMat;
                Object.DestroyImmediate(bPost.GetComponent<Collider>());

                var bCap = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                bCap.name = $"HarborBollardCap_{bx}"; bCap.transform.SetParent(envRoot.transform, false);
                bCap.transform.position = new Vector3(bx, 1.12f, -9.85f);
                bCap.transform.localScale = new Vector3(0.26f, 0.08f, 0.26f);
                bCap.GetComponent<Renderer>().sharedMaterial = (bx % 24 == 0) ? stripeMat : cyanGlowMat;
                Object.DestroyImmediate(bCap.GetComponent<Collider>());
            }

            // 3. REAL D:\3d\cobalt_city.zip Colossal Floating Ocean Citadel — SUNK to hide flat baseplate!
            var cityRoot = new GameObject("Cobalt_Citadel");
            var cityPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(CityGlbPath);
            var festiveLamps = new List<Light>();
            var cityPos = new Vector3(0f, -14.8f, -134f);
            if (cityPrefab != null)
            {
                var city = (GameObject)PrefabUtility.InstantiatePrefab(cityPrefab);
                city.name = "CobaltCity_Megastructure";
                city.transform.SetParent(cityRoot.transform, false);
                city.transform.position = cityPos;
                city.transform.rotation = Quaternion.Euler(0f, 14f, 0f);
                city.transform.localScale = new Vector3(1.18f, 1.18f, 1.18f);
                foreach (var mc in city.GetComponentsInChildren<MeshCollider>(true)) Object.DestroyImmediate(mc);
                foreach (var r in city.GetComponentsInChildren<Renderer>(true))
                {
                    var ms = r.sharedMaterials;
                    for (int i = 0; i < ms.Length; i++)
                    {
                        var m = ms[i]; if (m == null) continue;
                        string mn = m.name.ToLowerInvariant();
                        if (mn.Contains("city_lights") || mn.Contains("lower_lights") || mn.Contains("windows"))
                        {
                            var gm = new Material(m) { name = $"Mat_Emissive_{m.name}" };
                            gm.EnableKeyword("_EMISSION");
                            Color ec = mn.Contains("lower") ? new Color(0.14f, 0.90f, 1.0f) * 3.1f
                                     : mn.Contains("windows") ? new Color(0.22f, 0.50f, 0.78f) * 0.95f
                                     : new Color(1.0f, 0.80f, 0.42f) * 2.8f;
                            if (gm.HasProperty("_EmissionColor")) gm.SetColor("_EmissionColor", ec);
                            SaveMat(gm, $"{MatDir}/{gm.name}.mat");
                            ms[i] = gm;
                        }
                    }
                    r.sharedMaterials = ms;
                }
                var cb = CalcBounds(city);
                Debug.Log($"[ORYON] Mounted REAL CobaltCity.glb v2 size={cb.size:F1} min={cb.min:F1} max={cb.max:F1}");

                var cityGlowGo = new GameObject("Citadel_Beacon"); cityGlowGo.transform.SetParent(cityRoot.transform, false);
                cityGlowGo.transform.position = new Vector3(0f, 26f, -124f);
                var cg = cityGlowGo.AddComponent<Light>(); cg.type = LightType.Point;
                cg.color = new Color(0.22f, 0.86f, 1.0f); cg.intensity = 65f; cg.range = 160f;
                festiveLamps.Add(cg);
                pulseLights.Add(cg);

                var crownGlowGo = new GameObject("Citadel_CrownBeacon"); crownGlowGo.transform.SetParent(cityRoot.transform, false);
                crownGlowGo.transform.position = new Vector3(0f, 52f, -132f);
                var crg = crownGlowGo.AddComponent<Light>(); crg.type = LightType.Point;
                crg.color = new Color(1.0f, 0.80f, 0.44f); crg.intensity = 55f; crg.range = 140f;
                festiveLamps.Add(crg);
                pulseLights.Add(crg);
            }

            // 3b. Counter-Rotating Holographic Beacon Rings hovering above the Citadel Spire (continuous glowing sleek halos!)
            var holoOuter = BuildHoloRing("Cobalt_HoloRing_Outer", cityRoot.transform, new Vector3(0f, 50f, -134f), 26f, 0.78f, 32, cyanGlowMat, 11f);
            var holoInner = BuildHoloRing("Cobalt_HoloRing_Inner", cityRoot.transform, new Vector3(0f, 52f, -134f), 17f, 0.62f, 24, stripeMat, -15f);

            // 3c. Engineered Dark-Titanium Hydro-Caisson Waterline Collar Ring grounding the Ocean Station cleanly!
            var caissonHullMat = CreateSimpleMat(urpLit, "Mat_CaissonHull", new Color(0.16f, 0.20f, 0.26f), 0.52f, 0.72f);
            var collar = new GameObject("Cobalt_CaissonCollar");
            collar.transform.SetParent(cityRoot.transform, false);
            collar.transform.position = new Vector3(0f, -1.05f, -134f);
            for (int i = 0; i < 16; i++)
            {
                float a = (i / 16f) * Mathf.PI * 2f;
                Vector3 wp = new Vector3(Mathf.Cos(a) * 82.5f, 0f, Mathf.Sin(a) * 78.5f);
                var pier = GameObject.CreatePrimitive(PrimitiveType.Cube);
                pier.name = $"CaissonPier_{i}"; pier.transform.SetParent(collar.transform, false);
                pier.transform.localPosition = wp;
                pier.transform.localRotation = Quaternion.Euler(0f, -a * Mathf.Rad2Deg, 0f);
                pier.transform.localScale = new Vector3(4.5f, 2.2f, 26f);
                pier.GetComponent<Renderer>().sharedMaterial = caissonHullMat;
                Object.DestroyImmediate(pier.GetComponent<Collider>());

                var beacon = GameObject.CreatePrimitive(PrimitiveType.Cube);
                beacon.name = $"CaissonGlow_{i}"; beacon.transform.SetParent(collar.transform, false);
                beacon.transform.localPosition = wp + Vector3.up * 1.15f;
                beacon.transform.localRotation = Quaternion.Euler(0f, -a * Mathf.Rad2Deg, 0f);
                beacon.transform.localScale = new Vector3(1.2f, 0.22f, 18f);
                beacon.GetComponent<Renderer>().sharedMaterial = (i % 2 == 0) ? cyanGlowMat : stripeMat;
                Object.DestroyImmediate(beacon.GetComponent<Collider>());
            }

            // 3c. Three Sculpted Hovering Sci-Fi Shuttle Drones orbiting around the Citadel!
            var shuttleList = new List<Transform>();
            var bodyDarkMat = CreateSimpleMat(urpLit, "Mat_ShuttleHull", new Color(0.18f, 0.22f, 0.29f), 0.84f, 0.78f);
            Vector3[] shuttleInit = { new(68f, 20f, -132f), new(-52f, 30f, -168f), new(18f, 38f, -72f) };
            for (int i = 0; i < 3; i++)
            {
                var sh = BuildShuttleDrone($"Cobalt_Shuttle_{i}", cityRoot.transform, bodyDarkMat, i == 1 ? stripeMat : cyanGlowMat, i == 1 ? new Color(1f, 0.72f, 0.25f) : new Color(0.18f, 0.90f, 1f), out var sLight);
                sh.position = shuttleInit[i];
                shuttleList.Add(sh);
                pulseLights.Add(sLight);
            }

            // 4. Sleek Modern Glass-and-Steel Harbor Command Pavilion & Waterfront Lounge (matches Cobalt City!)
            BuildModernPavilion("Cobalt_HarborCafe", cityRoot.transform, new Vector3(-25f, 0f, -4.5f), new Vector3(11.0f, 5.2f, 6.2f), urpLit, caissonHullMat, cyanGlowMat, stripeMat, false);
            BuildModernPavilion("Cobalt_Terminal", cityRoot.transform, new Vector3(25f, 0f, -4.5f), new Vector3(12.2f, 5.8f, 6.6f), urpLit, caissonHullMat, cyanGlowMat, stripeMat, true);
            BuildObservationRoomInterior(urpLit, woodDiff, woodNrm, cyanGlowMat, stripeMat, new Vector3(25f, 0f, 1.8f), festiveLamps);

            // Sleek Promenade Streetlamps
            var bulbMat = CreateEmissiveMat(urpLit, "Mat_CobaltBulb", new Color(1f, 0.90f, 0.66f), new Color(3.6f, 2.5f, 1.1f));
            var streetLamps = new List<Light>();
            Vector3[] lampSpots = {
                new(-34f, 0f, -9.2f), new(-12f, 0f, -9.2f), new(12f, 0f, -9.2f), new(34f, 0f, -9.2f),
                new(-20f, 0f, 22.8f), new(20f, 0f, 22.8f),
            };
            for (int i = 0; i < lampSpots.Length; i++)
            {
                var lp = new GameObject($"Cobalt_Lamp_{i}"); lp.transform.SetParent(cityRoot.transform, false); lp.transform.position = lampSpots[i];
                var post = GameObject.CreatePrimitive(PrimitiveType.Cylinder); post.transform.SetParent(lp.transform, false);
                post.transform.localPosition = new Vector3(0f, 2.6f, 0f); post.transform.localScale = new Vector3(0.14f, 2.6f, 0.14f);
                post.GetComponent<Renderer>().sharedMaterial = poleMat;
                var arm = GameObject.CreatePrimitive(PrimitiveType.Cube); Object.DestroyImmediate(arm.GetComponent<Collider>());
                arm.transform.SetParent(lp.transform, false); arm.transform.localPosition = new Vector3(0f, 5.2f, 0.35f);
                arm.transform.localScale = new Vector3(0.12f, 0.12f, 0.80f); arm.GetComponent<Renderer>().sharedMaterial = poleMat;
                var bulb = GameObject.CreatePrimitive(PrimitiveType.Cube); Object.DestroyImmediate(bulb.GetComponent<Collider>());
                bulb.transform.SetParent(lp.transform, false); bulb.transform.localPosition = new Vector3(0f, 5.10f, 0.62f);
                bulb.transform.localScale = new Vector3(0.32f, 0.10f, 0.46f); bulb.GetComponent<Renderer>().sharedMaterial = bulbMat;
                var lg = new GameObject("LampLight"); lg.transform.SetParent(lp.transform, false); lg.transform.localPosition = new Vector3(0f, 4.9f, 0.55f);
                var lt = lg.AddComponent<Light>(); lt.type = LightType.Point; lt.color = new Color(1f, 0.86f, 0.60f); lt.intensity = 15f; lt.range = 18f;
                streetLamps.Add(lt);
            }

            // 4b. Ambient Sea-Spray Golden Coastal Motes (living atmosphere particles!)
            var moteGo = new GameObject("Cobalt_AmbientMotes");
            moteGo.transform.SetParent(envRoot.transform, false);
            moteGo.transform.position = new Vector3(0f, 3.0f, -6.0f);
            var ps = moteGo.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true; main.startLifetime = 6.5f; main.startSpeed = 0.55f; main.startSize = 0.12f;
            main.maxParticles = 140; main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.startColor = new Color(0.88f, 0.95f, 1.0f, 0.52f);
            var emit = ps.emission; emit.rateOverTime = 24f;
            var shape = ps.shape; shape.shapeType = ParticleSystemShapeType.Box; shape.scale = new Vector3(95f, 5.5f, 22f);
            var psr = moteGo.GetComponent<ParticleSystemRenderer>();
            psr.sharedMaterial = CreateEmissiveMat(urpLit, "Mat_CobaltMote", new Color(0.88f, 0.96f, 1f), new Color(0.65f, 1.15f, 1.45f));

            // 5. Harbor Palms (climbable!), Park Trees, Grazing Patches & Living Ecosystem
            var natureRoot = new GameObject("Cobalt_Nature");
            var grassCutMat = RealisticNatureHelper.GetOrCreateCutoutMat(urpLit, "Mat_GrassClumpCutout", RealisticNatureHelper.GrassTexPath, 0.34f);
            BuildHarborPalms(urpLit, lawnMat, grassCutMat, natureRoot.transform);
            for (int i = 0; i < 14; i++)
            {
                float tx = -42f + i * 6.5f;
                if (Mathf.Abs(tx) < 10f) continue;
                bool isPine = (i % 3 == 0);
                RealisticNatureHelper.PlaceRealTree(natureRoot.transform, $"HarborTree_{i}", isPine, isPine ? 11.5f : 8.5f, new Vector3(tx, 0f, 36.5f), i * 41f, true);
            }
            var grazeRoot = new GameObject("Cobalt_GrazingPatches"); grazeRoot.transform.SetParent(natureRoot.transform, false);
            RealisticNatureHelper.SpawnGrazingPatches(grazeRoot.transform, new[] {
                new Vector3(-36f, 0f, 27f), new Vector3(-28f, 0f, 30f), new Vector3(-18f, 0f, 27f),
                new Vector3(-10f, 0f, 31f), new Vector3( 10f, 0f, 31f), new Vector3( 18f, 0f, 27f),
                new Vector3( 28f, 0f, 30f), new Vector3( 36f, 0f, 27f), new Vector3(-32f, 0f, 33f),
                new Vector3( 32f, 0f, 33f),
            }, grassCutMat);

            // 6. Drivable & Upgraded Multi-Material Parked Fleet (seated cleanly ON boulevard top y=0.032!)
            var fleetRoot = new GameObject("Vehicles");
            var allCars = new List<ThunderVehicleController>();
            var thunder = BuildCar("Assets/ThirdParty/Thunder/Thunder_UAZ.glb", "Vehicle_Thunder", "Thunder", fleetRoot.transform,
                5.0f, new Vector3(11.5f, 0.032f, 16.5f), -90f, true, 24f, null, urpLit,
                new[] { "wheels_left_1", "wheels_right_1" }, new[] { "wheels_left_2", "wheels_right_2" }, new[] { "_whels" });
            if (thunder != null) allCars.Add(thunder);
            var crimsonGt = BuildCar("Assets/ThirdParty/Vehicles/SportsCar.glb", "Vehicle_Crimson_GT", "Crimson GT", fleetRoot.transform,
                4.55f, new Vector3(-9.5f, 0.032f, 16.5f), 90f, false, 30f, new Color(0.76f, 0.08f, 0.12f), urpLit,
                new[] { "frontleftwheel", "frontrightwheel" }, new[] { "backwheels" });
            if (crimsonGt != null) allCars.Add(crimsonGt);

            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.BeetlePath, "ShowCar_VW_Beetle", fleetRoot.transform, 4.15f, new Vector3(-11.5f, 0.002f, 4.5f), 180f, new Color(0.84f, 0.22f, 0.16f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetSedanPath, "ShowCar_Sedan", fleetRoot.transform, 4.65f, new Vector3(0.0f, 0.002f, 4.5f), 0f, new Color(0.18f, 0.56f, 0.62f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetCoupePath, "ShowCar_Coupe", fleetRoot.transform, 4.55f, new Vector3(11.5f, 0.002f, 4.5f), 180f, new Color(0.18f, 0.24f, 0.48f), urpLit);

            // 7. Hero, Companions & Harbor Officer Stan (facing Cobalt City!)
            var hero = PlaceCharacter("Assets/ThirdParty/Raccoon/Raccoon.glb", "Hero_Raccoon", 0.72f, new Vector3(-2.4f, 0f, 8.2f), 180f);
            Transform? heroT = hero != null ? hero.transform : null;
            if (hero != null)
            {
                var cc = hero.AddComponent<CharacterController>();
                cc.height = 0.78f; cc.radius = 0.34f; cc.center = new Vector3(0f, 0.40f, 0f); cc.stepOffset = 0.25f;
            }
            var robot = PlaceCharacter("Assets/ThirdParty/Robot/Robot.glb", "Companion_Robot", 1.55f, new Vector3(-5.2f, 0f, 7.2f), 165f);
            var george = PlaceCharacter("Assets/ThirdParty/Companions/George.glb", "Companion_George", 1.75f, new Vector3(0.6f, 0f, 7.2f), -160f);
            var leela = PlaceCharacter("Assets/ThirdParty/Companions/Leela.glb", "Companion_Leela", 1.68f, new Vector3(3.4f, 0f, 6.8f), -150f);
            var compList = new List<CompanionFollower>();
            var offs = new[] { new Vector3(-2.8f, 0f, -1.2f), new Vector3(2.8f, 0f, -1.2f), new Vector3(0.0f, 0f, -2.6f) };
            var cos = new[] { robot, george, leela };
            for (int i = 0; i < cos.Length; i++)
            {
                if (cos[i] == null) continue;
                var cf = cos[i]!.AddComponent<CompanionFollower>(); cf.Leader = heroT; cf.FollowOffset = offs[i]; compList.Add(cf);
            }
            var officer = PlaceCharacter("Assets/ThirdParty/NPCs/Ped_Stan.glb", "Cobalt_Officer_Stan", 1.76f, new Vector3(-8.0f, 0f, -6.5f), 90f);
            if (officer != null)
            {
                var ai = officer.AddComponent<NpcBehaviorAI>();
                ai.NpcName = "Officer Stan"; ai.Archetype = NpcArchetype.FriendlyNeighbor; ai.PlayerHero = heroT;
                ai.Waypoints = new[] { new Vector3(-8.0f, 0f, -6.5f), new Vector3(8.0f, 0f, -6.5f) };
                ai.WalkSpeed = 1.25f; ai.JogSpeed = 2.5f;
            }

            // 8. Living Harbor Ecosystem (12 Boids crows/gulls + 7 park AnimalBrainAI)
            var wildRoot = new GameObject("Cobalt_Wildlife");
            RealisticNatureHelper.SpawnBoidsFlock(natureRoot.transform, heroT, new Vector3(0f, 18.0f, -28f), 42f, 9.0f, 28.0f, 8, new[] {
                new Vector3(-12.5f, 0.80f, -10.7f), new Vector3(-11.4f, 0.80f, -10.7f),
                new Vector3(11.4f, 0.80f, -10.7f),  new Vector3(12.5f, 0.80f, -10.7f),
            }, urpLit);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.CatPath, "Park_Cat", "Cat", wildRoot.transform, 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(-18f, 0f, -6.0f), new Vector3(-14f, 0f, -5.0f) }, 0.95f, 2.5f, 1.0f, heroT, heroShy: 2.0f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Park_Rabbit_0", "Rabbit", wildRoot.transform, 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(-34f, 0f, 27f), new Vector3(-28f, 0f, 30f) }, 1.05f, 2.8f, 1.05f, heroT, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Park_Rabbit_1", "Rabbit", wildRoot.transform, 0.40f, AnimalDiet.SmallForager,
                new[] { new Vector3(18f, 0f, 27f), new Vector3(24f, 0f, 29f) }, 1.05f, 2.8f, 1.05f, heroT, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Fox.glb", "Park_Fox", "Fox", wildRoot.transform, 0.56f, AnimalDiet.SmallForager,
                new[] { new Vector3(32f, 0f, 29f), new Vector3(26f, 0f, 32f) }, 1.65f, 3.8f, 1.65f, heroT, heroShy: 3.2f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.KiwiPath, "Park_Kiwi", "Kiwi", wildRoot.transform, 0.48f, AnimalDiet.SmallForager,
                new[] { new Vector3(-12f, 0f, 30f), new Vector3(-18f, 0f, 28f) }, 0.72f, 2.0f, 0.75f, heroT, heroShy: 3.0f);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Deer.glb", "Park_Deer", "Deer", wildRoot.transform, 1.45f, AnimalDiet.Herbivore,
                new[] { new Vector3(-32f, 0f, 31f), new Vector3(-22f, 0f, 30f) }, 1.45f, 3.8f, 1.45f, heroT, heroShy: 4.5f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.StagPath, "Park_Stag", "Stag", wildRoot.transform, 1.66f, AnimalDiet.Herbivore,
                new[] { new Vector3(28f, 0f, 30f), new Vector3(18f, 0f, 29f) }, 1.48f, 3.8f, 1.48f, heroT, heroShy: 4.5f);

            // 9. System, Camera, Motion-Graphics Animator, Atmosphere, Audio, Battery
            var camGo = new GameObject("Main Camera"); camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>(); cam.clearFlags = CameraClearFlags.Skybox;
            cam.nearClipPlane = 0.2f; cam.farClipPlane = 2400f; cam.fieldOfView = 52f;
            camGo.AddComponent<AudioListener>();

            var sysGo = new GameObject("ORYON_System");
            var bridge = sysGo.AddComponent<OryonBackendBridge>();
            var travel = sysGo.AddComponent<SceneTravelManager>(); travel.ActiveSceneLabel = "Cobalt City";
            var atmo = sysGo.AddComponent<DayNightAtmosphere>();
            atmo.SunLight = sun; atmo.FillLight = fill;
            atmo.StreetLamps = streetLamps.ToArray(); atmo.FestiveLamps = festiveLamps.ToArray();
            atmo.Vehicles = allCars.ToArray(); atmo.Apply(TimePreset.Day);

            var citAnim = sysGo.AddComponent<CobaltCitadelAnimator>();
            citAnim.Shuttles = shuttleList.ToArray();
            citAnim.OrbitCenter = new Vector3(0f, 24f, -132f);
            citAnim.OrbitRadii = new[] { 78f, 98f, 114f };
            citAnim.OrbitHeights = new[] { 16f, 28f, 40f };
            citAnim.OrbitSpeeds = new[] { 0.24f, -0.17f, 0.14f };
            citAnim.HoloRings = new[] { holoOuter, holoInner };
            citAnim.HoloRingSpeeds = new[] { 16f, -24f };
            citAnim.PulseLights = pulseLights.ToArray();
            citAnim.OceanRenderer = ocean.GetComponent<Renderer>();
            citAnim.WaveScrollSpeed = new Vector2(0.022f, 0.015f);

            var wind = sysGo.AddComponent<WindAndNatureSystem>(); wind.BaseWind = 0.30f;
            var audioSys = sysGo.AddComponent<NatureAudioEngine>(); audioSys.ListenerTarget = heroT != null ? heroT : camGo.transform;
            var battery = sysGo.AddComponent<LaptopBatteryMonitor>(); battery.Bridge = bridge;
            var weather = sysGo.AddComponent<DecemberAtmosphere>(); weather.FollowTarget = heroT != null ? heroT : camGo.transform;

            var input = sysGo.AddComponent<OryonInputController>();
            input.Hero = heroT; input.Thunder = thunder; input.Vehicles = allCars.ToArray();
            input.Companions = compList.ToArray(); input.Atmosphere = atmo; input.Weather = weather;
            input.Battery = battery; input.MainCam = cam; input.Bridge = bridge;

            int pink = 0, total = 0;
            foreach (var r in Object.FindObjectsByType<Renderer>())
            {
                total++;
                foreach (var m in r.sharedMaterials)
                    if (m == null || m.shader == null || m.shader.name.Contains("Error") || m.shader.name.Contains("InternalError")) pink++;
            }
            int mCols = Object.FindObjectsByType<MeshCollider>().Length;
            Debug.Log($"[ORYON] CobaltCity v2 Audit: renderers={total}, missing_or_pink={pink}, meshColliders={mCols}, cars={allCars.Count}, shuttles={shuttleList.Count}");

            EditorSceneManager.SaveScene(scene, ScenePath);
            RealisticNatureHelper.EnsureAllFourBuildScenes();
            AssetDatabase.SaveAssets();

            WarmUpCamera(cam);
            RenderShot(cam, new Vector3(48f, 30f, 44f), new Vector3(0f, 14f, -108f), Path.Combine(ShotDir, "unity_cobalt_overview.png"));
            RenderShot(cam, new Vector3(-2.8f, 3.6f, 13.5f), new Vector3(0f, 18f, -124f), Path.Combine(ShotDir, "unity_cobalt_citadel_crew.png"));
            RenderShot(cam, new Vector3(-30f, 5.2f, 22f), new Vector3(14f, 4.5f, -6f), Path.Combine(ShotDir, "unity_cobalt_boulevard.png"));
            RenderShot(cam, new Vector3(380f, 2.0f, -376.4f), new Vector3(380f, 1.35f, -383.5f), Path.Combine(ShotDir, "unity_cobalt_interior_tv.png"));

            camGo.transform.position = new Vector3(-2.5f, 3.8f, 14.5f);
            camGo.transform.LookAt(new Vector3(0f, 16f, -124f));
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[ORYON] Phase 10 v2 Earth_CobaltCity built, animated & registered cleanly.");
        }

        private static void BuildModernPavilion(string name, Transform parent, Vector3 pos, Vector3 sz, Shader urpLit, Material steelMat, Material cyanGlow, Material amberGlow, bool isTerminal)
        {
            var root = new GameObject(name);
            root.transform.SetParent(parent, false);
            root.transform.position = pos;
            var bc = root.AddComponent<BoxCollider>();
            bc.center = new Vector3(0f, sz.y * 0.5f, 0f);
            bc.size = sz;

            var facadeMat = CreateSimpleMat(urpLit, $"Mat_{name}_Facade", new Color(0.82f, 0.85f, 0.90f), 0.38f, 0.18f);
            var glassMat = CreateSimpleMat(urpLit, $"Mat_{name}_Glass", new Color(0.10f, 0.28f, 0.42f), 0.94f, 0.35f);
            var accent = isTerminal ? cyanGlow : amberGlow;

            GameObject Part(PrimitiveType pt, string n, Vector3 lp, Vector3 sc, Material m)
            {
                var g = GameObject.CreatePrimitive(pt); g.name = n;
                g.transform.SetParent(root.transform, false);
                g.transform.localPosition = lp; g.transform.localScale = sc;
                g.GetComponent<Renderer>().sharedMaterial = m;
                Object.DestroyImmediate(g.GetComponent<Collider>());
                return g;
            }
            Part(PrimitiveType.Cube, "Base", new Vector3(0f, 0.22f, 0f), new Vector3(sz.x + 0.8f, 0.44f, sz.z + 0.8f), steelMat);
            Part(PrimitiveType.Cube, "Core", new Vector3(0f, sz.y * 0.46f + 0.22f, -0.4f), new Vector3(sz.x - 0.6f, sz.y * 0.86f, sz.z - 1.2f), facadeMat);
            Part(PrimitiveType.Cube, "GlassFront", new Vector3(0f, sz.y * 0.44f + 0.22f, sz.z * 0.45f - 0.15f), new Vector3(sz.x - 1.0f, sz.y * 0.72f, 0.16f), glassMat);
            for (float mx = -sz.x * 0.38f; mx <= sz.x * 0.38f; mx += sz.x * 0.19f)
                Part(PrimitiveType.Cube, $"Mullion_{mx:F1}", new Vector3(mx, sz.y * 0.46f + 0.22f, sz.z * 0.46f), new Vector3(0.18f, sz.y * 0.88f, 0.24f), steelMat);
            Part(PrimitiveType.Cube, "Roof", new Vector3(0f, sz.y, 0.65f), new Vector3(sz.x + 1.8f, 0.46f, sz.z + 2.2f), steelMat);
            Part(PrimitiveType.Cube, "RoofGlow", new Vector3(0f, sz.y - 0.16f, sz.z * 0.5f + 1.75f), new Vector3(sz.x + 1.75f, 0.12f, 0.16f), accent);
            Part(PrimitiveType.Cube, "EntryGlow", new Vector3(0f, 1.35f, sz.z * 0.48f), new Vector3(2.4f, 2.5f, 0.12f), isTerminal ? amberGlow : cyanGlow);
            if (isTerminal)
            {
                Part(PrimitiveType.Cylinder, "CommsMast", new Vector3(sz.x * 0.28f, sz.y + 1.6f, -0.8f), new Vector3(0.22f, 1.5f, 0.22f), steelMat);
                Part(PrimitiveType.Sphere, "CommsBeacon", new Vector3(sz.x * 0.28f, sz.y + 3.2f, -0.8f), new Vector3(0.45f, 0.45f, 0.45f), cyanGlow);
            }
        }

        private static Transform BuildHoloRing(string name, Transform parent, Vector3 pos, float radius, float thickness, int segments, Material glowMat, float tiltZ)
        {
            var root = new GameObject(name);
            root.transform.SetParent(parent, false);
            root.transform.position = pos;
            root.transform.rotation = Quaternion.Euler(0f, 0f, tiltZ);
            float segLen = (2f * Mathf.PI * radius / segments) * 0.88f;
            for (int i = 0; i < segments; i++)
            {
                float a = (i / (float)segments) * Mathf.PI * 2f;
                var seg = GameObject.CreatePrimitive(PrimitiveType.Cube);
                seg.name = $"{name}_Seg_{i}";
                seg.transform.SetParent(root.transform, false);
                seg.transform.localPosition = new Vector3(Mathf.Cos(a) * radius, 0f, Mathf.Sin(a) * radius);
                seg.transform.localRotation = Quaternion.Euler(0f, -a * Mathf.Rad2Deg, 0f);
                seg.transform.localScale = new Vector3(thickness, thickness * 0.9f, segLen);
                seg.GetComponent<Renderer>().sharedMaterial = glowMat;
                Object.DestroyImmediate(seg.GetComponent<Collider>());
            }
            return root.transform;
        }

        private static Transform BuildShuttleDrone(string name, Transform parent, Material hullMat, Material glowMat, Color lightCol, out Light thrusterLight)
        {
            var sh = new GameObject(name);
            sh.transform.SetParent(parent, false);

            GameObject Part(PrimitiveType pt, string n, Vector3 lp, Vector3 sc, Vector3 rot, Material m)
            {
                var g = GameObject.CreatePrimitive(pt); g.name = n;
                g.transform.SetParent(sh.transform, false);
                g.transform.localPosition = lp; g.transform.localRotation = Quaternion.Euler(rot); g.transform.localScale = sc;
                g.GetComponent<Renderer>().sharedMaterial = m;
                Object.DestroyImmediate(g.GetComponent<Collider>());
                return g;
            }
            // Sleek sculpted delta shuttle (~9m wingspan so clearly readable around the giant citadel!)
            Part(PrimitiveType.Cube, "Fuselage", Vector3.zero, new Vector3(2.2f, 1.1f, 6.2f), Vector3.zero, hullMat);
            Part(PrimitiveType.Cube, "Nose", new Vector3(0f, -0.05f, 3.6f), new Vector3(1.5f, 0.72f, 2.2f), new Vector3(8f, 0f, 0f), hullMat);
            Part(PrimitiveType.Cube, "Canopy", new Vector3(0f, 0.56f, 1.2f), new Vector3(1.4f, 0.45f, 2.4f), Vector3.zero, glowMat);
            Part(PrimitiveType.Cube, "Wings", new Vector3(0f, -0.08f, -0.4f), new Vector3(9.4f, 0.24f, 2.6f), new Vector3(0f, 0f, 0f), hullMat);
            Part(PrimitiveType.Cube, "WingTipL", new Vector3(-4.6f, 0.25f, -0.8f), new Vector3(0.28f, 1.1f, 1.6f), Vector3.zero, glowMat);
            Part(PrimitiveType.Cube, "WingTipR", new Vector3( 4.6f, 0.25f, -0.8f), new Vector3(0.28f, 1.1f, 1.6f), Vector3.zero, glowMat);
            Part(PrimitiveType.Sphere, "ThrusterL", new Vector3(-1.35f, -0.05f, -3.4f), new Vector3(0.95f, 0.95f, 1.9f), Vector3.zero, glowMat);
            Part(PrimitiveType.Sphere, "ThrusterR", new Vector3( 1.35f, -0.05f, -3.4f), new Vector3(0.95f, 0.95f, 1.9f), Vector3.zero, glowMat);

            var lg = new GameObject("ShuttleGlow");
            lg.transform.SetParent(sh.transform, false);
            lg.transform.localPosition = new Vector3(0f, 0f, -4.4f);
            thrusterLight = lg.AddComponent<Light>();
            thrusterLight.type = LightType.Point;
            thrusterLight.color = lightCol;
            thrusterLight.intensity = 28f;
            thrusterLight.range = 42f;
            return sh.transform;
        }

        private static void BuildObservationRoomInterior(Shader urpLit, Texture2D? woodDiff, Texture2D? woodNrm, Material cyanGlow, Material amberGlow, Vector3 doorOutside, List<Light> festiveLamps)
        {
            var room = new GameObject("Cobalt_ControlRoom_Interior");
            Vector3 rc = new Vector3(380f, 0f, -380f); room.transform.position = rc;
            var flMat = CreateSimpleMat(urpLit, "Mat_CC_Floor", new Color(0.62f, 0.50f, 0.38f), 0.36f, 0.08f);
            if (woodDiff != null) { flMat.SetTexture("_BaseMap", woodDiff); flMat.SetTextureScale("_BaseMap", new Vector2(4f, 4f)); }
            if (woodNrm != null) { flMat.SetTexture("_BumpMap", woodNrm); flMat.SetTextureScale("_BumpMap", new Vector2(4f, 4f)); flMat.SetFloat("_BumpScale", 0.25f); flMat.EnableKeyword("_NORMALMAP"); }
            EditorUtility.SetDirty(flMat);

            var wlMat = CreateSimpleMat(urpLit, "Mat_CC_Wall", new Color(0.92f, 0.88f, 0.82f), 0.20f);
            var trimMat = CreateSimpleMat(urpLit, "Mat_CC_Trim", new Color(0.28f, 0.24f, 0.22f), 0.32f, 0.22f);
            var rgMat = CreateSimpleMat(urpLit, "Mat_CC_Rug", new Color(0.78f, 0.44f, 0.16f), 0.12f);
            void Box(string n, Vector3 lp, Vector3 sc, Material m, bool col = true)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = n;
                g.transform.SetParent(room.transform, false); g.transform.localPosition = lp; g.transform.localScale = sc;
                g.GetComponent<Renderer>().sharedMaterial = m;
                if (!col) Object.DestroyImmediate(g.GetComponent<Collider>());
            }
            Box("CC_Floor", new Vector3(0f, -0.1f, 0f), new Vector3(10.5f, 0.2f, 8.5f), flMat);
            Box("CC_Rug",   new Vector3(0f, 0.02f, 0f), new Vector3(5.0f, 0.02f, 3.6f), rgMat, false);
            Box("CC_Ceil",  new Vector3(0f, 4.1f, 0f),  new Vector3(10.5f, 0.2f, 8.5f), wlMat);
            Box("CC_N", new Vector3(0f, 2f, -4.15f), new Vector3(10.5f, 4.2f, 0.25f), wlMat);
            Box("CC_S", new Vector3(0f, 2f,  4.15f), new Vector3(10.5f, 4.2f, 0.25f), wlMat);
            Box("CC_W", new Vector3(-5.15f, 2f, 0f), new Vector3(0.25f, 4.2f, 8.5f), wlMat);
            Box("CC_E", new Vector3( 5.15f, 2f, 0f), new Vector3(0.25f, 4.2f, 8.5f), wlMat);
            // Architectural baseboard & recessed ceiling light strips
            Box("CC_BaseN", new Vector3(0f, 0.12f, -4.0f), new Vector3(10.2f, 0.24f, 0.08f), trimMat, false);
            Box("CC_CoveL", new Vector3(-4.0f, 3.92f, 0f), new Vector3(0.12f, 0.06f, 6.2f), amberGlow, false);
            Box("CC_CoveR", new Vector3( 4.0f, 3.92f, 0f), new Vector3(0.12f, 0.06f, 6.2f), cyanGlow, false);
            // Recessed mullioned skyline viewport windows flanking the TV
            foreach (float wx in new[] { -3.3f, 3.3f })
            {
                var glassMat = wx < 0 ? cyanGlow : amberGlow;
                Box($"CC_WinFrame_{wx:0}", new Vector3(wx, 2.35f, -3.96f), new Vector3(2.2f, 1.15f, 0.08f), trimMat, false);
                Box($"CC_WinGlow_{wx:0}",  new Vector3(wx, 2.35f, -3.90f), new Vector3(2.0f, 0.96f, 0.04f), glassMat, false);
                Box($"CC_WinBarV_{wx:0}",  new Vector3(wx, 2.35f, -3.86f), new Vector3(0.06f, 1.00f, 0.04f), trimMat, false);
                Box($"CC_WinBarH_{wx:0}",  new Vector3(wx, 2.35f, -3.86f), new Vector3(2.05f, 0.05f, 0.04f), trimMat, false);
            }

            RealisticNatureHelper.AttachInteractiveTV(room.transform, new Vector3(0f, 0.36f, -3.35f), rc, 0f, urpLit, "Cobalt");
            PlaceStatic("Assets/ThirdParty/Furniture/Sofa.glb", "CC_Sofa", room.transform, 1.05f, rc + new Vector3(0f, 0f, 0.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Props/Table.glb", "CC_Table", room.transform, 0.56f, rc + new Vector3(0f, 0f, -1.2f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Desk.glb", "CC_Desk", room.transform, 0.92f, rc + new Vector3(-3.4f, 0f, -2.5f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "CC_Chair", room.transform, 0.92f, rc + new Vector3(-3.4f, 0f, -1.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Houseplant.glb", "CC_Plant", room.transform, 1.3f, rc + new Vector3(3.9f, 0f, -2.6f), 0f, false);

            var lg = new GameObject("CC_Lamp"); lg.transform.SetParent(room.transform, false); lg.transform.localPosition = new Vector3(0f, 3.4f, 0.4f);
            var lt = lg.AddComponent<Light>(); lt.type = LightType.Point; lt.color = new Color(1f, 0.84f, 0.58f); lt.intensity = 44f; lt.range = 20f;
            festiveLamps.Add(lt);
            var lfg = new GameObject("CC_FillLamp"); lfg.transform.SetParent(room.transform, false); lfg.transform.localPosition = new Vector3(0f, 2.5f, -2.2f);
            var lft = lfg.AddComponent<Light>(); lft.type = LightType.Point; lft.color = new Color(1f, 0.86f, 0.66f); lft.intensity = 18f; lft.range = 14f;
            festiveLamps.Add(lft);

            var enterGo = new GameObject("Cobalt_Terminal_Enter"); enterGo.transform.position = doorOutside + Vector3.up * 0.8f;
            var ep = enterGo.AddComponent<BuildingDoorPortal>();
            ep.Label = "Harbor Control Room"; ep.PromptAction = "enter"; ep.IsExitDoor = false;
            ep.DestinationPosition = rc + new Vector3(0f, 0.06f, 2.8f); ep.DestinationYaw = 180f; ep.InteractRadius = 5.4f;

            var exitGo = new GameObject("Cobalt_Terminal_Exit"); exitGo.transform.position = rc + new Vector3(0f, 0.05f, 3.4f);
            var xp = exitGo.AddComponent<BuildingDoorPortal>();
            xp.Label = "Cobalt Harbor"; xp.PromptAction = "exit"; xp.IsExitDoor = true;
            xp.DestinationPosition = doorOutside + new Vector3(0f, 0.06f, 1.8f); xp.DestinationYaw = 0f; xp.InteractRadius = 4.6f;
        }

        private static void BuildHarborPalms(Shader urpLit, Material lawnMat, Material grassCutMat, Transform parent)
        {
            var palmPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/CoconutPalm.glb");
            if (palmPrefab == null) return;
            var bark = CreateSimpleMat(urpLit, "Mat_CobaltPalmBark", new Color(0.38f, 0.24f, 0.14f), 0.12f);
            var leaf = CreateSimpleMat(urpLit, "Mat_CobaltPalmLeaf", new Color(0.18f, 0.46f, 0.20f), 0.16f);
            var nut  = CreateSimpleMat(urpLit, "Mat_CobaltCoconut", new Color(0.28f, 0.16f, 0.08f), 0.14f);
            var planterMat = CreateSimpleMat(urpLit, "Mat_CobaltPlanter", new Color(0.62f, 0.65f, 0.70f), 0.24f);
            Vector4[] spots = { new(-16.5f, 0f, -5.5f, 10.2f), new(16.5f, 0f, -5.5f, 10.6f) };
            for (int i = 0; i < spots.Length; i++)
            {
                var planter = GameObject.CreatePrimitive(PrimitiveType.Cube);
                planter.name = $"Palm_Planter_{i}"; planter.transform.SetParent(parent, false);
                planter.transform.position = new Vector3(spots[i].x, 0.10f, spots[i].z);
                planter.transform.localScale = new Vector3(2.8f, 0.20f, 2.8f);
                planter.GetComponent<Renderer>().sharedMaterial = planterMat;
                Object.DestroyImmediate(planter.GetComponent<Collider>());

                var bed = GameObject.CreatePrimitive(PrimitiveType.Cube);
                bed.name = $"Palm_Bed_{i}"; bed.transform.SetParent(parent, false);
                bed.transform.position = new Vector3(spots[i].x, 0.21f, spots[i].z);
                bed.transform.localScale = new Vector3(2.35f, 0.04f, 2.35f);
                bed.GetComponent<Renderer>().sharedMaterial = lawnMat;
                Object.DestroyImmediate(bed.GetComponent<Collider>());

                RealisticNatureHelper.SpawnGrassClump(parent, $"Palm_Tuft_{i}", new Vector3(spots[i].x + 0.65f, 0.22f, spots[i].z - 0.55f), 0.9f, 0.55f, grassCutMat, i * 65f);

                var p = (GameObject)PrefabUtility.InstantiatePrefab(palmPrefab);
                p.name = $"Palm_{i}"; p.transform.SetParent(parent, false);
                PrefabUtility.UnpackPrefabInstance(p, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                p.transform.rotation = Quaternion.Euler(0f, i * 115f, 0f);
                foreach (var r in p.GetComponentsInChildren<Renderer>(true).ToList())
                    if (r.sharedMaterials.Any(m => m != null && m.name.Contains("Material.002")))
                        Object.DestroyImmediate(r.gameObject);
                NormalizeAndGround(p, spots[i].w, new Vector3(spots[i].x, spots[i].y, spots[i].z));
                foreach (var r in p.GetComponentsInChildren<Renderer>(true))
                {
                    var ms = r.sharedMaterials;
                    for (int k = 0; k < ms.Length; k++)
                    {
                        string mn = ms[k] != null ? ms[k].name : "";
                        ms[k] = mn.Contains("Material.003") ? leaf : (mn.Contains("Material.004") ? nut : bark);
                    }
                    r.sharedMaterials = ms;
                }
                var cap = p.AddComponent<CapsuleCollider>(); cap.center = new Vector3(0f, 3.2f, 0f); cap.radius = 0.55f; cap.height = 6.5f;
                var cl = p.AddComponent<PalmClimber>();
                cl.Label = $"Harbor Palm #{i + 1}"; cl.ClimbHeight = spots[i].w * 0.72f;
                cl.TrunkOffsetRadius = 0.58f; cl.InteractRadius = 4.2f;
                cl.LocalTrunkPoints = new[] { new Vector3(0,0,0), new Vector3(0,1.5f,0), new Vector3(0,3f,0), new Vector3(0,4.5f,0), new Vector3(0,6f,0) };
            }
        }

        private static ThunderVehicleController? BuildCar(
            string assetPath, string goName, string displayName, Transform parent,
            float targetMaxSpan, Vector3 pos, float yaw, bool canFly, float driveSpeed,
            Color? paintOverride, Shader urpLit, string[] frontKeys, string[] rearKeys, string[]? ignoreKeys = null)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            if (prefab == null) return null;
            var root = new GameObject(goName); root.transform.SetParent(parent, false);
            var model = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            model.name = "Model"; model.transform.SetParent(root.transform, false);
            PrefabUtility.UnpackPrefabInstance(model, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            if (paintOverride.HasValue)
            {
                var paint = CreateSimpleMat(urpLit, $"{goName}_Paint", paintOverride.Value, 0.86f, 0.45f);
                var tire = CreateSimpleMat(urpLit, $"{goName}_Tire", new Color(0.09f, 0.09f, 0.10f), 0.18f);
                var glass = CreateSimpleMat(urpLit, $"{goName}_Glass", new Color(0.08f, 0.13f, 0.18f), 0.94f, 0.25f);
                var rim = CreateSimpleMat(urpLit, $"{goName}_Rim", new Color(0.80f, 0.82f, 0.85f), 0.88f, 0.90f);
                var hl = CreateEmissiveMat(urpLit, $"{goName}_GLB_HL", new Color(1f, 0.94f, 0.75f), new Color(3f, 2.5f, 1.5f));
                var tl = CreateEmissiveMat(urpLit, $"{goName}_GLB_TL", new Color(0.9f, 0.08f, 0.05f), new Color(2.4f, 0.08f, 0.05f));
                foreach (var r in model.GetComponentsInChildren<Renderer>(true))
                {
                    var ms = r.sharedMaterials;
                    for (int i = 0; i < ms.Length; i++)
                    {
                        if (ms[i] == null) continue;
                        string mn = ms[i].name.ToLowerInvariant();
                        if (mn.StartsWith("black") || mn.Contains("tire")) ms[i] = tire;
                        else if (mn.Contains("headlight")) ms[i] = hl;
                        else if (mn.Contains("taillight")) ms[i] = tl;
                        else if (mn.Contains("window") || mn.Contains("glass")) ms[i] = glass;
                        else if (mn.Contains("grey") || mn.Contains("rim")) ms[i] = rim;
                        else ms[i] = paint;
                    }
                    r.sharedMaterials = ms;
                }
            }
            var b0 = CalcBounds(model);
            model.transform.localScale *= (targetMaxSpan / Mathf.Max(0.001f, Mathf.Max(b0.size.x, b0.size.z)));
            var b1 = CalcBounds(model); model.transform.position += new Vector3(-b1.center.x, -b1.min.y, -b1.center.z);
            var fb = CalcBounds(model);
            var bc = root.AddComponent<BoxCollider>(); bc.center = fb.center; bc.size = new Vector3(fb.size.x * 0.92f, fb.size.y * 0.90f, fb.size.z * 0.92f);
            var rb = root.AddComponent<Rigidbody>(); rb.isKinematic = true; rb.useGravity = false;
            var ctrl = root.AddComponent<ThunderVehicleController>();
            ctrl.DisplayName = displayName; ctrl.CanFly = canFly; ctrl.DriveSpeed = driveSpeed; ctrl.HideRidersInsideCabin = true;
            var steerList = new List<Transform>(); var fSpin = new List<Transform>(); var rSpin = new List<Transform>();
            foreach (var r in model.GetComponentsInChildren<Renderer>(true).ToList())
            {
                string rn = r.name.ToLowerInvariant();
                if (ignoreKeys != null && ignoreKeys.Any(k => rn.Contains(k))) continue;
                bool isF = frontKeys.Any(k => rn.Contains(k)), isR = rearKeys.Any(k => rn.Contains(k));
                if (!isF && !isR) continue;
                Vector3 wp = r.bounds.center;
                if (isF)
                {
                    var st = new GameObject($"Steer_{r.name}"); st.transform.SetParent(root.transform, false); st.transform.position = wp;
                    var sp = new GameObject($"Spin_{r.name}"); sp.transform.SetParent(st.transform, false); sp.transform.localPosition = Vector3.zero;
                    r.transform.SetParent(sp.transform, true); steerList.Add(st.transform); fSpin.Add(sp.transform);
                }
                else
                {
                    var sp = new GameObject($"Spin_{r.name}"); sp.transform.SetParent(root.transform, false); sp.transform.position = wp;
                    r.transform.SetParent(sp.transform, true); rSpin.Add(sp.transform);
                }
            }
            ctrl.FrontSteerPivots = steerList.ToArray(); ctrl.FrontSpinPivots = fSpin.ToArray(); ctrl.RearSpinPivots = rSpin.ToArray();
            var seats = new List<Transform>();
            for (int i = 0; i < 4; i++)
            {
                var st = new GameObject($"Seat_{i}"); st.transform.SetParent(root.transform, false);
                st.transform.localPosition = new Vector3((i % 2 == 0 ? -0.4f : 0.4f), Mathf.Min(0.45f, fb.max.y - 0.85f), i < 2 ? 0.2f : -0.45f);
                seats.Add(st.transform);
            }
            ctrl.SeatAnchors = seats.ToArray();
            var hls = new List<Light>();
            foreach (float sx in new[] { -0.62f, 0.62f })
            {
                var lg = new GameObject("HL"); lg.transform.SetParent(root.transform, false);
                lg.transform.localPosition = new Vector3(sx, 0.72f, fb.max.z + 0.08f);
                var sp = lg.AddComponent<Light>(); sp.type = LightType.Spot; sp.color = new Color(1f, 0.94f, 0.80f); sp.intensity = 18f; sp.range = 28f; sp.spotAngle = 62f;
                hls.Add(sp);
            }
            ctrl.Headlights = hls.ToArray();
            root.transform.SetPositionAndRotation(pos, Quaternion.Euler(0f, yaw, 0f));
            ctrl.SetLights(true);
            return ctrl;
        }

        private static GameObject? PlaceCharacter(string assetPath, string goName, float targetH, Vector3 pos, float yawDeg)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath); if (pf == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf); go.name = goName; go.transform.rotation = Quaternion.Euler(0f, yawDeg, 0f);
            var leg = go.GetComponentInChildren<Animation>(true);
            if (leg == null)
            {
                var clips = AssetDatabase.LoadAllAssetsAtPath(assetPath).OfType<AnimationClip>().ToList();
                if (clips.Count > 0) { leg = go.AddComponent<Animation>(); foreach (var c in clips) { c.legacy = true; leg.AddClip(c, c.name); } }
            }
            if (leg != null)
            {
                string? idle = CompanionFollower.FindClip(leg, new[] { "idle", "standing" });
                if (!string.IsNullOrEmpty(idle) && leg[idle]?.clip != null)
                { leg[idle].clip.SampleAnimation(leg.gameObject, 0.25f); leg.clip = leg[idle].clip; leg.playAutomatically = true; leg.wrapMode = WrapMode.Loop; }
            }
            NormalizeAndGround(go, targetH, pos); return go;
        }

        private static GameObject? PlaceStatic(string path, string name, Transform parent, float targetH, Vector3 pos, float yaw, bool addCol)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path); if (pf == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf); go.name = name; go.transform.SetParent(parent, false); go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            NormalizeAndGround(go, targetH, pos);
            if (addCol)
            {
                var b = CalcBounds(go); var bc = go.AddComponent<BoxCollider>(); bc.center = go.transform.InverseTransformPoint(b.center);
                Vector3 ls = go.transform.lossyScale;
                bc.size = new Vector3(b.size.x / Mathf.Max(0.001f, Mathf.Abs(ls.x)), b.size.y / Mathf.Max(0.001f, Mathf.Abs(ls.y)), b.size.z / Mathf.Max(0.001f, Mathf.Abs(ls.z)));
            }
            return go;
        }

        private static Mesh BuildOceanGridMesh(string name, float width, float depth, int segs)
        {
            var mesh = new Mesh { name = name, indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
            int vCount = (segs + 1) * (segs + 1);
            var verts = new Vector3[vCount];
            var uvs = new Vector2[vCount];
            var tris = new int[segs * segs * 6];
            for (int z = 0; z <= segs; z++)
                for (int x = 0; x <= segs; x++)
                {
                    int idx = z * (segs + 1) + x;
                    float u = x / (float)segs, v = z / (float)segs;
                    verts[idx] = new Vector3((u - 0.5f) * width, 0f, (v - 0.5f) * depth);
                    uvs[idx] = new Vector2(u, v);
                }
            int ti = 0;
            for (int z = 0; z < segs; z++)
                for (int x = 0; x < segs; x++)
                {
                    int i0 = z * (segs + 1) + x;
                    tris[ti++] = i0; tris[ti++] = i0 + segs + 1; tris[ti++] = i0 + 1;
                    tris[ti++] = i0 + 1; tris[ti++] = i0 + segs + 1; tris[ti++] = i0 + segs + 2;
                }
            mesh.vertices = verts; mesh.uv = uvs; mesh.triangles = tris;
            mesh.RecalculateNormals(); mesh.RecalculateBounds();
            string mp = $"{MatDir}/{name}.asset";
            if (AssetDatabase.LoadAssetAtPath<Mesh>(mp) != null) AssetDatabase.DeleteAsset(mp);
            AssetDatabase.CreateAsset(mesh, mp);
            return mesh;
        }

        private static Texture2D? GetOrCreateOceanWaveNormal(string assetPath)
        {
            string normPath = assetPath.Replace("\\", "/");
            Directory.CreateDirectory(Path.GetDirectoryName(normPath) ?? "Assets/ThirdParty/CobaltCity/Textures");
            const int S = 256;
            var tex = new Texture2D(S, S, TextureFormat.RGB24, false);
            float H(int x, int y)
            {
                float u = x / (float)S * Mathf.PI * 2f;
                float v = y / (float)S * Mathf.PI * 2f;
                return Mathf.Sin(u * 2f + v * 1f) * 0.35f
                     + Mathf.Sin(u * 3f - v * 2f + 1.1f) * 0.25f
                     + Mathf.Sin(u * 5f + v * 4f + 2.3f) * 0.16f
                     + Mathf.Cos(u * 1f - v * 6f + 0.7f) * 0.14f
                     + Mathf.Sin(u * 7f - v * 5f + 0.4f) * 0.10f;
            }
            var cols = new Color[S * S];
            for (int y = 0; y < S; y++)
                for (int x = 0; x < S; x++)
                {
                    float dx = (H((x + 1) % S, y) - H((x + S - 1) % S, y)) * 0.85f;
                    float dy = (H(x, (y + 1) % S) - H(x, (y + S - 1) % S)) * 0.85f;
                    Vector3 n = new Vector3(-dx, -dy, 1f).normalized;
                    cols[y * S + x] = new Color(n.x * 0.5f + 0.5f, n.y * 0.5f + 0.5f, n.z * 0.5f + 0.5f, 1f);
                }
            tex.SetPixels(cols);
            tex.Apply();
            File.WriteAllBytes(normPath, tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
            AssetDatabase.ImportAsset(normPath, ImportAssetOptions.ForceSynchronousImport);
            var ti = AssetImporter.GetAtPath(normPath) as TextureImporter;
            if (ti != null)
            {
                ti.textureType = TextureImporterType.NormalMap;
                ti.wrapMode = TextureWrapMode.Repeat;
                ti.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(normPath);
        }

        private static Texture2D? LoadNormal(string path)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti != null && ti.textureType != TextureImporterType.NormalMap) { ti.textureType = TextureImporterType.NormalMap; ti.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
        private static Material CreateSimpleMat(Shader s, string name, Color c, float smooth, float metal = 0f)
        {
            var m = new Material(s) { name = name };
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", c);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", smooth);
            if (m.HasProperty("_Metallic")) m.SetFloat("_Metallic", metal);
            SaveMat(m, $"{MatDir}/{name}.mat"); return m;
        }
        private static Material CreateEmissiveMat(Shader s, string name, Color baseCol, Color emissive)
        {
            var m = CreateSimpleMat(s, name, baseCol, 0.45f);
            m.EnableKeyword("_EMISSION"); if (m.HasProperty("_EmissionColor")) m.SetColor("_EmissionColor", emissive);
            EditorUtility.SetDirty(m); return m;
        }
        private static void SaveMat(Material m, string path)
        {
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null) AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(m, path);
        }
        private static Bounds CalcBounds(GameObject go)
        {
            var rs = go.GetComponentsInChildren<Renderer>(true);
            if (rs.Length == 0) return new Bounds(go.transform.position, Vector3.one);
            var b = rs[0].bounds; for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds); return b;
        }
        private static void NormalizeAndGround(GameObject go, float targetH, Vector3 pos)
        {
            var b0 = CalcBounds(go); if (targetH > 0f && b0.size.y > 0.001f) go.transform.localScale *= (targetH / b0.size.y);
            var b1 = CalcBounds(go); go.transform.position += new Vector3(pos.x - b1.center.x, pos.y - b1.min.y, pos.z - b1.center.z);
        }
        private static void WarmUpCamera(Camera cam)
        {
            var rt = new RenderTexture(640, 360, 24); cam.targetTexture = rt;
            cam.Render(); cam.Render(); cam.targetTexture = null; RenderTexture.active = null; rt.Release();
            Object.DestroyImmediate(rt);
        }
        private static void RenderShot(Camera cam, Vector3 pos, Vector3 lookAt, string outPath)
        {
            var rt = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32);
            cam.transform.position = pos; cam.transform.LookAt(lookAt); cam.targetTexture = rt;
            cam.Render(); RenderTexture.active = rt;
            var tex = new Texture2D(1280, 720, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0); tex.Apply();
            File.WriteAllBytes(outPath, tex.EncodeToPNG());
            cam.targetTexture = null; RenderTexture.active = null; rt.Release();
            Object.DestroyImmediate(rt); Object.DestroyImmediate(tex);
        }
    }
}
