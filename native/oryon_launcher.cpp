#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <string>

static bool FileExists(const std::wstring& path) {
    DWORD attr = GetFileAttributesW(path.c_str());
    return (attr != INVALID_FILE_ATTRIBUTES && !(attr & FILE_ATTRIBUTE_DIRECTORY));
}

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int) {
    wchar_t exePath[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exePath, MAX_PATH);
    std::wstring dir(exePath);
    size_t pos = dir.find_last_of(L"\\/");
    if (pos != std::wstring::npos) dir = dir.substr(0, pos);
    // Support living inside C:\Assistant\native\ORYON_Native.exe or C:\Assistant\ORYON_Native.exe
    size_t parentPos = dir.find_last_of(L"\\/");
    std::wstring root = FileExists(dir + L"\\scripts\\run_oryon.ps1") ? dir
                      : (parentPos != std::wstring::npos ? dir.substr(0, parentPos) : L"C:\\Assistant");

    std::wstring ps1 = root + L"\\scripts\\run_oryon.ps1";
    std::wstring args = L"-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + ps1 + L"\"";

    SHELLEXECUTEINFOW sei{};
    sei.cbSize = sizeof(sei);
    sei.lpVerb = L"open";
    sei.lpFile = L"powershell.exe";
    sei.lpParameters = args.c_str();
    sei.lpDirectory = root.c_str();
    sei.nShow = SW_HIDE;
    ShellExecuteExW(&sei);
    return 0;
}
