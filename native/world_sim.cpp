#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

#ifdef _WIN32
#define ORYON_API extern "C" __declspec(dllexport)
#else
#define ORYON_API extern "C" __attribute__((visibility("default")))
#endif

namespace {

constexpr float kPi = 3.1415926535f;
constexpr float kGravity = 9.81f;
constexpr float kWorldHalfSize = 76.0f; // 152x152m playable large open world

inline float clampf(float v, float lo, float hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

// Continuous analytical alpine heightfield shared by physics & 3D OpenGL mesh
inline float eval_terrain_height(float x, float z) {
    const float r = std::sqrt(x * x + z * z);
    // Gentle rolling village basin near origin, rising alpine ridges beyond 14m
    const float rolling = 0.28f * std::sin(x * 0.14f) * std::cos(z * 0.14f)
                        + 0.14f * std::sin(x * 0.31f + 0.7f) * std::sin(z * 0.27f);
    const float ridge_start = 14.0f;
    float ridge = 0.0f;
    if (r > ridge_start) {
        const float d = (r - ridge_start) * 0.075f;
        ridge = std::min(16.0f, d * d * 2.2f) * (0.72f + 0.28f * std::sin(std::atan2(z, x) * 5.0f + r * 0.08f));
    }
    // Flatten central village lane slightly for clean cottage footing
    const float lane_flat = (std::fabs(x) < 12.0f && std::fabs(z) < 12.0f) ? 0.35f : 1.0f;
    return rolling * lane_flat + ridge;
}

struct Spring1D {
    float pos = 0.0f;
    float vel = 0.0f;
    float step(float target, float stiffness, float damping, float dt) {
        const float force = (target - pos) * stiffness - vel * damping;
        vel += force * dt;
        pos += vel * dt;
        return pos;
    }
};

struct Snowflake {
    float x, y, z;
    float speed;
    float sway_amp;
    float phase;
    float size;
};

struct PortalTarget {
    const char* name;
    float x, y, z;
};

constexpr PortalTarget kPortals[] = {
    {"center",      0.0f,  0.0f,   1.2f},
    {"youtube",   -12.5f,  0.0f, -11.0f},
    {"mail",       13.0f,  0.0f, -10.5f},
    {"whatsapp",  -16.0f,  0.0f,   6.5f},
    {"games",      16.5f,  0.0f,   7.0f},
    {"automation",  0.0f,  0.0f, -20.0f},
    {"space",       0.0f, 26.0f,   0.0f},
};

struct WorldSim {
    bool initialized = false;
    float sim_time = 0.0f;
    float altitude = 0.0f;
    float target_altitude = 0.0f;
    float wind_x = 0.35f;
    float wind_z = 0.12f;

    // Rigid-body locomotion state
    int32_t mode = 0; // 0=idle, 1=walk, 2=run, 3=portal_open, 4=fly_space, 5=grabbed, 6=airborne
    float x = 0.0f, y = 0.0f, z = 1.3f;
    float vx = 0.0f, vy = 0.0f, vz = 0.0f;
    float yaw = 0.0f;
    float target_x = 0.0f, target_y = 0.0f, target_z = 1.3f;
    float stride_phase = 0.0f;
    float reach = 0.0f;
    float action_timer = 0.0f;
    bool grounded = true;
    float landing_squash = 0.0f;

    // Direct RL / player control input buffer (consumed smoothly each step)
    bool direct_ctrl = false;
    float ctrl_mx = 0.0f, ctrl_mz = 0.0f;
    float ctrl_jump = 0.0f, ctrl_thrust = 0.0f;
    float ctrl_arm_wave = 0.0f;

    // Attention / robotics inputs
    float look_x = 0.0f, look_y = 0.0f;
    int32_t user_speaking = 0;
    int32_t thinking = 0;

    // Mouth & face articulation
    float mouth_open = 0.04f;
    float mouth_width = 0.48f;
    float mouth_smile = 0.32f;

    // Robotics spring-damper servo joints
    Spring1D head_yaw_s, head_pitch_s, head_roll_s;
    Spring1D ear_l_s, ear_r_s;
    Spring1D arm_l_x_s, arm_l_z_s, arm_r_x_s, arm_r_z_s;
    Spring1D leg_l_x_s, leg_r_x_s;
    Spring1D body_bob_s, body_lean_s, thruster_s;
    Spring1D tail_y_s[4], tail_x_s[4];
    float ear_twitch_timer = 2.8f;
    float ear_twitch_impulse = 0.0f;
    float breath = 0.0f;

    std::vector<Snowflake> snow;

    static float hash_u32(std::uint32_t s) {
        s = (s ^ 61U) ^ (s >> 16);
        s *= 9U;
        s = s ^ (s >> 4);
        s *= 0x27d4eb2dU;
        s = s ^ (s >> 15);
        return static_cast<float>(s & 0x00FFFFFFU) / static_cast<float>(0x01000000U);
    }

    void init(int count) {
        *this = WorldSim{};
        const int n = (count > 0 && count <= 2400) ? count : 1000;
        snow.reserve(static_cast<size_t>(n));
        for (int i = 0; i < n; ++i) {
            const std::uint32_t base = static_cast<std::uint32_t>(i * 7 + 13);
            Snowflake p{};
            p.x = (hash_u32(base + 1) - 0.5f) * 80.0f;
            p.y = hash_u32(base + 2) * 28.0f;
            p.z = (hash_u32(base + 3) - 0.5f) * 80.0f;
            p.speed = 0.9f + hash_u32(base + 4) * 1.8f;
            p.sway_amp = 0.35f + hash_u32(base + 5) * 0.85f;
            p.phase = hash_u32(base + 6) * kPi * 2.0f;
            p.size = 0.045f + hash_u32(base + 7) * 0.085f;
            snow.push_back(p);
        }
        x = 0.0f; z = 1.3f;
        y = eval_terrain_height(x, z);
        target_x = x; target_y = y; target_z = z;
        initialized = true;
    }

    void step(float dt, float audio_level, int is_speaking, float external_alt) {
        if (!initialized) init(1000);
        if (dt <= 0.0f) dt = 0.016f;
        if (dt > 0.05f) dt = 0.05f;

        sim_time += dt;
        const float clamped_audio = clampf(audio_level, 0.0f, 1.0f);
        const float vortex = (is_speaking ? 0.5f : 0.0f) + clamped_audio * 1.1f;

        // Dynamic alpine wind gusts
        wind_x = 0.55f * std::sin(sim_time * 0.35f) + 0.22f * std::cos(sim_time * 0.91f) + vortex * 0.28f * std::sin(sim_time * 3.0f);
        wind_z = 0.26f * std::cos(sim_time * 0.42f) + vortex * 0.22f * std::cos(sim_time * 2.4f);

        // Snowfall wraps seamlessly around the active character position in the large world
        for (auto& p : snow) {
            const float gust = std::sin(sim_time * 1.4f + p.phase) * p.sway_amp;
            p.x += (wind_x + gust * 0.5f) * dt;
            p.z += (wind_z + std::cos(sim_time * 1.1f + p.phase) * p.sway_amp * 0.4f) * dt;
            p.y -= p.speed * (1.0f + vortex * 0.18f) * dt;
            if (p.y < -0.5f) p.y = 26.0f;
            if (p.x - x > 40.0f) p.x -= 80.0f;
            if (p.x - x < -40.0f) p.x += 80.0f;
            if (p.z - z > 40.0f) p.z -= 80.0f;
            if (p.z - z < -40.0f) p.z += 80.0f;
        }

        const float ground_y = eval_terrain_height(x, z);
        landing_squash *= std::exp(-dt * 12.0f);

        if (direct_ctrl) {
            // Real Newtonian rigid-body control (used by BOTH Gymnasium RL & native C++ keyboard!)
            const float accel = grounded ? 28.0f : 12.0f;
            vx += ctrl_mx * accel * dt;
            vz += ctrl_mz * accel * dt;
            // Ground friction vs air drag
            const float drag = grounded ? std::exp(-dt * 4.8f) : std::exp(-dt * 0.9f);
            vx *= drag;
            vz *= drag;

            // Clamp horizontal max speed
            const float hspd = std::sqrt(vx * vx + vz * vz);
            const float max_spd = 11.0f;
            if (hspd > max_spd) {
                vx = (vx / hspd) * max_spd;
                vz = (vz / hspd) * max_spd;
            }

            // Jump impulse
            if (ctrl_jump > 0.5f && grounded) {
                vy = 6.2f;
                grounded = false;
                landing_squash = -0.14f; // upward stretch
                ctrl_jump = 0.0f;
            }

            // Jetpack vertical thruster vs gravity (-9.81 m/s^2)
            if (ctrl_thrust > 0.05f) {
                vy += (ctrl_thrust * 15.8f - kGravity) * dt;
                vy *= std::exp(-dt * 1.1f);
                grounded = false;
            } else {
                vy -= kGravity * dt;
            }

            x = clampf(x + vx * dt, -kWorldHalfSize, kWorldHalfSize);
            z = clampf(z + vz * dt, -kWorldHalfSize, kWorldHalfSize);
            y += vy * dt;

            const float new_ground = eval_terrain_height(x, z);
            if (y <= new_ground) {
                if (!grounded && vy < -2.2f) {
                    landing_squash = clampf(-vy * 0.025f, 0.0f, 0.22f);
                }
                y = new_ground;
                vy = 0.0f;
                grounded = true;
            } else if (y > 38.0f) {
                y = 38.0f;
                vy = std::min(0.0f, vy);
            }

            if (hspd > 0.25f) {
                const float tgt_yaw = std::atan2(vx, vz);
                float diff = tgt_yaw - yaw;
                while (diff > kPi) diff -= 2.0f * kPi;
                while (diff < -kPi) diff += 2.0f * kPi;
                yaw += diff * (1.0f - std::exp(-dt * 12.0f));
                stride_phase += dt * hspd * 2.5f;
            }

            altitude = clampf((y - new_ground) / 22.0f, 0.0f, 1.0f);
            if (ctrl_thrust > 0.1f || altitude > 0.22f) mode = 4;
            else if (!grounded) mode = 6;
            else if (hspd > 5.5f) mode = 2;
            else if (hspd > 0.35f) mode = 1;
            else mode = 0;
        } else {
            // Waypoint / portal / space companion mode (backwards compatible with HUD & voice)
            target_altitude = clampf(external_alt, 0.0f, 1.0f);
            altitude += (target_altitude - altitude) * (1.0f - std::exp(-dt * 5.0f));
            if (altitude > 0.28f) mode = 4;

            const float dx = target_x - x;
            const float dz = target_z - z;
            const float dist = std::sqrt(dx * dx + dz * dz);

            if (mode == 5) {
                const float k = 14.0f;
                vx = dx * k;
                vy = (target_y - y) * k;
                vz = dz * k;
                x += vx * dt;
                y += vy * dt;
                z += vz * dt;
                stride_phase += dt * 7.5f;
            } else if (mode == 4) {
                const float desired_x = target_x + std::sin(sim_time * 1.2f) * 0.45f;
                const float desired_y = altitude * 22.0f + std::sin(sim_time * 2.4f) * 0.30f;
                const float desired_z = target_z + std::cos(sim_time * 0.9f) * 0.45f;
                vx = (desired_x - x) * 4.5f;
                vy = (desired_y - y) * 4.5f;
                vz = (desired_z - z) * 4.5f;
                x += vx * dt;
                y += vy * dt;
                z += vz * dt;
                yaw = std::sin(sim_time * 0.6f) * 0.25f;
                stride_phase += dt * 3.0f;
                reach = 0.25f;
                grounded = false;
            } else if (dist > 0.08f) {
                const float speed = (mode == 2) ? 6.2f : 3.0f;
                const float step_dist = speed * dt;
                const float nx = dx / dist;
                const float nz = dz / dist;
                if (step_dist >= dist) {
                    x = target_x;
                    z = target_z;
                    vx = vz = 0.0f;
                    mode = (action_timer > 0.0f) ? 3 : 0;
                } else {
                    vx = nx * speed;
                    vz = nz * speed;
                    x += vx * dt;
                    z += vz * dt;
                }
                y += (eval_terrain_height(x, z) - y) * (1.0f - std::exp(-dt * 12.0f));
                grounded = true;
                const float target_yaw = std::atan2(nx, nz);
                float diff = target_yaw - yaw;
                while (diff > kPi) diff -= 2.0f * kPi;
                while (diff < -kPi) diff += 2.0f * kPi;
                yaw += diff * (1.0f - std::exp(-dt * 11.0f));
                stride_phase += dt * speed * 2.9f;
                reach = std::max(0.0f, reach - dt * 2.5f);
            } else {
                vx *= std::exp(-dt * 12.0f);
                vz *= std::exp(-dt * 12.0f);
                y += (ground_y - y) * (1.0f - std::exp(-dt * 12.0f));
                grounded = true;
                if (action_timer > 0.0f) {
                    action_timer = std::max(0.0f, action_timer - dt);
                    reach = std::min(1.0f, reach + dt * 5.0f);
                    if (action_timer <= 0.0f && mode == 3) mode = 0;
                } else {
                    reach = std::max(0.0f, reach - dt * 3.0f);
                    if (mode != 4 && mode != 5) mode = 0;
                }
            }
        }

        // Respiratory rate responds to sprint / flight / alertness
        const float horiz_speed = std::sqrt(vx * vx + vz * vz);
        const float breath_freq = (mode == 2) ? 4.8f : (mode == 4 ? 3.2f : (user_speaking ? 2.8f : 2.1f));
        breath = 0.5f + 0.5f * std::sin(sim_time * breath_freq);

        // Lifelike ear micro-twitch
        ear_twitch_timer -= dt;
        if (ear_twitch_timer <= 0.0f) {
            ear_twitch_impulse = 0.28f;
            ear_twitch_timer = 2.4f + hash_u32(static_cast<std::uint32_t>(sim_time * 100.0f)) * 3.2f;
        }
        ear_twitch_impulse *= std::exp(-dt * 14.0f);

        // Speech-driven lip-sync (strictly when assistant is speaking)
        if (is_speaking) {
            const float f1 = 0.55f + 0.45f * std::sin(sim_time * 19.5f);
            const float f2 = 0.50f + 0.50f * std::cos(sim_time * 12.1f + 0.4f);
            const float env = std::max(0.24f, clamped_audio * 1.35f);
            const float target_open = std::min(1.0f, 0.16f + env * (0.48f + 0.52f * f1));
            const float target_width = 0.78f + 0.42f * f2;
            mouth_open += (target_open - mouth_open) * (1.0f - std::exp(-dt * 30.0f));
            mouth_width += (target_width - mouth_width) * (1.0f - std::exp(-dt * 24.0f));
            mouth_smile = 0.40f + 0.14f * std::sin(sim_time * 4.8f);
        } else if (user_speaking) {
            mouth_open += (0.12f - mouth_open) * (1.0f - std::exp(-dt * 14.0f));
            mouth_width += (1.06f - mouth_width) * (1.0f - std::exp(-dt * 12.0f));
            mouth_smile += (0.44f - mouth_smile) * (1.0f - std::exp(-dt * 10.0f));
        } else {
            mouth_open += (0.04f - mouth_open) * (1.0f - std::exp(-dt * 12.0f));
            mouth_width += (0.98f - mouth_width) * (1.0f - std::exp(-dt * 10.0f));
            mouth_smile += (0.34f - mouth_smile) * (1.0f - std::exp(-dt * 8.0f));
        }

        // 2-DOF Head Look-At + Robotics Servo Targets
        float t_head_yaw = clampf(look_x * 0.52f, -0.6f, 0.6f);
        float t_head_pitch = clampf(look_y * 0.30f, -0.35f, 0.35f);
        float t_head_roll = -0.05f + std::sin(sim_time * 1.15f) * 0.025f;

        if (user_speaking) {
            t_head_pitch += -0.11f - clamped_audio * 0.09f;
            t_head_roll += 0.13f;
        } else if (thinking) {
            t_head_pitch += -0.06f + std::sin(sim_time * 2.8f) * 0.06f;
            t_head_roll += std::sin(sim_time * 2.1f) * 0.11f;
        } else if (is_speaking) {
            t_head_pitch += std::sin(sim_time * 8.4f) * (0.045f + clamped_audio * 0.065f);
            t_head_yaw += std::sin(sim_time * 3.1f) * 0.06f;
        }

        head_yaw_s.step(t_head_yaw, 58.0f, 11.5f, dt);
        head_pitch_s.step(t_head_pitch, 64.0f, 12.0f, dt);
        head_roll_s.step(t_head_roll, 48.0f, 10.0f, dt);

        const float ear_base = (mode == 4 || mode == 2) ? -0.28f : (user_speaking ? 0.19f : (thinking ? 0.09f : 0.0f));
        ear_l_s.step(ear_base + ear_twitch_impulse, 95.0f, 12.5f, dt);
        ear_r_s.step(ear_base - (user_speaking ? 0.05f : 0.0f), 92.0f, 12.2f, dt);

        // Procedural Bipedal Gait + Arm IK + Jetpack Thruster
        float t_arm_lx = -0.88f, t_arm_lz = -0.62f, t_arm_rx = -0.22f, t_arm_rz = 0.44f;
        float t_leg_lx = -0.04f, t_leg_rx = 0.04f;
        float t_bob = (breath - 0.5f) * 0.03f - landing_squash;
        float t_lean = 0.02f;
        float t_thruster = 0.0f;

        if (mode == 4) {
            t_arm_lx = -2.35f; t_arm_lz = -0.35f;
            t_arm_rx = -2.35f; t_arm_rz = 0.35f;
            t_leg_lx = 0.30f + std::sin(sim_time * 2.5f) * 0.08f;
            t_leg_rx = 0.40f - std::sin(sim_time * 2.5f) * 0.08f;
            t_bob = std::sin(sim_time * 3.1f) * 0.07f;
            t_lean = 0.54f;
            t_thruster = 0.90f + std::sin(sim_time * 28.0f) * 0.24f;
        } else if (mode == 6) {
            t_arm_lx = -1.6f; t_arm_lz = -0.55f;
            t_arm_rx = -1.6f; t_arm_rz = 0.55f;
            t_leg_lx = 0.35f; t_leg_rx = -0.25f;
            t_lean = 0.14f;
        } else if (mode == 5) {
            t_arm_lx = -2.1f + std::sin(sim_time * 14.0f) * 0.35f;
            t_arm_lz = -0.52f;
            t_arm_rx = -2.1f - std::sin(sim_time * 14.0f) * 0.35f;
            t_arm_rz = 0.52f;
            t_leg_lx = std::sin(sim_time * 16.0f) * 0.48f;
            t_leg_rx = -t_leg_lx;
            t_lean = -0.08f;
        } else if (mode == 1 || mode == 2) {
            const float amp = (mode == 2) ? 0.95f : 0.55f;
            t_arm_lx = std::sin(stride_phase) * amp;
            t_arm_lz = -0.32f;
            t_arm_rx = -t_arm_lx;
            t_arm_rz = 0.32f;
            t_leg_lx = -std::sin(stride_phase) * (amp * 0.9f);
            t_leg_rx = -t_leg_lx;
            t_bob = std::fabs(std::sin(stride_phase)) * (mode == 2 ? 0.10f : 0.055f) - landing_squash;
            t_lean = (mode == 2) ? 0.26f : 0.11f;
        } else if (mode == 3) {
            t_arm_rx = -1.35f; t_arm_rz = 0.24f;
            t_arm_lx = 0.18f;  t_arm_lz = -0.44f;
            t_lean = 0.08f;
        } else if (ctrl_arm_wave > 0.1f) {
            t_arm_rx = -2.1f + std::sin(sim_time * 12.0f) * 0.35f;
            t_arm_rz = 0.35f + ctrl_arm_wave * 0.25f;
        } else if (is_speaking) {
            t_arm_lx = -0.92f + std::sin(sim_time * 9.0f) * (0.20f + clamped_audio * 0.28f);
            t_arm_lz = -0.64f;
            t_arm_rx = -0.36f - std::cos(sim_time * 7.4f) * (0.12f + clamped_audio * 0.16f);
            t_arm_rz = 0.48f;
            t_lean = 0.05f;
        } else if (user_speaking) {
            t_arm_lx = -1.04f + std::sin(sim_time * 4.5f) * 0.06f;
            t_arm_lz = -0.74f;
            t_lean = 0.07f;
        } else if (thinking) {
            t_arm_rx = -1.18f;
            t_arm_rz = 0.18f;
            t_bob = std::sin(sim_time * 3.0f) * 0.02f;
        }

        arm_l_x_s.step(t_arm_lx, 72.0f, 12.5f, dt);
        arm_l_z_s.step(t_arm_lz, 65.0f, 12.0f, dt);
        arm_r_x_s.step(t_arm_rx, 72.0f, 12.5f, dt);
        arm_r_z_s.step(t_arm_rz, 65.0f, 12.0f, dt);
        leg_l_x_s.step(t_leg_lx, 80.0f, 13.0f, dt);
        leg_r_x_s.step(t_leg_rx, 80.0f, 13.0f, dt);
        body_bob_s.step(t_bob, 90.0f, 13.5f, dt);
        body_lean_s.step(t_lean, 52.0f, 11.0f, dt);
        thruster_s.step(t_thruster, 60.0f, 10.0f, dt);

        // 4-Segment Verlet-style Spring-Damper Tail Chain
        const float wag_speed = (mode == 4 || mode == 2) ? 7.8f : (user_speaking ? 4.4f : 2.7f);
        const float base_tail_y = -0.92f + std::sin(sim_time * wag_speed) * (0.20f + horiz_speed * 0.03f) - wind_x * 0.16f;
        const float base_tail_x = 0.16f + std::cos(sim_time * wag_speed * 0.7f) * 0.09f + wind_z * 0.12f;
        for (int i = 0; i < 4; ++i) {
            const float ty = (i == 0) ? base_tail_y : tail_y_s[i - 1].pos + std::sin(sim_time * wag_speed - i * 0.55f) * 0.11f;
            const float tx = (i == 0) ? base_tail_x : tail_x_s[i - 1].pos + std::cos(sim_time * wag_speed * 0.7f - i * 0.45f) * 0.06f;
            const float k = 75.0f - i * 10.0f;
            const float d = 10.5f - i * 1.1f;
            tail_y_s[i].step(ty, k, d, dt);
            tail_x_s[i].step(tx, k, d, dt);
        }
    }
};

WorldSim g_sim;

} // namespace

ORYON_API void oryon_world_init(int snow_count) { g_sim.init(snow_count); }

ORYON_API float oryon_world_terrain_height(float x, float z) { return eval_terrain_height(x, z); }

ORYON_API void oryon_world_step(float dt, float audio_level, int is_speaking, float altitude) {
    g_sim.step(dt, audio_level, is_speaking, altitude);
}

ORYON_API void oryon_world_apply_action(float move_x, float move_z, float jump, float thruster, float head_yaw, float head_pitch, float arm_wave) {
    if (!g_sim.initialized) g_sim.init(1000);
    g_sim.direct_ctrl = true;
    g_sim.ctrl_mx = clampf(move_x, -1.0f, 1.0f);
    g_sim.ctrl_mz = clampf(move_z, -1.0f, 1.0f);
    g_sim.ctrl_jump = jump;
    g_sim.ctrl_thrust = clampf(thruster, 0.0f, 1.0f);
    g_sim.look_x = clampf(head_yaw, -1.0f, 1.0f);
    g_sim.look_y = clampf(head_pitch, -1.0f, 1.0f);
    g_sim.ctrl_arm_wave = clampf(arm_wave, 0.0f, 1.0f);
}

ORYON_API void oryon_world_release_action() { g_sim.direct_ctrl = false; }

ORYON_API void oryon_world_set_attention(float look_x, float look_y, int user_speaking, int thinking) {
    if (!g_sim.initialized) g_sim.init(1000);
    g_sim.look_x = clampf(look_x, -1.0f, 1.0f);
    g_sim.look_y = clampf(look_y, -1.0f, 1.0f);
    g_sim.user_speaking = user_speaking ? 1 : 0;
    g_sim.thinking = thinking ? 1 : 0;
}

ORYON_API void oryon_world_set_target(float x, float y, float z, int mode, float reach_sec) {
    if (!g_sim.initialized) g_sim.init(1000);
    g_sim.direct_ctrl = false;
    g_sim.target_x = x;
    g_sim.target_y = y;
    g_sim.target_z = z;
    g_sim.mode = mode;
    g_sim.action_timer = reach_sec;
}

ORYON_API int oryon_world_set_portal(const char* portal_name) {
    if (!g_sim.initialized) g_sim.init(1000);
    if (!portal_name) return 0;
    g_sim.direct_ctrl = false;
    for (const auto& p : kPortals) {
        if (std::strcmp(p.name, portal_name) == 0) {
            g_sim.target_x = p.x;
            g_sim.target_y = p.y;
            g_sim.target_z = p.z;
            g_sim.mode = (std::strcmp(p.name, "space") == 0) ? 4 : 2;
            g_sim.action_timer = 1.4f;
            return 1;
        }
    }
    return 0;
}

ORYON_API float oryon_world_eval_wind(float t, float x, float z) {
    return 0.09f * std::sin(t * 1.4f + x * 0.45f + z * 0.3f) +
           0.04f * std::cos(t * 2.7f - z * 0.55f);
}

ORYON_API void oryon_world_get_state(float* out14) {
    if (!out14) return;
    if (!g_sim.initialized) g_sim.init(1000);
    out14[0] = g_sim.x;
    out14[1] = g_sim.y;
    out14[2] = g_sim.z;
    out14[3] = g_sim.yaw;
    out14[4] = g_sim.stride_phase;
    out14[5] = g_sim.reach;
    out14[6] = static_cast<float>(g_sim.mode);
    out14[7] = g_sim.mouth_open;
    out14[8] = g_sim.mouth_width;
    out14[9] = g_sim.mouth_smile;
    out14[10] = g_sim.altitude;
    out14[11] = g_sim.wind_x;
    out14[12] = g_sim.wind_z;
    out14[13] = g_sim.sim_time;
}

ORYON_API void oryon_world_get_vel(float* out3) {
    if (!out3) return;
    out3[0] = g_sim.vx; out3[1] = g_sim.vy; out3[2] = g_sim.vz;
}

ORYON_API void oryon_world_get_rig(float* out24) {
    if (!out24) return;
    if (!g_sim.initialized) g_sim.init(1000);
    out24[0]  = g_sim.head_yaw_s.pos;
    out24[1]  = g_sim.head_pitch_s.pos;
    out24[2]  = g_sim.head_roll_s.pos;
    out24[3]  = g_sim.ear_l_s.pos;
    out24[4]  = g_sim.ear_r_s.pos;
    out24[5]  = g_sim.arm_l_x_s.pos;
    out24[6]  = g_sim.arm_l_z_s.pos;
    out24[7]  = g_sim.arm_r_x_s.pos;
    out24[8]  = g_sim.arm_r_z_s.pos;
    out24[9]  = g_sim.leg_l_x_s.pos;
    out24[10] = g_sim.leg_r_x_s.pos;
    out24[11] = g_sim.body_bob_s.pos;
    out24[12] = g_sim.body_lean_s.pos;
    out24[13] = g_sim.thruster_s.pos;
    out24[14] = g_sim.breath;
    out24[15] = g_sim.mouth_open;
    out24[16] = g_sim.mouth_width;
    out24[17] = g_sim.tail_y_s[0].pos;
    out24[18] = g_sim.tail_y_s[1].pos;
    out24[19] = g_sim.tail_y_s[2].pos;
    out24[20] = g_sim.tail_y_s[3].pos;
    out24[21] = g_sim.tail_x_s[0].pos;
    out24[22] = g_sim.tail_x_s[2].pos;
    out24[23] = g_sim.sim_time;
}

ORYON_API int oryon_world_get_snow(float* out_xyzw, int max_count) {
    if (!out_xyzw || max_count <= 0) return 0;
    if (!g_sim.initialized) g_sim.init(1000);
    const int n = static_cast<int>(g_sim.snow.size()) < max_count ? static_cast<int>(g_sim.snow.size()) : max_count;
    for (int i = 0; i < n; ++i) {
        out_xyzw[i * 4 + 0] = g_sim.snow[i].x;
        out_xyzw[i * 4 + 1] = g_sim.snow[i].y;
        out_xyzw[i * 4 + 2] = g_sim.snow[i].z;
        out_xyzw[i * 4 + 3] = g_sim.snow[i].size;
    }
    return n;
}
