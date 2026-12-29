# ORYON Unity 6 URP Source Code (`C:\OryonUnity` mirror)

This directory mirrors **all 72 C# source scripts, custom HLSL shaders, Unity Editor world-builders, EditMode/PlayMode automated tests, and `EditorBuildSettings.asset`** from the local Unity 6 (`6000.7.1f1`) project (`C:\OryonUnity`) so judges and reviewers can browse and audit every single line directly on GitHub without downloading multi-gigabyte binary `.glb` assets or `Builds/` (`2.17 GB` standalone `ORYON.exe`).

## Layout
- `Assets/Scripts/AI/` — `OryonLocalJepaBrain.cs` (8-D on-device JEPA world model), `OryonAStarGrid.cs` (2D A* pathfinding), `JepaAgentVisual.cs` (3D spatial Sarvam AI speech), `AnimalBrainAI.cs`, `NpcBehaviorAI.cs`, `CompanionFollower.cs`, `BoidsFlockAI.cs`, `TrafficCarAI.cs`
- `Assets/Scripts/Vehicles/` — `ThunderVehicleController.cs` (GTA-feel driving/flight, wheel pivots, slope pitch, suspension), `VehicleAudioEngine.cs`
- `Assets/Scripts/World/` — `OryonWorldBounds.cs` (water/tree-canopy guard), `HighwayPortalGate.cs` (seamless vehicle carryover across 12 worlds), `SceneTravelManager.cs`, `BuildingDoorPortal.cs`, `CobaltCitadelAnimator.cs`, `NatureAudioEngine.cs`, `PalmClimber.cs`, `InteractiveTV.cs`, `CampfireFlicker.cs`
- `Assets/Scripts/Core/` — `OryonBackendBridge.cs` (WebSocket + HTTP JEPA/Sarvam/voice bridge), `OryonWorldCatalog.cs`
- `Assets/Scripts/Input/` — `OryonInputController.cs` (WASD/mouse/voice control + minimap + world map)
- `Assets/Editor/` — Automated builders for all **12 connected Earth worlds**, `UpgradeAllWorldsEditor.cs`, `BuildProductionWindows.cs`, `FullAll9VisualAndPerfAudit.cs`, `CaptureNew4QA.cs`, `FixExtraWorldsOrientation.cs`
- `Assets/Shaders/` — Custom HLSL ocean waves & surf foam shaders
- `Assets/Tests/` — **55 EditMode + 17 PlayMode = 72 Unity automated tests**
- `ProjectSettings/EditorBuildSettings.asset` — All **12** registered Earth scenes (`Home`, `Puranadu`, `Camping`, `Meadow`, `MotelRoad`, `SnowPeak`, `CobaltCity`, `LastTide`, `BridgeBay`, `FantasticCity`, `AbandonedCity`, `FantasyVillage`)
