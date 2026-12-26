// ORYON Phase 5 Native C++ Windows Automation Engine
// Uses Win32, Windows UI Automation (COM), and SendInput.
// Features: visible smooth cursor motion, runtime UIA element lookup (no hard-coded coords),
// Unicode typing (EN/ML/code), immediate atomic abort flag (Ctrl+Shift+X).
// Built with MinGW g++:
//   g++ -O2 -std=c++17 -shared -o oryon_automate.dll oryon_automate.cpp -lole32 -loleaut32 -luuid -luser32

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <uiautomation.h>
#include <objbase.h>
#include <atomic>
#include <cmath>
#include <cwchar>
#include <cwctype>
#include <string>
#include <vector>
#include <algorithm>

#ifdef _WIN32
#define OA_EXPORT extern "C" __declspec(dllexport)
#else
#define OA_EXPORT extern "C"
#endif

static std::atomic<bool> g_abort{false};
static wchar_t g_last_err[512] = L"";

static void set_err(const wchar_t* msg) {
    if (!msg) { g_last_err[0] = L'\0'; return; }
    wcsncpy(g_last_err, msg, 511);
    g_last_err[511] = L'\0';
}

static std::wstring to_lower(const std::wstring& s) {
    std::wstring out = s;
    for (auto& ch : out) ch = (wchar_t)std::towlower(ch);
    return out;
}

static bool contains_ci(const std::wstring& hay, const std::wstring& needle) {
    if (needle.empty()) return true;
    return to_lower(hay).find(to_lower(needle)) != std::wstring::npos;
}

struct FindWinCtx {
    std::wstring needle;
    HWND found = nullptr;
};

static BOOL CALLBACK enum_win_cb(HWND hwnd, LPARAM lp) {
    auto* ctx = reinterpret_cast<FindWinCtx*>(lp);
    if (!IsWindowVisible(hwnd)) return TRUE;
    wchar_t title[512] = {};
    int len = GetWindowTextW(hwnd, title, 511);
    if (len <= 0) return TRUE;
    std::wstring t(title, len);
    // Never steal focus from or click inside ORYON's own HUD window unless explicitly requested
    std::wstring tl = to_lower(t);
    if (tl == L"oryon" || tl.find(L"oryon core") != std::wstring::npos) {
        if (!contains_ci(ctx->needle, L"oryon")) return TRUE;
    }
    if (contains_ci(t, ctx->needle)) {
        ctx->found = hwnd;
        return FALSE;
    }
    return TRUE;
}

static HWND find_window_by_substr(const wchar_t* substr) {
    if (!substr || !*substr) return GetForegroundWindow();
    FindWinCtx ctx;
    ctx.needle = substr;
    EnumWindows(enum_win_cb, reinterpret_cast<LPARAM>(&ctx));
    return ctx.found;
}

static CONTROLTYPEID map_control_type(const wchar_t* ct) {
    if (!ct || !*ct) return 0;
    std::wstring s = to_lower(ct);
    if (s == L"button") return UIA_ButtonControlTypeId;
    if (s == L"edit" || s == L"textbox" || s == L"input") return UIA_EditControlTypeId;
    if (s == L"document") return UIA_DocumentControlTypeId;
    if (s == L"hyperlink" || s == L"link") return UIA_HyperlinkControlTypeId;
    if (s == L"menuitem" || s == L"menu") return UIA_MenuItemControlTypeId;
    if (s == L"listitem" || s == L"list") return UIA_ListItemControlTypeId;
    if (s == L"tabitem" || s == L"tab") return UIA_TabItemControlTypeId;
    if (s == L"checkbox") return UIA_CheckBoxControlTypeId;
    if (s == L"text") return UIA_TextControlTypeId;
    return 0;
}

struct ComGuard {
    bool uninit = false;
    ComGuard() {
        HRESULT hr = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
        if (SUCCEEDED(hr)) uninit = true;
    }
    ~ComGuard() {
        if (uninit) CoUninitialize();
    }
};

static IUIAutomation* create_uia() {
    IUIAutomation* uia = nullptr;
    HRESULT hr = CoCreateInstance(CLSID_CUIAutomation, nullptr, CLSCTX_INPROC_SERVER, IID_IUIAutomation, reinterpret_cast<void**>(&uia));
    if (FAILED(hr) || !uia) {
        set_err(L"Failed to initialize Windows UI Automation COM interface.");
        return nullptr;
    }
    return uia;
}

static IUIAutomationElement* find_uia_element(IUIAutomation* uia, HWND hwnd, const wchar_t* name_substr, const wchar_t* control_type) {
    IUIAutomationElement* root = nullptr;
    if (!hwnd) hwnd = GetForegroundWindow();
    if (!hwnd) { set_err(L"No target window found."); return nullptr; }
    if (FAILED(uia->ElementFromHandle(hwnd, &root)) || !root) {
        set_err(L"UI Automation could not attach to window handle.");
        return nullptr;
    }

    IUIAutomationCondition* cond = nullptr;
    CONTROLTYPEID ctid = map_control_type(control_type);
    if (ctid != 0) {
        VARIANT v;
        VariantInit(&v);
        v.vt = VT_I4;
        v.lVal = ctid;
        uia->CreatePropertyCondition(UIA_ControlTypePropertyId, v, &cond);
    } else {
        uia->CreateTrueCondition(&cond);
    }
    if (!cond) { root->Release(); set_err(L"Failed to create UIA condition."); return nullptr; }

    IUIAutomationElementArray* arr = nullptr;
    HRESULT hr = root->FindAll(TreeScope_Descendants, cond, &arr);
    cond->Release();
    root->Release();
    if (FAILED(hr) || !arr) { set_err(L"UIA FindAll failed."); return nullptr; }

    int count = 0;
    arr->get_Length(&count);
    std::wstring needle = name_substr ? name_substr : L"";
    IUIAutomationElement* match = nullptr;
    for (int i = 0; i < count; ++i) {
        if (g_abort.load()) { set_err(L"Aborted."); break; }
        IUIAutomationElement* el = nullptr;
        if (FAILED(arr->GetElement(i, &el)) || !el) continue;
        BSTR nm = nullptr;
        el->get_CurrentName(&nm);
        std::wstring ename = nm ? std::wstring(nm) : L"";
        if (nm) SysFreeString(nm);
        if (contains_ci(ename, needle)) {
            RECT r = {};
            if (SUCCEEDED(el->get_CurrentBoundingRectangle(&r)) && (r.right > r.left) && (r.bottom > r.top)) {
                match = el;
                break;
            }
            if (!match) { match = el; continue; }
        }
        el->Release();
    }
    arr->Release();
    if (!match && !g_abort.load()) set_err(L"UI element not found in target window.");
    return match;
}

static void send_abs_mouse(int x, int y, DWORD flags = 0) {
    int vx = GetSystemMetrics(SM_XVIRTUALSCREEN);
    int vy = GetSystemMetrics(SM_YVIRTUALSCREEN);
    int vw = std::max(1, GetSystemMetrics(SM_CXVIRTUALSCREEN) - 1);
    int vh = std::max(1, GetSystemMetrics(SM_CYVIRTUALSCREEN) - 1);
    LONG ax = (LONG)(((double)(x - vx) * 65535.0) / (double)vw);
    LONG ay = (LONG)(((double)(y - vy) * 65535.0) / (double)vh);
    INPUT inp = {};
    inp.type = INPUT_MOUSE;
    inp.mi.dx = ax;
    inp.mi.dy = ay;
    inp.mi.dwFlags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK | flags;
    SendInput(1, &inp, sizeof(INPUT));
}

OA_EXPORT void oa_abort() {
    g_abort.store(true);
    set_err(L"Emergency stop triggered.");
}

OA_EXPORT void oa_reset_abort() {
    g_abort.store(false);
    set_err(L"");
}

OA_EXPORT int oa_is_aborted() {
    return g_abort.load() ? 1 : 0;
}

OA_EXPORT const wchar_t* oa_get_last_error() {
    return g_last_err;
}

OA_EXPORT int oa_focus_window(const wchar_t* title_substr) {
    if (g_abort.load()) { set_err(L"Aborted."); return 0; }
    HWND hwnd = find_window_by_substr(title_substr);
    if (!hwnd) { set_err(L"Window not found."); return 0; }
    if (IsIconic(hwnd)) ShowWindow(hwnd, SW_RESTORE);
    SetForegroundWindow(hwnd);
    BringWindowToTop(hwnd);
    return 1;
}

OA_EXPORT int oa_move_mouse_smooth(int tx, int ty, int duration_ms) {
    POINT cur = {};
    GetCursorPos(&cur);
    if (duration_ms < 20) duration_ms = 20;
    const int step_ms = 10;
    int steps = std::max(2, duration_ms / step_ms);
    for (int i = 1; i <= steps; ++i) {
        if (g_abort.load()) { set_err(L"Mouse move aborted."); return 0; }
        double t = (double)i / (double)steps;
        // Cubic ease-in-out for natural visible motion
        double e = t < 0.5 ? 4.0 * t * t * t : 1.0 - std::pow(-2.0 * t + 2.0, 3.0) / 2.0;
        int nx = (int)std::llround(cur.x + (tx - cur.x) * e);
        int ny = (int)std::llround(cur.y + (ty - cur.y) * e);
        send_abs_mouse(nx, ny, 0);
        Sleep(step_ms);
    }
    return 1;
}

OA_EXPORT int oa_click_at(int tx, int ty, int right_btn, int double_click, int move_ms) {
    if (!oa_move_mouse_smooth(tx, ty, move_ms)) return 0;
    if (g_abort.load()) return 0;
    DWORD down = right_btn ? MOUSEEVENTF_RIGHTDOWN : MOUSEEVENTF_LEFTDOWN;
    DWORD up   = right_btn ? MOUSEEVENTF_RIGHTUP   : MOUSEEVENTF_LEFTUP;
    int clicks = double_click ? 2 : 1;
    for (int i = 0; i < clicks; ++i) {
        if (g_abort.load()) return 0;
        INPUT arr[2] = {};
        arr[0].type = INPUT_MOUSE; arr[0].mi.dwFlags = down;
        arr[1].type = INPUT_MOUSE; arr[1].mi.dwFlags = up;
        SendInput(2, arr, sizeof(INPUT));
        if (i + 1 < clicks) Sleep(60);
    }
    return 1;
}

OA_EXPORT int oa_type_unicode(const wchar_t* text, int delay_ms) {
    if (!text) return 0;
    if (delay_ms < 0) delay_ms = 0;
    for (size_t i = 0; text[i] != L'\0'; ++i) {
        if (g_abort.load()) { set_err(L"Typing aborted."); return 0; }
        wchar_t ch = text[i];
        if (ch == L'\r') continue;
        if (ch == L'\n') {
            INPUT arr[2] = {};
            arr[0].type = INPUT_KEYBOARD; arr[0].ki.wVk = VK_RETURN;
            arr[1].type = INPUT_KEYBOARD; arr[1].ki.wVk = VK_RETURN; arr[1].ki.dwFlags = KEYEVENTF_KEYUP;
            SendInput(2, arr, sizeof(INPUT));
        } else {
            INPUT arr[2] = {};
            arr[0].type = INPUT_KEYBOARD; arr[0].ki.wScan = ch; arr[0].ki.dwFlags = KEYEVENTF_UNICODE;
            arr[1].type = INPUT_KEYBOARD; arr[1].ki.wScan = ch; arr[1].ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP;
            SendInput(2, arr, sizeof(INPUT));
        }
        if (delay_ms > 0) Sleep(delay_ms);
    }
    return 1;
}

OA_EXPORT int oa_send_hotkey(int vk1, int vk2, int vk3) {
    if (g_abort.load()) { set_err(L"Hotkey aborted."); return 0; }
    std::vector<int> keys;
    if (vk1 > 0) keys.push_back(vk1);
    if (vk2 > 0) keys.push_back(vk2);
    if (vk3 > 0) keys.push_back(vk3);
    if (keys.empty()) return 0;
    std::vector<INPUT> seq;
    for (int vk : keys) {
        INPUT in = {}; in.type = INPUT_KEYBOARD; in.ki.wVk = (WORD)vk;
        seq.push_back(in);
    }
    for (auto it = keys.rbegin(); it != keys.rend(); ++it) {
        INPUT in = {}; in.type = INPUT_KEYBOARD; in.ki.wVk = (WORD)(*it); in.ki.dwFlags = KEYEVENTF_KEYUP;
        seq.push_back(in);
    }
    SendInput((UINT)seq.size(), seq.data(), sizeof(INPUT));
    return 1;
}

OA_EXPORT int oa_find_element_rect(const wchar_t* win_substr, const wchar_t* name_substr, const wchar_t* control_type, int* out_rect4) {
    if (!out_rect4) return 0;
    if (g_abort.load()) { set_err(L"Aborted."); return 0; }
    ComGuard com;
    IUIAutomation* uia = create_uia();
    if (!uia) return 0;
    HWND hwnd = find_window_by_substr(win_substr);
    IUIAutomationElement* el = find_uia_element(uia, hwnd, name_substr, control_type);
    int ok = 0;
    if (el) {
        RECT r = {};
        if (SUCCEEDED(el->get_CurrentBoundingRectangle(&r)) && (r.right > r.left) && (r.bottom > r.top)) {
            out_rect4[0] = r.left; out_rect4[1] = r.top; out_rect4[2] = r.right; out_rect4[3] = r.bottom;
            ok = 1;
        } else {
            set_err(L"Element found but has empty bounding rectangle.");
        }
        el->Release();
    }
    uia->Release();
    return ok;
}

OA_EXPORT int oa_click_element(const wchar_t* win_substr, const wchar_t* name_substr, const wchar_t* control_type, int move_ms) {
    if (g_abort.load()) { set_err(L"Aborted."); return 0; }
    ComGuard com;
    IUIAutomation* uia = create_uia();
    if (!uia) return 0;
    HWND hwnd = find_window_by_substr(win_substr);
    if (hwnd) {
        if (IsIconic(hwnd)) ShowWindow(hwnd, SW_RESTORE);
        SetForegroundWindow(hwnd);
        Sleep(100);
    }
    IUIAutomationElement* el = find_uia_element(uia, hwnd, name_substr, control_type);
    int ok = 0;
    if (el) {
        RECT r = {};
        if (SUCCEEDED(el->get_CurrentBoundingRectangle(&r)) && (r.right > r.left) && (r.bottom > r.top)) {
            int cx = (r.left + r.right) / 2;
            int cy = (r.top + r.bottom) / 2;
            ok = oa_click_at(cx, cy, 0, 0, move_ms);
        } else {
            IUIAutomationInvokePattern* inv = nullptr;
            if (SUCCEEDED(el->GetCurrentPatternAs(UIA_InvokePatternId, IID_IUIAutomationInvokePattern, reinterpret_cast<void**>(&inv))) && inv) {
                ok = SUCCEEDED(inv->Invoke()) ? 1 : 0;
                inv->Release();
            } else {
                set_err(L"Element has no clickable rect or Invoke pattern.");
            }
        }
        el->Release();
    }
    uia->Release();
    return ok;
}

OA_EXPORT int oa_list_elements(const wchar_t* win_substr, wchar_t* out_buf, int buf_chars) {
    if (!out_buf || buf_chars < 16) return 0;
    out_buf[0] = L'\0';
    if (g_abort.load()) { set_err(L"Aborted."); return 0; }
    ComGuard com;
    IUIAutomation* uia = create_uia();
    if (!uia) return 0;
    HWND hwnd = find_window_by_substr(win_substr);
    IUIAutomationElement* root = nullptr;
    if (!hwnd || FAILED(uia->ElementFromHandle(hwnd, &root)) || !root) {
        uia->Release();
        set_err(L"Could not inspect target window UIA tree.");
        return 0;
    }
    IUIAutomationCondition* cond = nullptr;
    uia->CreateTrueCondition(&cond);
    IUIAutomationElementArray* arr = nullptr;
    HRESULT hr = cond ? root->FindAll(TreeScope_Descendants, cond, &arr) : E_FAIL;
    if (cond) cond->Release();
    root->Release();
    int written = 0;
    if (SUCCEEDED(hr) && arr) {
        int count = 0;
        arr->get_Length(&count);
        std::wstring acc;
        for (int i = 0; i < count && i < 120; ++i) {
            if (g_abort.load()) break;
            IUIAutomationElement* el = nullptr;
            if (FAILED(arr->GetElement(i, &el)) || !el) continue;
            BSTR nm = nullptr;
            el->get_CurrentName(&nm);
            CONTROLTYPEID ct = 0;
            el->get_CurrentControlType(&ct);
            RECT r = {};
            el->get_CurrentBoundingRectangle(&r);
            if (nm && wcslen(nm) > 0 && r.right > r.left && r.bottom > r.top) {
                wchar_t line[320];
                _snwprintf(line, 319, L"%ls|%ld|%ld,%ld,%ld,%ld\n", nm, (long)ct, r.left, r.top, r.right, r.bottom);
                if ((int)(acc.size() + wcslen(line)) < buf_chars - 1) {
                    acc += line;
                    written++;
                }
            }
            if (nm) SysFreeString(nm);
            el->Release();
        }
        wcsncpy(out_buf, acc.c_str(), buf_chars - 1);
        out_buf[buf_chars - 1] = L'\0';
        arr->Release();
    }
    uia->Release();
    return written;
}
