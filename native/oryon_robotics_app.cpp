// ORYON 3D Robotics v2 — Textured Blender-Style Native Win32 + OpenGL 3D Game World
// Zero browser, zero HTML/JS, zero external DLLs.
// Loads real custom PBR textures from C:\Assistant\hud\public\assets via native Windows GDI+.
// Shares exact rigid-body physics (world_sim.cpp) with oryon_world.dll, Gymnasium RL, and Blender bpy.

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <objbase.h>
#include <gdiplus.h>
#include <shellapi.h>
#include <winhttp.h>
#include <GL/gl.h>
#include <GL/glu.h>

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <queue>
#include <string>
#include <thread>
#include <vector>

#ifndef GL_CLAMP_TO_EDGE
#define GL_CLAMP_TO_EDGE 0x812F
#endif

extern "C" {
void oryon_world_init(int snow_count);
float oryon_world_terrain_height(float x, float z);
void oryon_world_step(float dt, float audio_level, int is_speaking, float altitude);
void oryon_world_apply_action(float move_x, float move_z, float jump, float thruster,
                              float head_yaw, float head_pitch, float arm_wave);
void oryon_world_release_action();
void oryon_world_set_attention(float look_x, float look_y, int user_speaking, int thinking);
void oryon_world_set_target(float x, float y, float z, int mode, float reach_sec);
int oryon_world_set_portal(const char* portal_name);
float oryon_world_eval_wind(float t, float x, float z);
void oryon_world_get_state(float* out14);
void oryon_world_get_vel(float* out3);
void oryon_world_get_rig(float* out24);
int oryon_world_get_snow(float* out_xyzw, int max_count);
}

namespace {

constexpr float kPi = 3.1415926535f;
constexpr float kDeg = 180.0f / kPi;
constexpr float kWorldHalf = 76.0f;
constexpr int kSnowMax = 1200;

inline float clampf(float v, float lo, float hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}
inline float lerpf(float a, float b, float t) {
    return a + (b - a) * t;
}
inline float hash01(unsigned int s) {
    s = (s ^ 61U) ^ (s >> 16);
    s *= 9U;
    s ^= (s >> 4);
    s *= 0x27d4eb2dU;
    s ^= (s >> 15);
    return static_cast<float>(s & 0x00FFFFFFU) / static_cast<float>(0x01000000U);
}

// ---------------------------------------------------------------------------
// Native GDI+ Texture Loader (decodes JPG / PNG directly to OpenGL mipmaps)
// ---------------------------------------------------------------------------
GLuint g_tex_snow = 0;
GLuint g_tex_timber = 0;
GLuint g_tex_stone = 0;
GLuint g_tex_windows = 0;
GLuint g_tex_fur = 0;
GLuint g_tex_tail = 0;
GLuint g_tex_sky_alpine = 0;
GLuint g_tex_sky_space = 0;
ULONG_PTR g_gdiplus_token = 0;

GLuint load_texture_gdiplus(const wchar_t* path, bool clamp_edges = false) {
    Gdiplus::Bitmap bmp(path);
    if (bmp.GetLastStatus() != Gdiplus::Ok) return 0;

    const UINT w = bmp.GetWidth();
    const UINT h = bmp.GetHeight();
    if (w == 0 || h == 0) return 0;

    Gdiplus::Rect rect(0, 0, static_cast<INT>(w), static_cast<INT>(h));
    Gdiplus::BitmapData bd{};
    if (bmp.LockBits(&rect, Gdiplus::ImageLockModeRead, PixelFormat32bppARGB, &bd) != Gdiplus::Ok) return 0;

    // Convert BGRA -> RGBA and flip vertically for OpenGL UV origin
    std::vector<unsigned char> rgba(static_cast<size_t>(w) * static_cast<size_t>(h) * 4);
    for (UINT y = 0; y < h; ++y) {
        const unsigned char* src = static_cast<const unsigned char*>(bd.Scan0) + y * static_cast<size_t>(bd.Stride);
        unsigned char* dst = rgba.data() + static_cast<size_t>(h - 1 - y) * static_cast<size_t>(w) * 4;
        for (UINT x = 0; x < w; ++x) {
            dst[x * 4 + 0] = src[x * 4 + 2]; // R
            dst[x * 4 + 1] = src[x * 4 + 1]; // G
            dst[x * 4 + 2] = src[x * 4 + 0]; // B
            dst[x * 4 + 3] = src[x * 4 + 3]; // A
        }
    }
    bmp.UnlockBits(&bd);

    GLuint tex = 0;
    glGenTextures(1, &tex);
    glBindTexture(GL_TEXTURE_2D, tex);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, clamp_edges ? GL_CLAMP_TO_EDGE : GL_REPEAT);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, clamp_edges ? GL_CLAMP_TO_EDGE : GL_REPEAT);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    gluBuild2DMipmaps(GL_TEXTURE_2D, GL_RGBA, static_cast<GLint>(w), static_cast<GLint>(h),
                      GL_RGBA, GL_UNSIGNED_BYTE, rgba.data());
    return tex;
}

void init_textures() {
    Gdiplus::GdiplusStartupInput si;
    if (Gdiplus::GdiplusStartup(&g_gdiplus_token, &si, nullptr) != Gdiplus::Ok) return;
    const wchar_t* base = L"C:\\Assistant\\hud\\public\\assets\\";
    auto p = [&](const wchar_t* name) { return std::wstring(base) + name; };
    g_tex_snow       = load_texture_gdiplus(p(L"terrain_snow.jpg").c_str(), false);
    g_tex_timber     = load_texture_gdiplus(p(L"facade_timber.jpg").c_str(), false);
    g_tex_stone      = load_texture_gdiplus(p(L"facade_stone.jpg").c_str(), false);
    g_tex_windows    = load_texture_gdiplus(p(L"facade_windows.jpg").c_str(), true);
    g_tex_fur        = load_texture_gdiplus(p(L"raccoon_fur.jpg").c_str(), false);
    g_tex_tail       = load_texture_gdiplus(p(L"raccoon_tail_uv.jpg").c_str(), false);
    g_tex_sky_alpine = load_texture_gdiplus(p(L"sky_alpine_night.jpg").c_str(), false);
    g_tex_sky_space  = load_texture_gdiplus(p(L"sky_space_cosmos.jpg").c_str(), false);
}

// ---------------------------------------------------------------------------
// Voice & Action Bridge (Non-blocking WinHTTP to http://127.0.0.1:8765)
// ---------------------------------------------------------------------------
struct VoiceSyncState {
    std::atomic<bool> online{false};
    std::atomic<bool> stop{false};
    std::atomic<float> mouth_open{0.04f};
    std::atomic<float> audio_level{0.0f};
    std::atomic<int> speaking{0};
    std::atomic<int> user_speaking{0};
    std::atomic<int> thinking{0};
    std::mutex cmd_mtx;
    std::queue<std::string> pending_portals;
};

VoiceSyncState g_voice;

float parse_json_float(const std::string& json, const char* key, float fallback) {
    std::string needle = std::string("\"") + key + "\":";
    size_t pos = json.find(needle);
    if (pos == std::string::npos) return fallback;
    pos += needle.size();
    while (pos < json.size() && (json[pos] == ' ' || json[pos] == '\t')) ++pos;
    if (pos >= json.size()) return fallback;
    return static_cast<float>(std::strtod(json.c_str() + pos, nullptr));
}

bool parse_json_bool(const std::string& json, const char* key, bool fallback) {
    std::string needle = std::string("\"") + key + "\":";
    size_t pos = json.find(needle);
    if (pos == std::string::npos) return fallback;
    pos += needle.size();
    while (pos < json.size() && (json[pos] == ' ' || json[pos] == '\t')) ++pos;
    if (json.compare(pos, 4, "true") == 0) return true;
    if (json.compare(pos, 5, "false") == 0) return false;
    return fallback;
}

void voice_poll_thread() {
    HINTERNET hSession = WinHttpOpen(L"ORYON-Robotics/3.0",
                                     WINHTTP_ACCESS_TYPE_NO_PROXY,
                                     WINHTTP_NO_PROXY_NAME,
                                     WINHTTP_NO_PROXY_BYPASS, 0);
    if (!hSession) return;
    WinHttpSetTimeouts(hSession, 180, 180, 220, 220);

    HINTERNET hConnect = WinHttpConnect(hSession, L"127.0.0.1", 8765, 0);
    if (!hConnect) {
        WinHttpCloseHandle(hSession);
        return;
    }

    int backoff_ms = 200;
    while (!g_voice.stop.load()) {
        // Dispatch queued portal POST actions first (1-5 keys)
        std::string portal_to_fire;
        {
            std::lock_guard<std::mutex> lk(g_voice.cmd_mtx);
            if (!g_voice.pending_portals.empty()) {
                portal_to_fire = g_voice.pending_portals.front();
                g_voice.pending_portals.pop();
            }
        }
        if (!portal_to_fire.empty()) {
            HINTERNET hPost = WinHttpOpenRequest(hConnect, L"POST", L"/api/world/action",
                                                 nullptr, WINHTTP_NO_REFERER,
                                                 WINHTTP_DEFAULT_ACCEPT_TYPES, 0);
            if (hPost) {
                std::string payload = std::string("{\"portal\":\"") + portal_to_fire + "\",\"execute\":true}";
                const wchar_t* hdrs = L"Content-Type: application/json\r\n";
                if (WinHttpSendRequest(hPost, hdrs, static_cast<DWORD>(-1),
                                       const_cast<char*>(payload.data()),
                                       static_cast<DWORD>(payload.size()),
                                       static_cast<DWORD>(payload.size()), 0)) {
                    WinHttpReceiveResponse(hPost, nullptr);
                }
                WinHttpCloseHandle(hPost);
            }
        }

        // Poll live voice state
        std::string body;
        HINTERNET hReq = WinHttpOpenRequest(hConnect, L"GET", L"/api/world/state",
                                            nullptr, WINHTTP_NO_REFERER,
                                            WINHTTP_DEFAULT_ACCEPT_TYPES, 0);
        if (hReq) {
            if (WinHttpSendRequest(hReq, WINHTTP_NO_ADDITIONAL_HEADERS, 0,
                                   WINHTTP_NO_REQUEST_DATA, 0, 0, 0) &&
                WinHttpReceiveResponse(hReq, nullptr)) {
                DWORD avail = 0;
                char buf[1024];
                while (WinHttpQueryDataAvailable(hReq, &avail) && avail > 0) {
                    DWORD read = 0;
                    DWORD to_read = avail < sizeof(buf) ? avail : static_cast<DWORD>(sizeof(buf));
                    if (!WinHttpReadData(hReq, buf, to_read, &read) || read == 0) break;
                    body.append(buf, read);
                    if (body.size() > 8192) break;
                }
            }
            WinHttpCloseHandle(hReq);
        }

        if (!body.empty() && body.find("\"mouth_open\"") != std::string::npos) {
            g_voice.online.store(true);
            float mo = parse_json_float(body, "mouth_open", 0.04f);
            float al = parse_json_float(body, "audio_level", clampf((mo - 0.04f) * 1.5f, 0.0f, 1.0f));
            bool sp = parse_json_bool(body, "speaking", mo > 0.09f);
            g_voice.mouth_open.store(mo);
            g_voice.audio_level.store(al);
            g_voice.speaking.store(sp ? 1 : 0);
            g_voice.user_speaking.store(parse_json_bool(body, "user_speaking", false) ? 1 : 0);
            g_voice.thinking.store(parse_json_bool(body, "thinking", false) ? 1 : 0);
            backoff_ms = 45;
        } else {
            g_voice.online.store(false);
            g_voice.mouth_open.store(0.04f);
            g_voice.audio_level.store(0.0f);
            g_voice.speaking.store(0);
            g_voice.user_speaking.store(0);
            g_voice.thinking.store(0);
            backoff_ms = 750;
        }

        for (int ms = 0; ms < backoff_ms && !g_voice.stop.load(); ms += 35) {
            Sleep(35);
        }
    }

    WinHttpCloseHandle(hConnect);
    WinHttpCloseHandle(hSession);
}

void trigger_portal_remote(const char* name) {
    std::lock_guard<std::mutex> lk(g_voice.cmd_mtx);
    g_voice.pending_portals.push(name);
}

// ---------------------------------------------------------------------------
// World Definitions & Particles
// ---------------------------------------------------------------------------
struct CottagePortal {
    const char* key;
    const char* label;
    float x, z;
    float yaw_deg;
    float r, g, b;
};

constexpr CottagePortal kPortals[] = {
    {"youtube",    "1 YOUTUBE",    -12.5f, -11.0f,  42.0f, 1.00f, 0.28f, 0.34f},
    {"mail",       "2 MAIL",        13.0f, -10.5f, -45.0f, 0.30f, 0.72f, 1.00f},
    {"whatsapp",   "3 WHATSAPP",   -16.0f,   6.5f, 108.0f, 0.24f, 0.92f, 0.56f},
    {"games",      "4 GAMES",       16.5f,   7.0f,-108.0f, 0.76f, 0.42f, 1.00f},
    {"automation", "5 AUTOMATION",   0.0f, -20.0f,   0.0f, 1.00f, 0.74f, 0.26f},
};
constexpr int kPortalCount = static_cast<int>(sizeof(kPortals) / sizeof(kPortals[0]));

struct TreeInst { float x, z, y, scale, phase; };
struct LanternInst { float x, z, y; };
struct StarInst { float x, y, z, bright; };
struct AsteroidInst { float angle, dist, y, radius, speed; };
struct SmokePuff { float x, y, z, age, life, drift; int portal; };
struct TrailPt { float x, y, z, alpha; };

std::vector<TreeInst> g_trees;
std::vector<LanternInst> g_lanterns;
std::vector<StarInst> g_stars;
std::vector<AsteroidInst> g_asteroids;
std::vector<SmokePuff> g_smoke;
std::vector<TrailPt> g_trail;

GLuint g_terrain_list = 0;
GLuint g_font_base = 0;
GLUquadric* g_quad = nullptr;

// ---------------------------------------------------------------------------
// OpenGL Primitive Helpers (Textured + Lit)
// ---------------------------------------------------------------------------
void draw_textured_box(float sx, float sy, float sz, GLuint tex, float uv_scale = 1.0f) {
    const float hx = sx * 0.5f, hy = sy * 0.5f, hz = sz * 0.5f;
    if (tex) { glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D, tex); }
    glBegin(GL_QUADS);
    // Front
    glNormal3f(0, 0, 1);
    glTexCoord2f(0, 0); glVertex3f(-hx, -hy, hz);
    glTexCoord2f(uv_scale, 0); glVertex3f(hx, -hy, hz);
    glTexCoord2f(uv_scale, uv_scale); glVertex3f(hx, hy, hz);
    glTexCoord2f(0, uv_scale); glVertex3f(-hx, hy, hz);
    // Back
    glNormal3f(0, 0, -1);
    glTexCoord2f(0, 0); glVertex3f(hx, -hy, -hz);
    glTexCoord2f(uv_scale, 0); glVertex3f(-hx, -hy, -hz);
    glTexCoord2f(uv_scale, uv_scale); glVertex3f(-hx, hy, -hz);
    glTexCoord2f(0, uv_scale); glVertex3f(hx, hy, -hz);
    // Left
    glNormal3f(-1, 0, 0);
    glTexCoord2f(0, 0); glVertex3f(-hx, -hy, -hz);
    glTexCoord2f(uv_scale, 0); glVertex3f(-hx, -hy, hz);
    glTexCoord2f(uv_scale, uv_scale); glVertex3f(-hx, hy, hz);
    glTexCoord2f(0, uv_scale); glVertex3f(-hx, hy, -hz);
    // Right
    glNormal3f(1, 0, 0);
    glTexCoord2f(0, 0); glVertex3f(hx, -hy, hz);
    glTexCoord2f(uv_scale, 0); glVertex3f(hx, -hy, -hz);
    glTexCoord2f(uv_scale, uv_scale); glVertex3f(hx, hy, -hz);
    glTexCoord2f(0, uv_scale); glVertex3f(hx, hy, hz);
    // Top
    glNormal3f(0, 1, 0);
    glTexCoord2f(0, 0); glVertex3f(-hx, hy, hz);
    glTexCoord2f(uv_scale, 0); glVertex3f(hx, hy, hz);
    glTexCoord2f(uv_scale, uv_scale); glVertex3f(hx, hy, -hz);
    glTexCoord2f(0, uv_scale); glVertex3f(-hx, hy, -hz);
    // Bottom
    glNormal3f(0, -1, 0);
    glTexCoord2f(0, 0); glVertex3f(-hx, -hy, -hz);
    glTexCoord2f(uv_scale, 0); glVertex3f(hx, -hy, -hz);
    glTexCoord2f(uv_scale, uv_scale); glVertex3f(hx, -hy, hz);
    glTexCoord2f(0, uv_scale); glVertex3f(-hx, -hy, hz);
    glEnd();
    if (tex) glDisable(GL_TEXTURE_2D);
}

void draw_box(float sx, float sy, float sz) {
    draw_textured_box(sx, sy, sz, 0, 1.0f);
}

void draw_sphere_tex(float r, GLuint tex, int slices = 18, int stacks = 14) {
    if (tex) {
        glEnable(GL_TEXTURE_2D);
        glBindTexture(GL_TEXTURE_2D, tex);
        gluQuadricTexture(g_quad, GL_TRUE);
    } else {
        gluQuadricTexture(g_quad, GL_FALSE);
    }
    gluSphere(g_quad, r, slices, stacks);
    if (tex) glDisable(GL_TEXTURE_2D);
}

void draw_cyl(float r_bot, float r_top, float h, int slices = 12) {
    gluQuadricTexture(g_quad, GL_FALSE);
    gluCylinder(g_quad, r_bot, r_top, h, slices, 1);
}

void draw_text_raw(float x, float y, const char* txt, float r, float g, float b) {
    if (!g_font_base || !txt) return;
    glColor3f(r, g, b);
    glRasterPos2f(x, y);
    glListBase(g_font_base);
    glCallLists(static_cast<GLsizei>(std::strlen(txt)), GL_UNSIGNED_BYTE, txt);
}

// ---------------------------------------------------------------------------
// Build World Assets (Terrain, Pines, Lanterns, Stars, Asteroids, Chimney Smoke)
// ---------------------------------------------------------------------------
void build_world_assets() {
    g_trees.clear();
    for (int i = 0; i < 72; ++i) {
        const float ang = hash01(i * 19U + 3U) * 2.0f * kPi;
        const float rad = 11.0f + hash01(i * 23U + 7U) * 54.0f;
        const float tx = std::cos(ang) * rad;
        const float tz = std::sin(ang) * rad;
        if (std::fabs(tx) < 5.2f && tz > -24.0f && tz < 6.0f) continue;
        bool near_p = false;
        for (int p = 0; p < kPortalCount; ++p) {
            const float dx = tx - kPortals[p].x;
            const float dz = tz - kPortals[p].z;
            if (dx * dx + dz * dz < 30.0f) { near_p = true; break; }
        }
        if (near_p) continue;
        g_trees.push_back({tx, tz, oryon_world_terrain_height(tx, tz),
                           0.76f + hash01(i * 31U + 11U) * 0.92f,
                           hash01(i * 37U + 5U) * 6.28f});
    }

    // Warm alpine street lanterns flanking the village avenue
    g_lanterns.clear();
    for (int i = 0; i < 6; ++i) {
        const float lz = 2.0f - i * 3.8f;
        for (int side = -1; side <= 1; side += 2) {
            const float lx = side * 3.1f;
            g_lanterns.push_back({lx, lz, oryon_world_terrain_height(lx, lz)});
        }
    }

    g_stars.clear();
    for (int i = 0; i < 560; ++i) {
        const float theta = hash01(i * 41U + 1U) * 2.0f * kPi;
        const float phi = std::acos(lerpf(-0.15f, 1.0f, hash01(i * 43U + 2U)));
        const float dist = 150.0f + hash01(i * 47U + 3U) * 55.0f;
        g_stars.push_back({dist * std::sin(phi) * std::cos(theta),
                           dist * std::cos(phi) + 8.0f,
                           dist * std::sin(phi) * std::sin(theta),
                           0.55f + hash01(i * 53U + 4U) * 0.45f});
    }

    g_asteroids.clear();
    for (int i = 0; i < 90; ++i) {
        g_asteroids.push_back({hash01(i * 61U + 1U) * 2.0f * kPi,
                               18.0f + hash01(i * 67U + 2U) * 30.0f,
                               24.0f + hash01(i * 71U + 3U) * 14.0f,
                               0.22f + hash01(i * 73U + 4U) * 0.58f,
                               0.04f + hash01(i * 79U + 5U) * 0.14f});
    }

    g_smoke.clear();
    for (int p = 0; p < kPortalCount; ++p) {
        for (int k = 0; k < 5; ++k) {
            const float cy = oryon_world_terrain_height(kPortals[p].x, kPortals[p].z);
            g_smoke.push_back({kPortals[p].x, cy + 4.1f + k * 0.6f, kPortals[p].z,
                               k * 0.7f, 3.6f, hash01(p * 17U + k) * 0.5f, p});
        }
    }

    // Build textured 152x152m alpine terrain mesh
    if (g_terrain_list) glDeleteLists(g_terrain_list, 1);
    g_terrain_list = glGenLists(1);
    glNewList(g_terrain_list, GL_COMPILE);

    const int seg = 104;
    const float step = (kWorldHalf * 2.0f) / static_cast<float>(seg);
    const float eps = 0.6f;

    auto emit_v = [&](float vx, float vz) {
        const float vy = oryon_world_terrain_height(vx, vz);
        const float hx1 = oryon_world_terrain_height(vx + eps, vz);
        const float hx0 = oryon_world_terrain_height(vx - eps, vz);
        const float hz1 = oryon_world_terrain_height(vx, vz + eps);
        const float hz0 = oryon_world_terrain_height(vx, vz - eps);
        float nx = hx0 - hx1, ny = 2.0f * eps, nz = hz0 - hz1;
        const float len = std::sqrt(nx * nx + ny * ny + nz * nz);
        nx /= len; ny /= len; nz /= len;

        const float lane = (std::fabs(vx) < 2.2f && vz > -21.0f && vz < 5.0f) ? 1.0f : 0.0f;
        const float slope = clampf(1.0f - ny, 0.0f, 1.0f);
        const float ridge = clampf((vy - 1.0f) / 10.0f, 0.0f, 1.0f);
        float cr = lerpf(0.62f, 0.96f, ridge) - slope * 0.16f;
        float cg = lerpf(0.70f, 0.98f, ridge) - slope * 0.12f;
        float cb = lerpf(0.84f, 1.00f, ridge) - slope * 0.05f;
        if (lane > 0.5f) { cr *= 0.62f; cg *= 0.72f; cb *= 0.86f; }
        glNormal3f(nx, ny, nz);
        glColor3f(clampf(cr, 0.0f, 1.0f), clampf(cg, 0.0f, 1.0f), clampf(cb, 0.0f, 1.0f));
        glTexCoord2f(vx * 0.14f, vz * 0.14f);
        glVertex3f(vx, vy, vz);
    };

    if (g_tex_snow) {
        glEnable(GL_TEXTURE_2D);
        glBindTexture(GL_TEXTURE_2D, g_tex_snow);
    }
    for (int iz = 0; iz < seg; ++iz) {
        const float z0 = -kWorldHalf + iz * step;
        const float z1 = z0 + step;
        glBegin(GL_TRIANGLE_STRIP);
        for (int ix = 0; ix <= seg; ++ix) {
            const float vx = -kWorldHalf + ix * step;
            emit_v(vx, z0);
            emit_v(vx, z1);
        }
        glEnd();
    }
    if (g_tex_snow) glDisable(GL_TEXTURE_2D);

    // Subtle holographic village rings & portal pathways
    glDisable(GL_LIGHTING);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glLineWidth(1.5f);
    for (int ring = 1; ring <= 4; ++ring) {
        const float rad = ring * 6.0f;
        glColor4f(0.24f, 0.78f, 1.0f, 0.18f);
        glBegin(GL_LINE_LOOP);
        for (int i = 0; i < 64; ++i) {
            const float a = (i / 64.0f) * 2.0f * kPi;
            const float rx = std::cos(a) * rad, rz = std::sin(a) * rad;
            glVertex3f(rx, oryon_world_terrain_height(rx, rz) + 0.04f, rz);
        }
        glEnd();
    }
    for (int p = 0; p < kPortalCount; ++p) {
        const auto& cp = kPortals[p];
        glColor4f(cp.r, cp.g, cp.b, 0.28f);
        glBegin(GL_LINE_STRIP);
        for (int s = 0; s <= 18; ++s) {
            const float t = s / 18.0f;
            const float px = lerpf(0.0f, cp.x, t);
            const float pz = lerpf(1.3f, cp.z, t);
            glVertex3f(px, oryon_world_terrain_height(px, pz) + 0.05f, pz);
        }
        glEnd();
    }
    glDisable(GL_BLEND);
    glEnable(GL_LIGHTING);
    glEndList();
}

// ---------------------------------------------------------------------------
// Sky Dome, Volumetric Moon & Animated Aurora Borealis Ribbons
// ---------------------------------------------------------------------------
void draw_sky_and_aurora(float t, float alt, float tx, float tz, int sky_preset) {
    glDisable(GL_LIGHTING);
    glDisable(GL_FOG);
    glDepthMask(GL_FALSE);

    // Crossfaded spherical skybox domes (real generated alpine + space art!)
    glPushMatrix();
    glTranslatef(tx, 0.0f, tz);
    glRotatef(t * 0.4f, 0, 1, 0);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    if (g_tex_sky_alpine && sky_preset != 2 && alt < 0.96f) {
        float tint = (sky_preset == 1) ? 1.25f : 0.92f;
        glColor4f(tint * (sky_preset == 1 ? 1.05f : 0.85f),
                  tint * (sky_preset == 1 ? 0.92f : 0.92f),
                  tint, 1.0f - alt);
        draw_sphere_tex(185.0f, g_tex_sky_alpine, 28, 20);
    }
    if (g_tex_sky_space && (sky_preset == 2 || alt > 0.08f)) {
        glColor4f(1.0f, 1.0f, 1.0f, sky_preset == 2 ? 1.0f : alt);
        draw_sphere_tex(180.0f, g_tex_sky_space, 28, 20);
    }
    glDisable(GL_BLEND);
    glPopMatrix();

    // Twinkling stars
    glPointSize(1.8f);
    glBegin(GL_POINTS);
    for (const auto& s : g_stars) {
        const float tw = 0.70f + 0.30f * std::sin(t * 2.2f + s.x * 0.08f);
        glColor3f(s.bright * tw * 0.88f, s.bright * tw * 0.94f, s.bright * tw);
        glVertex3f(s.x + tx * 0.8f, s.y, s.z + tz * 0.8f);
    }
    glEnd();

    // Volumetric glowing Moon + Halo
    glPushMatrix();
    glTranslatef(tx - 46.0f, 52.0f, tz - 82.0f);
    glColor3f(0.95f, 0.97f, 1.0f);
    draw_sphere_tex(5.5f, 0, 18, 14);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE);
    glColor4f(0.55f, 0.78f, 1.0f, 0.22f);
    draw_sphere_tex(9.2f, 0, 16, 12);
    glColor4f(0.32f, 0.62f, 1.0f, 0.10f);
    draw_sphere_tex(14.0f, 0, 16, 12);
    glDisable(GL_BLEND);
    glPopMatrix();

    // Animated Aurora Borealis ribbons (in Aurora Night & Ice Dawn)
    if (sky_preset != 2) {
        glEnable(GL_BLEND);
        glBlendFunc(GL_SRC_ALPHA, GL_ONE);
        for (int band = 0; band < 3; ++band) {
            glBegin(GL_TRIANGLE_STRIP);
            for (int i = 0; i <= 40; ++i) {
                const float u = i / 40.0f;
                const float ax = tx + (u - 0.5f) * 150.0f;
                const float az = tz - 44.0f - band * 14.0f + std::sin(u * 6.28f + t * 0.24f + band * 1.3f) * 11.0f;
                const float ay = 26.0f + band * 5.0f + std::cos(u * 9.0f - t * 0.3f) * 3.0f;
                const float wave = 0.5f + 0.5f * std::sin(u * 12.0f + t * 0.6f + band);
                const float ar = (band == 2) ? 0.52f : 0.10f;
                const float ag = (band == 2) ? 0.28f : 0.96f;
                const float ab = (band == 1) ? 0.96f : 0.72f;
                glColor4f(ar, ag, ab, 0.18f * wave * (1.0f - alt * 0.6f));
                glVertex3f(ax, ay, az);
                glColor4f(ar, ag, ab, 0.0f);
                glVertex3f(ax, ay + 15.0f, az - 4.0f);
            }
            glEnd();
        }
        glDisable(GL_BLEND);
    }

    // Ringed planet floating high in space
    glPushMatrix();
    glTranslatef(tx + 34.0f, 46.0f, tz - 68.0f);
    glColor3f(0.28f, 0.64f, 0.98f);
    draw_sphere_tex(6.0f, 0, 22, 18);
    glRotatef(26.0f, 1, 0, 0.3f);
    glColor3f(0.62f, 0.85f, 1.0f);
    glBegin(GL_LINE_LOOP);
    for (int i = 0; i < 64; ++i) {
        const float a = (i / 64.0f) * 2.0f * kPi;
        glVertex3f(std::cos(a) * 10.2f, 0, std::sin(a) * 10.2f);
    }
    glEnd();
    glPopMatrix();

    glDepthMask(GL_TRUE);
    glEnable(GL_LIGHTING);
}

// ---------------------------------------------------------------------------
// Village Props: Pines, Lanterns, Textured Cottages + Chimney Smoke
// ---------------------------------------------------------------------------
void draw_pine_tree(const TreeInst& tr, float t) {
    const float sway = oryon_world_eval_wind(t, tr.x, tr.z) * 16.0f;
    glPushMatrix();
    glTranslatef(tr.x, tr.y, tr.z);
    glScalef(tr.scale, tr.scale, tr.scale);
    glRotatef(sway * 0.45f, 0, 0, 1);
    glRotatef(sway * 0.25f, 1, 0, 0);

    glPushMatrix();
    glRotatef(-90.0f, 1, 0, 0);
    glColor3f(0.25f, 0.16f, 0.11f);
    draw_cyl(0.22f, 0.15f, 1.45f, 8);
    glPopMatrix();

    const float tiers[3][3] = {{1.15f, 1.48f, 1.90f}, {2.28f, 1.14f, 1.68f}, {3.30f, 0.80f, 1.45f}};
    for (int i = 0; i < 3; ++i) {
        glPushMatrix();
        glTranslatef(0, tiers[i][0], 0);
        glRotatef(-90.0f, 1, 0, 0);
        glColor3f(0.07f + i * 0.02f, 0.23f + i * 0.04f, 0.26f + i * 0.04f);
        draw_cyl(tiers[i][1], 0.02f, tiers[i][2], 10);
        glTranslatef(0, 0, tiers[i][2] * 0.62f);
        glColor3f(0.84f, 0.92f, 1.0f);
        draw_cyl(tiers[i][1] * 0.44f, 0.01f, tiers[i][2] * 0.40f, 10);
        glPopMatrix();
    }
    glPopMatrix();
}

void draw_lantern(const LanternInst& l, float t) {
    glPushMatrix();
    glTranslatef(l.x, l.y, l.z);
    glColor3f(0.18f, 0.20f, 0.26f);
    glPushMatrix();
    glRotatef(-90.0f, 1, 0, 0);
    draw_cyl(0.06f, 0.045f, 2.15f, 8);
    glPopMatrix();

    const float flicker = 0.88f + 0.12f * std::sin(t * 7.0f + l.z);
    glDisable(GL_LIGHTING);
    glTranslatef(0, 2.22f, 0);
    glColor3f(1.0f * flicker, 0.82f * flicker, 0.42f * flicker);
    draw_sphere_tex(0.14f, 0, 10, 8);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE);
    glColor4f(1.0f, 0.78f, 0.35f, 0.22f * flicker);
    draw_sphere_tex(0.55f, 0, 12, 10);
    glDisable(GL_BLEND);
    glEnable(GL_LIGHTING);
    glPopMatrix();
}

void draw_portal_cottage(const CottagePortal& cp, float t, bool active) {
    const float cy = oryon_world_terrain_height(cp.x, cp.z);
    glPushMatrix();
    glTranslatef(cp.x, cy, cp.z);
    glRotatef(cp.yaw_deg, 0, 1, 0);

    // Textured stone base
    glColor3f(0.82f, 0.86f, 0.94f);
    glPushMatrix();
    glTranslatef(0, 0.24f, 0);
    draw_textured_box(3.9f, 0.48f, 3.3f, g_tex_stone, 2.0f);
    glPopMatrix();

    // Textured timber walls
    glColor3f(0.92f, 0.88f, 0.86f);
    glPushMatrix();
    glTranslatef(0, 1.48f, 0);
    draw_textured_box(3.45f, 2.15f, 2.85f, g_tex_timber, 1.6f);
    glPopMatrix();

    // Stone chimney
    glColor3f(0.75f, 0.80f, 0.90f);
    glPushMatrix();
    glTranslatef(1.05f, 3.35f, -0.55f);
    draw_textured_box(0.55f, 1.25f, 0.55f, g_tex_stone, 1.0f);
    glPopMatrix();

    // Snow-textured gabled roof
    glColor3f(0.92f, 0.96f, 1.0f);
    glPushMatrix();
    glTranslatef(-1.08f, 2.95f, 0);
    glRotatef(32.0f, 0, 0, 1);
    draw_textured_box(2.65f, 0.28f, 3.45f, g_tex_snow, 1.5f);
    glPopMatrix();
    glPushMatrix();
    glTranslatef(1.08f, 2.95f, 0);
    glRotatef(-32.0f, 0, 0, 1);
    draw_textured_box(2.65f, 0.28f, 3.45f, g_tex_snow, 1.5f);
    glPopMatrix();

    // Glowing portal door & warm lit windows
    glDisable(GL_LIGHTING);
    const float pulse = 0.72f + 0.28f * std::sin(t * 3.8f + cp.x);
    glColor3f(cp.r * pulse, cp.g * pulse, cp.b * pulse);
    glPushMatrix();
    glTranslatef(0, 1.26f, 1.46f);
    draw_box(1.18f, 1.82f, 0.08f);
    glPopMatrix();

    glColor3f(1.0f, 0.92f, 0.76f);
    glPushMatrix();
    glTranslatef(-1.08f, 1.66f, 1.45f);
    draw_textured_box(0.58f, 0.58f, 0.06f, g_tex_windows, 1.0f);
    glPopMatrix();
    glPushMatrix();
    glTranslatef(1.08f, 1.66f, 1.45f);
    draw_textured_box(0.58f, 0.58f, 0.06f, g_tex_windows, 1.0f);
    glPopMatrix();

    // Sky beacon
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE);
    glColor4f(cp.r, cp.g, cp.b, active ? 0.36f : 0.14f);
    glPushMatrix();
    glTranslatef(0, 3.25f, 0);
    glRotatef(-90.0f, 1, 0, 0);
    draw_cyl(active ? 0.44f : 0.24f, 0.04f, active ? 13.0f : 6.8f, 12);
    glPopMatrix();
    glDisable(GL_BLEND);

    draw_text_raw(-0.95f, 4.45f, cp.label, cp.r, cp.g, cp.b);
    glEnable(GL_LIGHTING);
    glPopMatrix();
}

// ---------------------------------------------------------------------------
// Sculpted Textured Robotic Raccoon ("ORYON")
// ---------------------------------------------------------------------------
void draw_raccoon(const float st[14], const float rig[24], float audio_lvl, bool speaking,
                  bool user_speaking, bool thinking, float flip_angle) {
    const float rx = st[0], ry = st[1], rz = st[2];
    const float yaw_deg = st[3] * kDeg;
    const float mouth_open = st[7];
    const float sim_t = st[13];

    const float head_yaw = rig[0] * kDeg, head_pitch = rig[1] * kDeg, head_roll = rig[2] * kDeg;
    const float ear_l = rig[3] * kDeg, ear_r = rig[4] * kDeg;
    const float arm_lx = rig[5] * kDeg, arm_lz = rig[6] * kDeg;
    const float arm_rx = rig[7] * kDeg, arm_rz = rig[8] * kDeg;
    const float leg_lx = rig[9] * kDeg, leg_rx = rig[10] * kDeg;
    const float bob = rig[11], lean = rig[12] * kDeg;
    const float thruster = clampf(rig[13], 0.0f, 1.4f);
    const float breath = rig[14];
    const float tail_y[4] = {rig[17] * kDeg, rig[18] * kDeg, rig[19] * kDeg, rig[20] * kDeg};
    const float tail_x[4] = {rig[21] * kDeg, rig[21] * kDeg * 0.5f, rig[22] * kDeg, rig[22] * kDeg * 0.8f};

    // Contact shadow + reactive voice halo
    const float gy = oryon_world_terrain_height(rx, rz);
    const float h_above = std::max(0.0f, ry - gy);
    glDisable(GL_LIGHTING);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glPushMatrix();
    glTranslatef(rx, gy + 0.03f, rz);
    const float s_rad = clampf(0.92f - h_above * 0.035f, 0.28f, 0.92f);
    glColor4f(0.0f, 0.02f, 0.06f, clampf(0.48f - h_above * 0.02f, 0.08f, 0.48f));
    glBegin(GL_TRIANGLE_FAN);
    glVertex3f(0, 0, 0);
    for (int i = 0; i <= 28; ++i) {
        const float a = (i / 28.0f) * 2.0f * kPi;
        glVertex3f(std::cos(a) * s_rad, 0, std::sin(a) * s_rad);
    }
    glEnd();

    float hr = 0.22f, hg = 0.80f, hb = 1.0f, ha = 0.28f;
    if (user_speaking) { hr = 0.18f; hg = 1.0f; hb = 0.58f; ha = 0.78f; }
    else if (thinking) { hr = 1.0f; hg = 0.76f; hb = 0.20f; ha = 0.78f; }
    else if (speaking) { hr = 0.18f; hg = 0.94f; hb = 1.0f; ha = 0.62f + audio_lvl * 0.35f; }
    const float ring_r = 1.0f + (speaking ? audio_lvl * 0.32f : 0.0f) + 0.04f * std::sin(sim_t * 3.2f);
    glLineWidth(speaking || user_speaking ? 3.5f : 2.0f);
    glColor4f(hr, hg, hb, ha);
    glBegin(GL_LINE_LOOP);
    for (int i = 0; i < 40; ++i) {
        const float a = (i / 40.0f) * 2.0f * kPi;
        glVertex3f(std::cos(a) * ring_r, 0.04f, std::sin(a) * ring_r);
    }
    glEnd();
    glPopMatrix();
    glDisable(GL_BLEND);
    glEnable(GL_LIGHTING);

    // Character root
    glPushMatrix();
    glTranslatef(rx, ry + bob, rz);
    glRotatef(yaw_deg, 0, 1, 0);
    glRotatef(lean, 1, 0, 0);
    if (flip_angle > 0.0f) {
        glTranslatef(0, 0.95f, 0);
        glRotatef(flip_angle, 1, 0, 0);
        glTranslatef(0, -0.95f, 0);
    }

    // ---- TORSO (Sculpted Armored Fur Suit + Rotating Arc Core) ----
    const float c_sc = 1.0f + breath * 0.032f;
    glPushMatrix();
    glTranslatef(0, 0.92f, 0);
    glScalef(c_sc, 1.0f, c_sc);
    glColor3f(0.86f, 0.88f, 0.92f);
    draw_textured_box(0.56f, 0.64f, 0.40f, g_tex_fur, 1.0f);
    // Shoulder pauldrons
    for (int side = -1; side <= 1; side += 2) {
        glPushMatrix();
        glTranslatef(side * 0.30f, 0.24f, 0.0f);
        glColor3f(0.24f, 0.28f, 0.36f);
        draw_sphere_tex(0.135f, 0, 12, 10);
        glPopMatrix();
    }
    // Tactical belt & harness
    glColor3f(0.46f, 0.28f, 0.16f);
    draw_box(0.60f, 0.11f, 0.44f);
    glDisable(GL_LIGHTING);
    glPushMatrix();
    glTranslatef(0, 0.12f, 0.215f);
    glColor3f(hr, hg, hb);
    draw_sphere_tex(0.088f, 0, 14, 12);
    glRotatef(sim_t * 95.0f, 0, 0, 1);
    glLineWidth(2.0f);
    glBegin(GL_LINE_LOOP);
    for (int i = 0; i < 18; ++i) {
        const float a = (i / 18.0f) * 2.0f * kPi;
        glVertex3f(std::cos(a) * 0.125f, std::sin(a) * 0.125f, 0.0f);
    }
    glEnd();
    glPopMatrix();
    glEnable(GL_LIGHTING);
    glPopMatrix();

    // ---- JETPACK + THRUSTER PLUMES ----
    glPushMatrix();
    glTranslatef(0, 0.95f, -0.26f);
    glColor3f(0.20f, 0.24f, 0.32f);
    draw_box(0.42f, 0.50f, 0.18f);
    for (int side = -1; side <= 1; side += 2) {
        glPushMatrix();
        glTranslatef(side * 0.135f, -0.25f, 0.0f);
        glRotatef(90.0f, 1, 0, 0);
        glColor3f(0.38f, 0.42f, 0.50f);
        draw_cyl(0.068f, 0.088f, 0.14f, 10);
        if (thruster > 0.05f) {
            glDisable(GL_LIGHTING);
            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE);
            glTranslatef(0, 0, 0.14f);
            const float fl_len = 0.42f + thruster * 1.15f + 0.14f * std::sin(sim_t * 42.0f + side);
            glColor4f(0.18f, 0.88f, 1.0f, 0.86f);
            draw_cyl(0.085f, 0.01f, fl_len, 10);
            glColor4f(1.0f, 0.94f, 0.58f, 0.92f);
            draw_cyl(0.044f, 0.005f, fl_len * 0.58f, 8);
            glDisable(GL_BLEND);
            glEnable(GL_LIGHTING);
        }
        glPopMatrix();
    }
    glPopMatrix();

    // ---- HEAD (Textured Fur, Bandit Mask, Blinking Amber Eyes, Lip-Sync Jaw) ----
    const bool blink = (std::fmod(sim_t, 4.3f) > 4.18f);
    glPushMatrix();
    glTranslatef(0, 1.49f, 0.03f);
    glRotatef(head_yaw, 0, 1, 0);
    glRotatef(head_pitch, 1, 0, 0);
    glRotatef(head_roll, 0, 0, 1);

    glPushMatrix();
    glScalef(1.16f, 0.96f, 1.04f);
    glColor3f(0.95f, 0.92f, 0.88f);
    draw_sphere_tex(0.285f, g_tex_fur, 22, 16);
    glPopMatrix();

    for (int side = -1; side <= 1; side += 2) {
        glPushMatrix();
        glTranslatef(side * 0.245f, -0.05f, 0.08f);
        glScalef(1.05f, 0.65f, 0.82f);
        glColor3f(0.84f, 0.80f, 0.75f);
        draw_sphere_tex(0.115f, 0, 10, 8);
        glPopMatrix();
    }

    glPushMatrix();
    glTranslatef(0, 0.03f, 0.22f);
    glColor3f(0.07f, 0.07f, 0.10f);
    draw_box(0.43f, 0.145f, 0.11f);
    glPopMatrix();

    glDisable(GL_LIGHTING);
    for (int side = -1; side <= 1; side += 2) {
        glPushMatrix();
        glTranslatef(side * 0.115f, 0.04f, 0.285f);
        glScalef(1.0f, blink ? 0.15f : 1.0f, 1.0f);
        glColor3f(1.0f, 0.80f, 0.26f);
        draw_sphere_tex(0.050f, 0, 12, 10);
        if (!blink) {
            glTranslatef(0, 0.008f, 0.038f);
            glColor3f(0.06f, 0.04f, 0.02f);
            draw_sphere_tex(0.022f, 0, 8, 6);
        }
        glPopMatrix();
    }
    glEnable(GL_LIGHTING);

    // Snout & nose
    glPushMatrix();
    glTranslatef(0, -0.05f, 0.28f);
    glScalef(1.0f, 0.72f, 1.32f);
    glColor3f(0.84f, 0.80f, 0.74f);
    draw_sphere_tex(0.112f, 0, 12, 10);
    glPopMatrix();
    glPushMatrix();
    glTranslatef(0, -0.02f, 0.42f);
    glColor3f(0.07f, 0.06f, 0.08f);
    draw_sphere_tex(0.044f, 0, 8, 8);
    glPopMatrix();

    // Articulated speaking jaw
    glPushMatrix();
    glTranslatef(0, -0.148f - mouth_open * 0.095f, 0.25f);
    glRotatef(mouth_open * 26.0f, 1, 0, 0);
    glColor3f(0.72f, 0.68f, 0.62f);
    draw_box(0.175f, 0.052f, 0.145f);
    if (mouth_open > 0.10f) {
        glDisable(GL_LIGHTING);
        glTranslatef(0, 0.032f, 0.01f);
        glColor3f(0.95f, 0.34f, 0.40f);
        draw_box(0.125f, 0.025f, 0.085f);
        glEnable(GL_LIGHTING);
    }
    glPopMatrix();

    // Ears with servo micro-twitch
    for (int side = -1; side <= 1; side += 2) {
        glPushMatrix();
        glTranslatef(side * 0.205f, 0.22f, -0.02f);
        glRotatef((side < 0 ? ear_l : ear_r) * 0.9f, 1, 0, 0);
        glRotatef(-side * 16.0f, 0, 0, 1);
        glRotatef(-90.0f, 1, 0, 0);
        glColor3f(0.38f, 0.34f, 0.31f);
        draw_cyl(0.098f, 0.012f, 0.25f, 10);
        glTranslatef(0, 0.03f, 0.02f);
        glColor3f(0.90f, 0.72f, 0.66f);
        draw_cyl(0.058f, 0.008f, 0.17f, 8);
        glPopMatrix();
    }
    glPopMatrix();

    // ---- ARMS & BIPEDAL LEGS ----
    for (int side = -1; side <= 1; side += 2) {
        glPushMatrix();
        glTranslatef(side * 0.36f, 1.15f, 0.0f);
        glRotatef(side < 0 ? arm_lx : arm_rx, 1, 0, 0);
        glRotatef(side < 0 ? arm_lz * 0.45f : arm_rz * 0.45f, 0, 0, 1);
        glTranslatef(0, -0.22f, 0);
        glColor3f(0.88f, 0.85f, 0.82f);
        draw_textured_box(0.16f, 0.44f, 0.16f, g_tex_fur, 1.0f);
        glTranslatef(0, -0.27f, 0);
        glColor3f(0.18f, 0.24f, 0.32f);
        draw_box(0.14f, 0.15f, 0.14f);
        glPopMatrix();

        glPushMatrix();
        glTranslatef(side * 0.16f, 0.56f, 0.0f);
        glRotatef(side < 0 ? leg_lx : leg_rx, 1, 0, 0);
        glTranslatef(0, -0.24f, 0);
        glColor3f(0.28f, 0.32f, 0.40f);
        draw_box(0.18f, 0.46f, 0.19f);
        glTranslatef(0, -0.27f, 0.05f);
        glColor3f(0.13f, 0.16f, 0.22f);
        draw_box(0.21f, 0.12f, 0.29f);
        glPopMatrix();
    }

    // ---- 4-SEGMENT TEXTURED RINGED TAIL ----
    glPushMatrix();
    glTranslatef(0, 0.68f, -0.22f);
    for (int i = 0; i < 4; ++i) {
        glRotatef(tail_y[i] * 0.35f, 1, 0, 0);
        glRotatef(tail_x[i] * 0.65f, 0, 1, 0);
        const float r = lerpf(0.118f, 0.078f, i / 3.0f);
        if (g_tex_tail) glColor3f(0.95f, 0.92f, 0.90f);
        else if (i % 2 == 0) glColor3f(0.48f, 0.44f, 0.38f);
        else glColor3f(0.10f, 0.10f, 0.13f);
        glPushMatrix();
        glTranslatef(0, 0, -0.14f);
        glScalef(1.0f, 0.95f, 1.48f);
        draw_sphere_tex(r, g_tex_tail, 12, 10);
        glPopMatrix();
        glTranslatef(0, 0, -0.24f);
    }
    glPopMatrix();

    glPopMatrix();
}

// ---------------------------------------------------------------------------
// 2D Tactical HUD Overlay & Radar Minimap (pure OpenGL Ortho!)
// ---------------------------------------------------------------------------
void draw_hud_overlay(int w, int h, float fps, const float st[14], const float vel[3],
                      int cam_mode, int sky_preset, bool auto_patrol, bool voice_on,
                      bool speaking, bool user_sp, bool thinking) {
    glDisable(GL_LIGHTING);
    glDisable(GL_DEPTH_TEST);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);

    glMatrixMode(GL_PROJECTION);
    glPushMatrix();
    glLoadIdentity();
    glOrtho(0, w, h, 0, -1, 1);
    glMatrixMode(GL_MODELVIEW);
    glPushMatrix();
    glLoadIdentity();

    auto panel = [](float x, float y, float pw, float ph, float r, float g, float b, float a) {
        glColor4f(r, g, b, a);
        glBegin(GL_QUADS);
        glVertex2f(x, y); glVertex2f(x + pw, y); glVertex2f(x + pw, y + ph); glVertex2f(x, y + ph);
        glEnd();
    };

    const char* cam_names[4] = {"CHASE", "ORBIT", "CINEMATIC", "PORTRAIT"};
    const char* sky_names[3] = {"AURORA NIGHT", "ICE DAWN", "DEEP SPACE"};
    const float hspd = std::sqrt(vel[0] * vel[0] + vel[2] * vel[2]);
    const float alt_m = std::max(0.0f, st[1] - oryon_world_terrain_height(st[0], st[2]));

    // Top-left status card
    panel(16, 16, 330, 82, 0.03f, 0.06f, 0.12f, 0.72f);
    glLineWidth(1.5f);
    glColor4f(0.20f, 0.78f, 1.0f, 0.55f);
    glBegin(GL_LINE_LOOP);
    glVertex2f(16, 16); glVertex2f(346, 16); glVertex2f(346, 98); glVertex2f(16, 98);
    glEnd();

    char line1[128], line2[128];
    std::snprintf(line1, sizeof(line1), "ORYON 3D ROBOTICS  |  %.0f FPS  |  %s", fps, auto_patrol ? "RL-PATROL" : "FREE ROAM");
    std::snprintf(line2, sizeof(line2), "CAM: %s   SKY: %s", cam_names[cam_mode], sky_names[sky_preset]);
    draw_text_raw(28, 38, line1, 0.48f, 0.90f, 1.0f);
    draw_text_raw(28, 60, line2, 0.78f, 0.86f, 0.96f);

    const char* vtxt = !voice_on ? "VOICE: OFFLINE (Press V to launch HUD)"
                       : (user_sp ? "VOICE: LISTENING..."
                          : (thinking ? "VOICE: THINKING..."
                             : (speaking ? "VOICE: ORYON SPEAKING" : "VOICE: LINKED & READY")));
    float vr = !voice_on ? 0.62f : (user_sp ? 0.22f : (thinking ? 1.0f : (speaking ? 0.20f : 0.36f)));
    float vg = !voice_on ? 0.68f : (user_sp ? 1.0f : (thinking ? 0.78f : (speaking ? 0.94f : 0.86f)));
    float vb = !voice_on ? 0.78f : (user_sp ? 0.60f : (thinking ? 0.22f : (speaking ? 1.0f : 0.95f)));
    draw_text_raw(28, 82, vtxt, vr, vg, vb);

    // Top-right 152x152m Radar Minimap
    const float mr = 58.0f, mx = w - mr - 20.0f, my = mr + 20.0f;
    glColor4f(0.03f, 0.06f, 0.12f, 0.74f);
    glBegin(GL_TRIANGLE_FAN);
    glVertex2f(mx, my);
    for (int i = 0; i <= 36; ++i) {
        const float a = (i / 36.0f) * 2.0f * kPi;
        glVertex2f(mx + std::cos(a) * mr, my + std::sin(a) * mr);
    }
    glEnd();
    glColor4f(0.22f, 0.80f, 1.0f, 0.55f);
    glBegin(GL_LINE_LOOP);
    for (int i = 0; i < 36; ++i) {
        const float a = (i / 36.0f) * 2.0f * kPi;
        glVertex2f(mx + std::cos(a) * mr, my + std::sin(a) * mr);
    }
    glEnd();
    // Portal blips
    const float scale = mr / 32.0f;
    for (int p = 0; p < kPortalCount; ++p) {
        float px = mx + clampf(kPortals[p].x * scale, -mr + 5, mr - 5);
        float py = my + clampf(kPortals[p].z * scale, -mr + 5, mr - 5);
        glColor3f(kPortals[p].r, kPortals[p].g, kPortals[p].b);
        panel(px - 3, py - 3, 6, 6, kPortals[p].r, kPortals[p].g, kPortals[p].b, 0.95f);
    }
    // ORYON arrow blip
    float ox = mx + clampf(st[0] * scale, -mr + 5, mr - 5);
    float oz = my + clampf(st[2] * scale, -mr + 5, mr - 5);
    glColor3f(1.0f, 1.0f, 1.0f);
    panel(ox - 3.5f, oz - 3.5f, 7, 7, 0.2f, 0.95f, 1.0f, 1.0f);
    draw_text_raw(mx - 22, my + mr + 16, "RADAR", 0.55f, 0.82f, 0.98f);

    // Bottom telemetry & controls bar
    panel(16, h - 54, w - 32.0f, 38, 0.03f, 0.06f, 0.12f, 0.72f);
    char tele[256];
    std::snprintf(tele, sizeof(tele),
                  "SPD %4.1f m/s   ALT %4.1f m   |   [WASD] Move  [Shift] Sprint  [Space] Jump  [F] Jetpack  [1-5] Portals  [C] Cam  [N] Sky  [T] Patrol  [G] Space  [J] Flip  [V] Voice",
                  hspd, alt_m);
    draw_text_raw(28, h - 31, tele, 0.82f, 0.90f, 0.98f);

    // Speed & altitude mini bars above footer
    panel(16, h - 72, 220, 12, 0.04f, 0.08f, 0.16f, 0.72f);
    panel(16, h - 72, clampf(hspd / 11.0f, 0.0f, 1.0f) * 220.0f, 12, 0.18f, 0.88f, 1.0f, 0.88f);
    panel(248, h - 72, 220, 12, 0.04f, 0.08f, 0.16f, 0.72f);
    panel(248, h - 72, clampf(alt_m / 30.0f, 0.0f, 1.0f) * 220.0f, 12, 0.42f, 0.96f, 0.62f, 0.88f);

    glPopMatrix();
    glMatrixMode(GL_PROJECTION);
    glPopMatrix();
    glMatrixMode(GL_MODELVIEW);

    glDisable(GL_BLEND);
    glEnable(GL_DEPTH_TEST);
    glEnable(GL_LIGHTING);
}

// ---------------------------------------------------------------------------
// App State & Window Loop
// ---------------------------------------------------------------------------
HWND g_hwnd = nullptr;
HDC g_hdc = nullptr;
HGLRC g_hrc = nullptr;
int g_win_w = 1360, g_win_h = 800;
bool g_running = true;
bool g_keys[256]{};
bool g_mouse_drag = false;
POINT g_last_mouse{0, 0};

float g_cam_yaw = 18.0f, g_cam_pitch = 16.0f, g_cam_dist = 8.8f;
int g_cam_mode = 0;   // 0=Chase, 1=Orbit, 2=Cinematic, 3=Portrait
int g_sky_preset = 0; // 0=Aurora Night, 1=Ice Dawn, 2=Deep Space
bool g_auto_patrol = false;
int g_patrol_idx = 0;
float g_patrol_timer = 0.0f;
bool g_force_space = false;
float g_flip_angle = 0.0f;
bool g_flip_active = false;
float g_snow_buf[kSnowMax * 4];

LRESULT CALLBACK wnd_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
        case WM_CLOSE:
        case WM_DESTROY:
            g_running = false;
            PostQuitMessage(0);
            return 0;
        case WM_SIZE:
            g_win_w = std::max(1, static_cast<int>(LOWORD(lp)));
            g_win_h = std::max(1, static_cast<int>(HIWORD(lp)));
            glViewport(0, 0, g_win_w, g_win_h);
            return 0;
        case WM_KEYDOWN:
            if (wp < 256) g_keys[wp] = true;
            if (wp == VK_ESCAPE) { g_running = false; PostQuitMessage(0); }
            else if (wp == 'R') { oryon_world_init(kSnowMax); g_auto_patrol = false; g_force_space = false; g_trail.clear(); }
            else if (wp == 'T') { g_auto_patrol = !g_auto_patrol; g_patrol_timer = 0.0f; }
            else if (wp == 'C') { g_cam_mode = (g_cam_mode + 1) % 4; }
            else if (wp == 'N') { g_sky_preset = (g_sky_preset + 1) % 3; }
            else if (wp == 'J') { g_flip_active = true; g_flip_angle = 0.0f; }
            else if (wp == 'V') {
                if (g_voice.online.load()) {
                    ShellExecuteA(nullptr, "open", "http://127.0.0.1:8765/", nullptr, nullptr, SW_SHOWNORMAL);
                } else {
                    ShellExecuteA(nullptr, "open", "C:\\Assistant\\ORYON_Native.exe", nullptr, "C:\\Assistant", SW_SHOWNORMAL);
                }
            } else if (wp == 'G') {
                g_force_space = !g_force_space;
                g_auto_patrol = false;
                oryon_world_set_portal(g_force_space ? "space" : "center");
            } else if (wp >= '1' && wp <= '5') {
                const int idx = static_cast<int>(wp - '1');
                g_force_space = false;
                g_auto_patrol = false;
                oryon_world_set_portal(kPortals[idx].key);
                trigger_portal_remote(kPortals[idx].key);
            }
            return 0;
        case WM_KEYUP:
            if (wp < 256) g_keys[wp] = false;
            return 0;
        case WM_LBUTTONDOWN:
            g_mouse_drag = true;
            g_last_mouse.x = static_cast<short>(LOWORD(lp));
            g_last_mouse.y = static_cast<short>(HIWORD(lp));
            SetCapture(hwnd);
            return 0;
        case WM_LBUTTONUP:
            g_mouse_drag = false;
            ReleaseCapture();
            return 0;
        case WM_MOUSEMOVE:
            if (g_mouse_drag) {
                const int mx = static_cast<short>(LOWORD(lp));
                const int my = static_cast<short>(HIWORD(lp));
                g_cam_yaw -= (mx - g_last_mouse.x) * 0.35f;
                g_cam_pitch = clampf(g_cam_pitch + (my - g_last_mouse.y) * 0.28f, -18.0f, 68.0f);
                g_last_mouse.x = mx;
                g_last_mouse.y = my;
                if (g_cam_mode == 0) g_cam_mode = 1;
            }
            return 0;
        case WM_MOUSEWHEEL:
            g_cam_dist = clampf(g_cam_dist - (GET_WHEEL_DELTA_WPARAM(wp) / 120.0f) * 1.25f, 3.0f, 36.0f);
            return 0;
        default:
            return DefWindowProcA(hwnd, msg, wp, lp);
    }
}

bool init_gl(HWND hwnd) {
    g_hdc = GetDC(hwnd);
    PIXELFORMATDESCRIPTOR pfd{};
    pfd.nSize = sizeof(pfd);
    pfd.nVersion = 1;
    pfd.dwFlags = PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER;
    pfd.iPixelType = PFD_TYPE_RGBA;
    pfd.cColorBits = 32;
    pfd.cDepthBits = 24;
    pfd.iLayerType = PFD_MAIN_PLANE;
    const int pf = ChoosePixelFormat(g_hdc, &pfd);
    if (!pf || !SetPixelFormat(g_hdc, pf, &pfd)) return false;
    g_hrc = wglCreateContext(g_hdc);
    if (!g_hrc || !wglMakeCurrent(g_hdc, g_hrc)) return false;

    g_quad = gluNewQuadric();
    gluQuadricNormals(g_quad, GLU_SMOOTH);

    glEnable(GL_DEPTH_TEST);
    glEnable(GL_NORMALIZE);
    glShadeModel(GL_SMOOTH);
    glEnable(GL_COLOR_MATERIAL);
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE);

    // 3-Point Blender-style Lighting (Moon Key + Aurora Rim + Warm Bounce)
    glEnable(GL_LIGHTING);
    glEnable(GL_LIGHT0);
    glEnable(GL_LIGHT1);
    glEnable(GL_LIGHT2);
    const float amb0[4]  = {0.22f, 0.27f, 0.38f, 1.0f};
    const float diff0[4] = {0.88f, 0.92f, 1.00f, 1.0f};
    glLightfv(GL_LIGHT0, GL_AMBIENT, amb0);
    glLightfv(GL_LIGHT0, GL_DIFFUSE, diff0);
    const float diff1[4] = {0.16f, 0.62f, 0.88f, 1.0f};
    glLightfv(GL_LIGHT1, GL_DIFFUSE, diff1);
    const float diff2[4] = {0.42f, 0.30f, 0.20f, 1.0f};
    glLightfv(GL_LIGHT2, GL_DIFFUSE, diff2);

    HFONT font = CreateFontA(-14, 0, 0, 0, FW_BOLD, FALSE, FALSE, FALSE,
                             ANSI_CHARSET, OUT_TT_PRECIS, CLIP_DEFAULT_PRECIS,
                             ANTIALIASED_QUALITY, FF_DONTCARE | DEFAULT_PITCH, "Consolas");
    HFONT old_font = static_cast<HFONT>(SelectObject(g_hdc, font));
    g_font_base = glGenLists(128);
    wglUseFontBitmapsA(g_hdc, 0, 128, g_font_base);
    SelectObject(g_hdc, old_font);
    DeleteObject(font);

    init_textures();
    build_world_assets();
    return true;
}

void update_particles(float dt, const float st[14], const float rig[24]) {
    // Chimney smoke
    for (auto& s : g_smoke) {
        s.age += dt;
        s.y += dt * 1.15f;
        s.x += dt * (0.28f + 0.14f * std::sin(st[13] + s.drift));
        if (s.age > s.life) {
            const auto& cp = kPortals[s.portal];
            s.age = 0.0f;
            s.x = cp.x;
            s.z = cp.z;
            s.y = oryon_world_terrain_height(cp.x, cp.z) + 4.0f;
        }
    }
    // Jetpack plasma trail
    const float thrust = rig[13];
    if (thrust > 0.1f || st[1] - oryon_world_terrain_height(st[0], st[2]) > 0.45f) {
        g_trail.push_back({st[0], st[1] + 0.55f, st[2], 0.85f});
        if (g_trail.size() > 64) g_trail.erase(g_trail.begin());
    }
    for (auto& tp : g_trail) tp.alpha -= dt * 1.25f;
    g_trail.erase(std::remove_if(g_trail.begin(), g_trail.end(),
                                 [](const TrailPt& p) { return p.alpha <= 0.02f; }), g_trail.end());
}

void render_frame(float fps, const float st[14], const float vel[3], const float rig[24],
                  float audio_lvl, bool speaking, bool user_sp, bool thinking) {
    const float alt = clampf(st[10], 0.0f, 1.0f);
    const float t = st[13];
    const float tx = st[0], ty = st[1] + 1.18f, tz = st[2];

    const float bg_r = (g_sky_preset == 1) ? lerpf(0.08f, 0.01f, alt) : 0.02f;
    const float bg_g = (g_sky_preset == 1) ? lerpf(0.14f, 0.01f, alt) : 0.04f;
    const float bg_b = (g_sky_preset == 1) ? lerpf(0.28f, 0.04f, alt) : 0.10f;
    glClearColor(bg_r, bg_g, bg_b, 1.0f);
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);

    glMatrixMode(GL_PROJECTION);
    glLoadIdentity();
    gluPerspective(g_cam_mode == 3 ? 42.0 : 58.0,
                   static_cast<double>(g_win_w) / static_cast<double>(g_win_h), 0.15, 360.0);
    glMatrixMode(GL_MODELVIEW);
    glLoadIdentity();

    // Camera modes: Chase, Orbit, Cinematic Drone, Portrait
    float cam_x = 0, cam_y = 0, cam_z = 0;
    float look_x = tx, look_y = ty, look_z = tz;
    if (g_cam_mode == 0) {
        const float target_yaw = st[3] * kDeg + 180.0f;
        float dy = target_yaw - g_cam_yaw;
        while (dy > 180.0f) dy -= 360.0f;
        while (dy < -180.0f) dy += 360.0f;
        g_cam_yaw += dy * 0.04f;
    } else if (g_cam_mode == 2) {
        g_cam_yaw = t * 14.0f;
        g_cam_pitch = 18.0f + std::sin(t * 0.5f) * 8.0f;
    }
    if (g_cam_mode == 3) {
        const float f_rad = st[3];
        cam_x = tx + std::sin(f_rad) * 2.15f;
        cam_y = ty + 0.42f;
        cam_z = tz + std::cos(f_rad) * 2.15f;
        look_y = ty + 0.34f;
    } else {
        const float cy_rad = g_cam_yaw * (kPi / 180.0f);
        const float cp_rad = g_cam_pitch * (kPi / 180.0f);
        const float dist = (g_cam_mode == 2) ? 11.5f : g_cam_dist;
        cam_x = tx + dist * std::cos(cp_rad) * std::sin(cy_rad);
        cam_y = ty + dist * std::sin(cp_rad) + 0.6f;
        cam_z = tz + dist * std::cos(cp_rad) * std::cos(cy_rad);
        const float min_y = oryon_world_terrain_height(cam_x, cam_z) + 0.9f;
        if (cam_y < min_y) cam_y = min_y;
    }
    gluLookAt(cam_x, cam_y, cam_z, look_x, look_y, look_z, 0, 1, 0);

    const float l0[4] = {0.45f, 0.85f, 0.50f, 0.0f};
    const float l1[4] = {-0.60f, 0.25f, -0.55f, 0.0f};
    const float l2[4] = {tx + 2.5f, ty + 2.5f, tz + 3.5f, 1.0f};
    glLightfv(GL_LIGHT0, GL_POSITION, l0);
    glLightfv(GL_LIGHT1, GL_POSITION, l1);
    glLightfv(GL_LIGHT2, GL_POSITION, l2);

    draw_sky_and_aurora(t, alt, tx, tz, g_sky_preset);

    if (alt < 0.85f && g_sky_preset != 2) {
        glEnable(GL_FOG);
        const float fog_col[4] = {bg_r, bg_g, bg_b, 1.0f};
        glFogfv(GL_FOG_COLOR, fog_col);
        glFogi(GL_FOG_MODE, GL_EXP2);
        glFogf(GL_FOG_DENSITY, lerpf(0.0095f, 0.001f, alt));
    } else {
        glDisable(GL_FOG);
    }

    glCallList(g_terrain_list);
    for (const auto& tr : g_trees) draw_pine_tree(tr, t);
    for (const auto& ln : g_lanterns) draw_lantern(ln, t);
    for (int p = 0; p < kPortalCount; ++p) {
        const float dx = tx - kPortals[p].x, dz = tz - kPortals[p].z;
        draw_portal_cottage(kPortals[p], t, dx * dx + dz * dz < 16.0f);
    }

    // Orbiting asteroids
    for (const auto& ast : g_asteroids) {
        const float a = ast.angle + t * ast.speed;
        glPushMatrix();
        glTranslatef(std::cos(a) * ast.dist, ast.y, std::sin(a) * ast.dist);
        glRotatef(t * 28.0f + ast.angle * 50.0f, 1, 1, 0);
        glColor3f(0.45f, 0.50f, 0.60f);
        draw_sphere_tex(ast.radius, g_tex_stone, 8, 6);
        glPopMatrix();
    }

    draw_raccoon(st, rig, audio_lvl, speaking, user_sp, thinking, g_flip_angle);

    // Chimney smoke & jetpack trail & snow particles
    glDisable(GL_LIGHTING);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    for (const auto& s : g_smoke) {
        const float k = s.age / s.life;
        glColor4f(0.76f, 0.82f, 0.92f, (1.0f - k) * 0.24f);
        glPushMatrix();
        glTranslatef(s.x, s.y, s.z);
        draw_sphere_tex(0.18f + k * 0.55f, 0, 8, 6);
        glPopMatrix();
    }

    if (g_trail.size() > 1) {
        glBlendFunc(GL_SRC_ALPHA, GL_ONE);
        glLineWidth(5.5f);
        glBegin(GL_LINE_STRIP);
        for (const auto& tp : g_trail) {
            glColor4f(0.18f, 0.88f, 1.0f, tp.alpha * 0.72f);
            glVertex3f(tp.x, tp.y, tp.z);
        }
        glEnd();
    }

    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    const int n_snow = oryon_world_get_snow(g_snow_buf, kSnowMax);
    glPointSize(2.6f);
    glColor4f(0.88f, 0.95f, 1.0f, clampf(0.84f - alt * 0.55f, 0.14f, 0.84f));
    glBegin(GL_POINTS);
    for (int i = 0; i < n_snow; ++i) {
        glVertex3f(g_snow_buf[i * 4 + 0], g_snow_buf[i * 4 + 1], g_snow_buf[i * 4 + 2]);
    }
    glEnd();
    glDisable(GL_BLEND);
    glEnable(GL_LIGHTING);

    draw_hud_overlay(g_win_w, g_win_h, fps, st, vel, g_cam_mode, g_sky_preset, g_auto_patrol,
                     g_voice.online.load(), speaking, user_sp, thinking);

    SwapBuffers(g_hdc);
}

} // namespace

int WINAPI WinMain(HINSTANCE hInst, HINSTANCE, LPSTR, int) {
    SetProcessDPIAware();
    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);

    WNDCLASSA wc{};
    wc.style = CS_OWNDC;
    wc.lpfnWndProc = wnd_proc;
    wc.hInstance = hInst;
    wc.hCursor = LoadCursorA(nullptr, IDC_ARROW);
    wc.lpszClassName = "ORYON_Robotics_3D_v2";
    if (!RegisterClassA(&wc)) return 1;

    g_hwnd = CreateWindowExA(0, wc.lpszClassName, "ORYON 3D Robotics v2 (Native C++ OpenGL)",
                             WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                             CW_USEDEFAULT, CW_USEDEFAULT, g_win_w, g_win_h,
                             nullptr, nullptr, hInst, nullptr);
    if (!g_hwnd) return 1;

    oryon_world_init(kSnowMax);
    if (!init_gl(g_hwnd)) return 2;

    std::thread voice_t(voice_poll_thread);

    LARGE_INTEGER freq, prev, now;
    QueryPerformanceFrequency(&freq);
    QueryPerformanceCounter(&prev);

    int frames = 0;
    float fps_acc = 0.0f, last_fps = 60.0f;

    while (g_running) {
        MSG msg;
        while (PeekMessageA(&msg, nullptr, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) g_running = false;
            TranslateMessage(&msg);
            DispatchMessageA(&msg);
        }
        if (!g_running) break;

        QueryPerformanceCounter(&now);
        float dt = static_cast<float>(now.QuadPart - prev.QuadPart) / static_cast<float>(freq.QuadPart);
        prev = now;
        if (dt <= 0.0f) dt = 0.016f;
        if (dt > 0.05f) dt = 0.05f;

        if (g_flip_active) {
            g_flip_angle += dt * 720.0f;
            if (g_flip_angle >= 360.0f) { g_flip_angle = 0.0f; g_flip_active = false; }
        }

        float fwd = 0.0f, strafe = 0.0f;
        if (g_keys['W'] || g_keys[VK_UP])    fwd += 1.0f;
        if (g_keys['S'] || g_keys[VK_DOWN])  fwd -= 1.0f;
        if (g_keys['D'] || g_keys[VK_RIGHT]) strafe += 1.0f;
        if (g_keys['A'] || g_keys[VK_LEFT])  strafe -= 1.0f;
        const bool sprint = g_keys[VK_SHIFT] || g_keys[VK_LSHIFT];
        const float jump = g_keys[VK_SPACE] ? 1.0f : 0.0f;
        const float thrust = g_keys['F'] ? 1.0f : 0.0f;
        const float wave = g_keys['H'] ? 1.0f : 0.0f;

        if (std::fabs(fwd) > 0.01f || std::fabs(strafe) > 0.01f || jump > 0.5f || thrust > 0.1f || wave > 0.1f) {
            g_auto_patrol = false;
            g_force_space = false;
            const float cy_rad = g_cam_yaw * (kPi / 180.0f);
            const float fx = -std::sin(cy_rad), fz = -std::cos(cy_rad);
            const float rx = std::cos(cy_rad),  rz = -std::sin(cy_rad);
            float mx = fx * fwd + rx * strafe;
            float mz = fz * fwd + rz * strafe;
            const float mlen = std::sqrt(mx * mx + mz * mz);
            const float spd_scale = sprint ? 1.0f : 0.64f;
            if (mlen > 0.01f) { mx = (mx / mlen) * spd_scale; mz = (mz / mlen) * spd_scale; }
            oryon_world_apply_action(mx, mz, jump, thrust, 0.0f, 0.0f, wave);
        } else if (g_auto_patrol) {
            float st_now[14], vel_now[3];
            oryon_world_get_state(st_now);
            oryon_world_get_vel(vel_now);
            const auto& tgt = kPortals[g_patrol_idx];
            const float dx = tgt.x - st_now[0], dz = tgt.z - st_now[2];
            const float dist = std::sqrt(dx * dx + dz * dz);
            if (dist < 2.2f) {
                g_patrol_timer += dt;
                oryon_world_apply_action(0.0f, 0.0f, 0.0f, 0.0f, 0.0f, -0.05f, 1.0f);
                if (g_patrol_timer > 1.8f) {
                    g_patrol_idx = (g_patrol_idx + 1) % kPortalCount;
                    g_patrol_timer = 0.0f;
                }
            } else {
                const float mx = clampf((dx / dist) * 0.94f - vel_now[0] * 0.06f, -1.0f, 1.0f);
                const float mz = clampf((dz / dist) * 0.94f - vel_now[2] * 0.06f, -1.0f, 1.0f);
                oryon_world_apply_action(mx, mz, 0.0f, 0.0f, 0.0f, -0.08f, 0.0f);
            }
        } else if (!g_force_space) {
            oryon_world_apply_action(0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f);
        }

        const bool v_on = g_voice.online.load();
        const float audio_lvl = v_on ? g_voice.audio_level.load() : 0.0f;
        const bool speaking = v_on && (g_voice.speaking.load() != 0);
        const bool user_sp = v_on && (g_voice.user_speaking.load() != 0);
        const bool thinking = v_on && (g_voice.thinking.load() != 0);
        oryon_world_set_attention(0.0f, 0.0f, user_sp ? 1 : 0, thinking ? 1 : 0);
        oryon_world_step(dt, audio_lvl, speaking ? 1 : 0, g_force_space ? 1.0f : 0.0f);

        float st[14], vel[3], rig[24];
        oryon_world_get_state(st);
        oryon_world_get_vel(vel);
        oryon_world_get_rig(rig);
        update_particles(dt, st, rig);
        render_frame(last_fps, st, vel, rig, audio_lvl, speaking, user_sp, thinking);

        ++frames;
        fps_acc += dt;
        if (fps_acc >= 0.45f) {
            last_fps = frames / fps_acc;
            frames = 0;
            fps_acc = 0.0f;
            char title[192];
            std::snprintf(title, sizeof(title),
                          "ORYON 3D Robotics v2 | %.0f FPS | %s | pos=(%.1f,%.1f) alt=%.1fm",
                          last_fps, v_on ? "VOICE:LINKED" : "VOICE:OFFLINE",
                          st[0], st[2], st[1] - oryon_world_terrain_height(st[0], st[2]));
            SetWindowTextA(g_hwnd, title);
        }

        Sleep(1);
    }

    g_voice.stop.store(true);
    if (voice_t.joinable()) voice_t.join();
    if (g_quad) gluDeleteQuadric(g_quad);
    if (g_terrain_list) glDeleteLists(g_terrain_list, 1);
    if (g_font_base) glDeleteLists(g_font_base, 128);
    if (g_hrc) { wglMakeCurrent(nullptr, nullptr); wglDeleteContext(g_hrc); }
    if (g_hdc) ReleaseDC(g_hwnd, g_hdc);
    if (g_gdiplus_token) Gdiplus::GdiplusShutdown(g_gdiplus_token);
    CoUninitialize();
    return 0;
}
