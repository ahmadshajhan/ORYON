/**
 * Single source of truth for ORYON 3D world layout, static colliders, and orbital space altitude.
 * Validated automatically by tests/test_phase3_world_placement.py (0 overlaps, 0 floating/sunk objects).
 */

export const SPACE_BASE_Y = 140.0;
export const CLOUD_DECK_Y = 54.0;
export const EARTH_ORBIT_CENTER: [number, number, number] = [0, 52.0, -34.0];
export const EARTH_ORBIT_RADIUS = 64.0;

export const STATION_CENTER: [number, number, number] = [0, SPACE_BASE_Y, -8.0];
export const STATION_HERO_STAND: [number, number, number] = [0.0, SPACE_BASE_Y + 0.05, -7.2];
export const STATION_HERO_TELESCOPE: [number, number, number] = [2.05, SPACE_BASE_Y + 0.05, -8.85];
export const STATION_HERO_CHAIR: [number, number, number] = [-2.2, SPACE_BASE_Y, -8.6];
export const STATION_DOCK_POS: [number, number, number] = [8.2, SPACE_BASE_Y, -8.0];

export const ROCKET_PAD_POS: [number, number, number] = [23.8, 0.04, -3.8];
export const CLIMB_PALM_POS: [number, number, number] = [9.8, 0.0, 0.8];
export const COCONUT_BASKET_POS: [number, number, number] = [7.6, 0.0, 4.6];
export const LAKE_CENTER: [number, number] = [15.6, 7.2];
export const LAKE_RADIUS = 5.2;
export const FISHING_SPOT: [number, number, number] = [12.3, 0.28, 7.2];

export const HERO_CHAIR_POS: [number, number, number] = [-5.1, 0.05, 6.6];
export const HERO_CHAIR_SIT_POS: [number, number, number] = [-4.95, 0.0, 6.6];
export const HERO_CHAIR_YAW = Math.PI * 0.5;

export const EQUIP_DESK_POS: [number, number, number] = [-9.8, 0.0, 7.6];
export const BOOKCASE_POS: [number, number, number] = [-11.8, 0.0, 8.2];
export const GIANT_MUSH_LEFT_POS: [number, number, number] = [-9.2, 0.0, 11.4];
export const GIANT_MUSH_RIGHT_POS: [number, number, number] = [10.4, 0.0, 11.4];

export const WINDMILL_POS: [number, number, number] = [-34.0, 0.0, -24.0];
export const OPEN_BARN_POS: [number, number, number] = [-29.0, 0.0, -34.0];
export const WEST_FARM_POS: [number, number] = [-23.0, -24.5];
export const EAST_FARM_POS: [number, number] = [27.5, -28.0];
export const BARN_POS: [number, number, number] = [39.0, 0.0, -28.0];
export const SILO_POS: [number, number, number] = [46.5, 0.0, -23.0];
export const SMALL_BARN_POS: [number, number, number] = [19.5, 0.0, -35.0];
export const ROCKS_LEFT_POS: [number, number, number] = [-14.5, 0.0, -5.5];
export const ROCKS_RIGHT_POS: [number, number, number] = [19.2, 0.0, 0.2];
export const CAR_LEFT_POS: [number, number, number] = [-12.8, 0.0, 14.5];
export const CAR_RIGHT_POS: [number, number, number] = [14.8, 0.0, 16.2];

// Strictly non-overlapping coconut palms (x, y, z, height)
export const COCONUT_PALM_SPOTS: [number, number, number, number][] = [
  [9.8, 0, 0.8, 9.8],       // 0: Hero Climbing Coconut Palm
  [-12.2, 0, 0.2, 9.4],     // 1: West Courtyard
  [-15.8, 0, 9.4, 10.2],    // 2: Moved clear of CarL (-12.8, 14.5) & WhatsApp (-22, 12)
  [21.8, 0, 13.8, 9.6],     // 3: East Lake Shore
  [-24.5, 0, 2.0, 10.8],    // 4: West Woods
  [27.5, 0, 5.2, 10.4],     // 5: East Ridge
  [-14.2, 0, -26.5, 11.2],  // 6: Moved clear of WestFarm (-23, -24.5) & SteampunkBar
  [20.2, 0, -19.5, 10.8],   // 7: NE Clearing
  [-29.5, 0, -2.5, 10.2],   // 8: Far West
  [32.5, 0, -2.0, 10.6],    // 9: Far East
];

export interface PlacedFootprint {
  id: string;
  x: number;
  y: number;
  z: number;
  r: number;
  kind: "building" | "farm" | "palm" | "prop" | "vehicle" | "water" | "furniture" | "rock";
}

// Complete placement manifest (keep ground-hugging y within [0, 0.1] for automated validation)
export const WORLD_FOOTPRINTS: PlacedFootprint[] = [
  { id: "steampunk_bar", x: 0, y: 0, z: -14.5, r: 10.6, kind: "building" },
  { id: "youtube", x: -27.0, y: 0, z: -11.0, r: 5.5, kind: "building" },
  { id: "mail", x: 31.0, y: 0, z: -12.0, r: 5.8, kind: "building" },
  { id: "whatsapp", x: -22.0, y: 0, z: 12.0, r: 4.0, kind: "building" },
  { id: "games", x: 28.0, y: 0, z: 13.0, r: 3.9, kind: "building" },
  { id: "cabin", x: -18.0, y: 0, z: 22.0, r: 3.6, kind: "building" },
  { id: "windmill", x: WINDMILL_POS[0], y: 0, z: WINDMILL_POS[2], r: 3.8, kind: "building" },
  { id: "open_barn", x: OPEN_BARN_POS[0], y: 0, z: OPEN_BARN_POS[2], r: 3.6, kind: "building" },
  { id: "barn", x: BARN_POS[0], y: 0, z: BARN_POS[2], r: 4.8, kind: "building" },
  { id: "silo", x: SILO_POS[0], y: 0, z: SILO_POS[2], r: 2.9, kind: "building" },
  { id: "small_barn", x: SMALL_BARN_POS[0], y: 0, z: SMALL_BARN_POS[2], r: 3.4, kind: "building" },
  { id: "west_farm", x: WEST_FARM_POS[0], y: 0.05, z: WEST_FARM_POS[1], r: 5.6, kind: "farm" },
  { id: "east_farm", x: EAST_FARM_POS[0], y: 0.05, z: EAST_FARM_POS[1], r: 5.6, kind: "farm" },
  { id: "xmas_tree", x: 22.5, y: 0, z: 21.5, r: 2.6, kind: "prop" },
  { id: "car_l", x: CAR_LEFT_POS[0], y: 0, z: CAR_LEFT_POS[2], r: 2.4, kind: "vehicle" },
  { id: "car_r", x: CAR_RIGHT_POS[0], y: 0, z: CAR_RIGHT_POS[2], r: 2.5, kind: "vehicle" },
  { id: "rocks_l", x: ROCKS_LEFT_POS[0], y: 0, z: ROCKS_LEFT_POS[2], r: 1.8, kind: "rock" },
  { id: "rocks_r", x: ROCKS_RIGHT_POS[0], y: 0, z: ROCKS_RIGHT_POS[2], r: 1.9, kind: "rock" },
  { id: "rocket", x: ROCKET_PAD_POS[0], y: 0.04, z: ROCKET_PAD_POS[2], r: 2.3, kind: "prop" },
  { id: "lake_deep", x: LAKE_CENTER[0], y: 0, z: LAKE_CENTER[1], r: LAKE_RADIUS, kind: "water" },
  { id: "tea_table", x: -3.8, y: 0.05, z: 6.6, r: 0.72, kind: "furniture" },
  { id: "lounge_sofa", x: -4.8, y: 0.05, z: 10.6, r: 1.15, kind: "furniture" },
  { id: "equip_desk", x: EQUIP_DESK_POS[0], y: 0, z: EQUIP_DESK_POS[2], r: 0.9, kind: "furniture" },
  { id: "bookcase", x: BOOKCASE_POS[0], y: 0, z: BOOKCASE_POS[2], r: 0.8, kind: "furniture" },
  { id: "palm_0", x: COCONUT_PALM_SPOTS[0][0], y: 0, z: COCONUT_PALM_SPOTS[0][2], r: 1.8, kind: "palm" },
  { id: "palm_1", x: COCONUT_PALM_SPOTS[1][0], y: 0, z: COCONUT_PALM_SPOTS[1][2], r: 1.8, kind: "palm" },
  { id: "palm_2", x: COCONUT_PALM_SPOTS[2][0], y: 0, z: COCONUT_PALM_SPOTS[2][2], r: 1.8, kind: "palm" },
  { id: "palm_3", x: COCONUT_PALM_SPOTS[3][0], y: 0, z: COCONUT_PALM_SPOTS[3][2], r: 1.8, kind: "palm" },
  { id: "palm_4", x: COCONUT_PALM_SPOTS[4][0], y: 0, z: COCONUT_PALM_SPOTS[4][2], r: 1.8, kind: "palm" },
  { id: "palm_5", x: COCONUT_PALM_SPOTS[5][0], y: 0, z: COCONUT_PALM_SPOTS[5][2], r: 1.8, kind: "palm" },
  { id: "palm_6", x: COCONUT_PALM_SPOTS[6][0], y: 0, z: COCONUT_PALM_SPOTS[6][2], r: 1.8, kind: "palm" },
  { id: "palm_7", x: COCONUT_PALM_SPOTS[7][0], y: 0, z: COCONUT_PALM_SPOTS[7][2], r: 1.8, kind: "palm" },
  { id: "palm_8", x: COCONUT_PALM_SPOTS[8][0], y: 0, z: COCONUT_PALM_SPOTS[8][2], r: 1.8, kind: "palm" },
  { id: "palm_9", x: COCONUT_PALM_SPOTS[9][0], y: 0, z: COCONUT_PALM_SPOTS[9][2], r: 1.8, kind: "palm" },
];
