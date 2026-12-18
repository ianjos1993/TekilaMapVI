// Tekila Map - instalador.
//
// Instala o plugin e as imagens do mapa na pasta mods\shvi\plugins do VODKA,
// confere os requisitos e explica o uso. "/uninstall" remove o que foi instalado.
// Os arquivos vão embutidos neste .exe (recurso "payload.zip").

#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <shlobj.h>
#include <shobjidl.h>
#include <shellapi.h>
#include <tlhelp32.h>

#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

#include "version.h"

namespace fs = std::filesystem;

namespace {

const wchar_t* kTitle = L"Tekila Map " TEKILA_VERSION_W;
const wchar_t* kUninstallKey = L"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\TekilaMap";
const wchar_t* kAppKey = L"Software\\TekilaMap";
constexpr int kPayloadId = 101;

// ---------------------------------------------------------------------------
// Dialogs

struct Button { int id; const wchar_t* text; };

int dialog(const wchar_t* main, const wchar_t* content, std::initializer_list<Button> buttons,
           PCWSTR icon = TD_INFORMATION_ICON, const wchar_t* footer = nullptr, const wchar_t* expanded = nullptr) {
    std::vector<TASKDIALOG_BUTTON> list;
    for (const auto& b : buttons) list.push_back({b.id, b.text});
    TASKDIALOGCONFIG cfg{};
    cfg.cbSize = sizeof(cfg);
    cfg.dwFlags = TDF_ALLOW_DIALOG_CANCELLATION | TDF_POSITION_RELATIVE_TO_WINDOW | TDF_SIZE_TO_CONTENT |
                  (list.size() > 1 ? TDF_USE_COMMAND_LINKS : 0);
    cfg.pszWindowTitle = kTitle;
    cfg.pszMainIcon = icon;
    cfg.pszMainInstruction = main;
    cfg.pszContent = content;
    cfg.pszFooter = footer;
    cfg.pszExpandedInformation = expanded;
    cfg.pszExpandedControlText = L"Créditos e licenças";
    cfg.cButtons = static_cast<UINT>(list.size());
    cfg.pButtons = list.data();
    cfg.nDefaultButton = list.empty() ? 0 : list.front().nButtonID;
    int pressed = 0;
    if (FAILED(TaskDialogIndirect(&cfg, &pressed, nullptr, nullptr))) return IDCANCEL;
    return pressed;
}

void error(const std::wstring& main, const std::wstring& content) {
    dialog(main.c_str(), content.c_str(), {{IDOK, L"Fechar"}}, TD_ERROR_ICON);
}

// ---------------------------------------------------------------------------
// Helpers

std::wstring self_path() {
    wchar_t path[MAX_PATH]{};
    GetModuleFileNameW(nullptr, path, MAX_PATH);
    return path;
}

bool path_exists(const fs::path& p) {
    std::error_code ec;
    return fs::exists(p, ec);
}

std::wstring reg_read(HKEY root, const wchar_t* key, const wchar_t* name) {
    wchar_t buf[1024]{};
    DWORD size = sizeof(buf);
    if (RegGetValueW(root, key, name, RRF_RT_REG_SZ, nullptr, buf, &size) != ERROR_SUCCESS) return {};
    return buf;
}

void reg_write(HKEY key, const wchar_t* name, const std::wstring& value) {
    RegSetValueExW(key, name, 0, REG_SZ, reinterpret_cast<const BYTE*>(value.c_str()),
                   static_cast<DWORD>((value.size() + 1) * sizeof(wchar_t)));
}

void reg_write(HKEY key, const wchar_t* name, DWORD value) {
    RegSetValueExW(key, name, 0, REG_DWORD, reinterpret_cast<const BYTE*>(&value), sizeof(value));
}

// The game or the VODKA launcher still running keeps the plugin file locked.
bool game_running() {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return false;
    PROCESSENTRY32W e{};
    e.dwSize = sizeof(e);
    bool found = false;
    for (BOOL ok = Process32FirstW(snap, &e); ok; ok = Process32NextW(snap, &e)) {
        const std::wstring name = e.szExeFile;
        if (_wcsicmp(name.c_str(), L"vodka.exe") == 0 || _wcsicmp(name.c_str(), L"game_scarlett_master.exe") == 0) {
            found = true;
            break;
        }
    }
    CloseHandle(snap);
    return found;
}

bool wait_game_closed() {
    while (game_running()) {
        const int r = dialog(L"Feche o jogo antes de continuar",
                             L"O GTA VI (VODKA) está aberto e impede a troca dos arquivos do mod.\n"
                             L"Feche o jogo e clique em \"Tentar de novo\".",
                             {{IDRETRY, L"Tentar de novo"}, {IDCANCEL, L"Cancelar"}}, TD_WARNING_ICON);
        if (r != IDRETRY) return false;
    }
    return true;
}

bool is_vodka_dir(const fs::path& dir) { return path_exists(dir / L"vodka.exe") || path_exists(dir / L"mods" / L"shvi"); }

fs::path find_vodka() {
    const std::wstring saved = reg_read(HKEY_CURRENT_USER, kAppKey, L"VodkaDir");
    if (!saved.empty() && is_vodka_dir(saved)) return saved;
    const wchar_t* patterns[] = {L"GTA VI\\VODKA", L"Games\\GTA VI\\VODKA", L"Jogos\\GTA VI\\VODKA", L"GTA 6\\VODKA",
                                 L"GTAVI\\VODKA", L"VODKA", L"Games\\VODKA"};
    const DWORD drives = GetLogicalDrives();
    for (wchar_t letter = L'C'; letter <= L'Z'; ++letter) {
        if (!(drives & (1u << (letter - L'A')))) continue;
        const std::wstring root = std::wstring(1, letter) + L":\\";
        if (GetDriveTypeW(root.c_str()) != DRIVE_FIXED) continue;
        for (const auto* p : patterns) {
            const fs::path dir = fs::path(root) / p;
            if (path_exists(dir / L"vodka.exe")) return dir;
        }
    }
    return {};
}

fs::path pick_folder() {
    fs::path result;
    IFileOpenDialog* dlg = nullptr;
    if (FAILED(CoCreateInstance(CLSID_FileOpenDialog, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&dlg)))) return result;
    DWORD options = 0;
    dlg->GetOptions(&options);
    dlg->SetOptions(options | FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM);
    dlg->SetTitle(L"Selecione a pasta do VODKA (onde fica o vodka.exe)");
    if (SUCCEEDED(dlg->Show(nullptr))) {
        IShellItem* item = nullptr;
        if (SUCCEEDED(dlg->GetResult(&item))) {
            PWSTR path = nullptr;
            if (SUCCEEDED(item->GetDisplayName(SIGDN_FILESYSPATH, &path))) {
                result = path;
                CoTaskMemFree(path);
            }
            item->Release();
        }
    }
    dlg->Release();
    return result;
}

bool run_hidden(const std::wstring& command) {
    STARTUPINFOW si{};
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi{};
    std::wstring cmd = command;
    if (!CreateProcessW(nullptr, cmd.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi))
        return false;
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return code == 0;
}

bool write_payload(const fs::path& zip) {
    HRSRC res = FindResourceW(nullptr, MAKEINTRESOURCEW(kPayloadId), RT_RCDATA);
    if (!res) return false;
    HGLOBAL handle = LoadResource(nullptr, res);
    const void* data = handle ? LockResource(handle) : nullptr;
    const DWORD size = SizeofResource(nullptr, res);
    if (!data || !size) return false;
    std::ofstream out(zip, std::ios::binary | std::ios::trunc);
    out.write(static_cast<const char*>(data), size);
    return static_cast<bool>(out);
}

// The uninstaller is a copy of this .exe: without the payload, which (with the location photos) would
// otherwise take the same space again.
void strip_payload(const fs::path& exe) {
    WORD lang = 0;
    EnumResourceLanguagesW(
        nullptr, RT_RCDATA, MAKEINTRESOURCEW(kPayloadId),
        [](HMODULE, LPCWSTR, LPCWSTR, WORD l, LONG_PTR p) -> BOOL { *reinterpret_cast<WORD*>(p) = l; return FALSE; },
        reinterpret_cast<LONG_PTR>(&lang));
    HANDLE h = BeginUpdateResourceW(exe.c_str(), FALSE);
    if (!h) return;
    const BOOL ok = UpdateResourceW(h, RT_RCDATA, MAKEINTRESOURCEW(kPayloadId), lang, nullptr, 0);
    EndUpdateResourceW(h, !ok);
}

// Windows 10+ ships tar.exe, which reads zip files; PowerShell is the fallback.
bool extract(const fs::path& zip, const fs::path& dest) {
    wchar_t sys[MAX_PATH]{};
    GetSystemDirectoryW(sys, MAX_PATH);
    const fs::path tar = fs::path(sys) / L"tar.exe";
    if (path_exists(tar) && run_hidden(L"\"" + tar.wstring() + L"\" -xf \"" + zip.wstring() + L"\" -C \"" + dest.wstring() + L"\""))
        return true;
    return run_hidden(L"powershell -NoProfile -ExecutionPolicy Bypass -Command \"Expand-Archive -LiteralPath '" +
                      zip.wstring() + L"' -DestinationPath '" + dest.wstring() + L"' -Force\"");
}

std::uintmax_t folder_size_kb(const fs::path& dir) {
    std::uintmax_t total = 0;
    std::error_code ec;
    for (const auto& e : fs::recursive_directory_iterator(dir, ec))
        if (e.is_regular_file(ec)) total += e.file_size(ec);
    return total / 1024;
}

// ---------------------------------------------------------------------------
// Install

const wchar_t* kCredits =
    L"Mapa base, pinos e pontos: Open GTA 6 Map (fbritoferreira/gta6), CC BY 4.0.\n"
    L"Nomes de regiões e bairros: gtadb.org and all contributors, CC BY 4.0.\n"
    L"Ícones de categoria: Lucide (ISC).\n"
    L"Chaves dos coletáveis: NotHGM/gta6-hash-database (MIT). Posições verificadas: GTAVIMap por jeanropke.\n"
    L"Fotos dos locais: Open GTA 6 Map, GTAVIMap (jeanropke) e GTADB.ORG and contributors (CC BY 4.0); "
    L"imagens do jogo © Rockstar Games.\n"
    L"Projeto de fã, não afiliado à Rockstar Games ou Take-Two. Os textos das licenças ficam na pasta LICENSES do mod.";

int install() {
    const int start = dialog(
        L"Mapa completo de Leonida dentro do GTA VI",
        L"O Tekila Map abre com a tecla Home um mapa em tela cheia com mais de 8.800 pontos em 55 categorias: colecionáveis, "
        L"atividades, crime e locais, com nomes de regiões e bairros, busca, GPS e controle do que você já coletou, "
        L"lido do próprio jogo (inclusive o que você coletou antes de instalar).\n\n"
        L"Requisitos: GTA VI com o VODKA e o ScriptHook VI instalados. Use só no modo história.\n\n"
        L"Nada no jogo, nos seus saves ou nos outros mods é alterado.",
        {{IDOK, L"Instalar\nEscolher a pasta do VODKA e instalar o mod"}, {IDCANCEL, L"Cancelar"}},
        TD_INFORMATION_ICON, L"Depois de instalar, abra o jogo e aperte Home.", kCredits);
    if (start != IDOK) return 1;

    // 1. Folder
    fs::path vodka = find_vodka();
    if (!vodka.empty()) {
        const std::wstring msg = L"Encontrei o VODKA em:\n" + vodka.wstring();
        const int r = dialog(L"Pasta do jogo", msg.c_str(),
                             {{IDYES, L"Usar esta pasta"}, {IDNO, L"Escolher outra pasta"}, {IDCANCEL, L"Cancelar"}});
        if (r == IDCANCEL) return 1;
        if (r == IDNO) vodka.clear();
    }
    while (vodka.empty() || !is_vodka_dir(vodka)) {
        if (!vodka.empty()) {
            const std::wstring msg = L"A pasta escolhida não tem o vodka.exe nem a pasta mods\\shvi:\n" + vodka.wstring() +
                                     L"\n\nEscolha a pasta onde fica o vodka.exe.";
            const int r = dialog(L"Essa não parece ser a pasta do VODKA", msg.c_str(),
                                 {{IDRETRY, L"Escolher de novo"}, {IDCANCEL, L"Cancelar"}}, TD_WARNING_ICON);
            if (r != IDRETRY) return 1;
        }
        vodka = pick_folder();
        if (vodka.empty()) return 1;
    }

    // 2. Requirements
    const fs::path mods = vodka / L"mods";
    const bool scriptHook = path_exists(mods / L"ScriptHookVI.dll") || path_exists(mods / L"shvi");
    if (!scriptHook) {
        const int r = dialog(
            L"ScriptHook VI não encontrado",
            L"O Tekila Map roda dentro do ScriptHook VI, que fica na pasta mods do VODKA (arquivo ScriptHookVI.dll).\n\n"
            L"Instale o ScriptHook VI primeiro e rode este instalador de novo. Se você já tem e ele está em outro lugar, "
            L"pode continuar mesmo assim.",
            {{IDCANCEL, L"Cancelar e instalar o ScriptHook VI primeiro"}, {IDCONTINUE, L"Continuar mesmo assim"}},
            TD_WARNING_ICON);
        if (r != IDCONTINUE) return 1;
    }
    if (!wait_game_closed()) return 1;

    // 3. Files
    const fs::path plugins = mods / L"shvi" / L"plugins";
    std::error_code ec;
    fs::create_directories(plugins, ec);
    const fs::path asi = plugins / L"tekila_map.asi";
    if (path_exists(asi)) fs::copy_file(asi, plugins / L"tekila_map.asi.bak", fs::copy_options::overwrite_existing, ec);

    wchar_t tmp[MAX_PATH]{};
    GetTempPathW(MAX_PATH, tmp);
    const fs::path zip = fs::path(tmp) / L"tekilamap-payload.zip";
    if (!write_payload(zip)) { error(L"Falha ao preparar os arquivos", L"O instalador parece estar corrompido. Baixe de novo."); return 2; }
    const bool ok = extract(zip, plugins);
    fs::remove(zip, ec);
    if (!ok || !path_exists(asi)) {
        error(L"Falha ao copiar os arquivos",
              L"Não foi possível escrever em:\n" + plugins.wstring() +
                  L"\n\nConfira se o jogo está fechado e se a pasta não está protegida (tente executar como administrador).");
        return 2;
    }

    // 4. Uninstaller + "Apps" entry (current user, no admin needed)
    const fs::path appDir = plugins / L"TekilaMap";
    const fs::path uninstaller = appDir / L"Desinstalar-TekilaMap.exe";
    fs::copy_file(self_path(), uninstaller, fs::copy_options::overwrite_existing, ec);
    if (!ec) strip_payload(uninstaller);
    HKEY key = nullptr;
    if (RegCreateKeyExW(HKEY_CURRENT_USER, kUninstallKey, 0, nullptr, 0, KEY_WRITE, nullptr, &key, nullptr) == ERROR_SUCCESS) {
        reg_write(key, L"DisplayName", L"Tekila Map");
        reg_write(key, L"DisplayVersion", TEKILA_VERSION_W);
        reg_write(key, L"Publisher", L"Andyz0x");
        reg_write(key, L"InstallLocation", plugins.wstring());
        reg_write(key, L"DisplayIcon", uninstaller.wstring());
        reg_write(key, L"UninstallString", L"\"" + uninstaller.wstring() + L"\" /uninstall");
        reg_write(key, L"NoModify", 1u);
        reg_write(key, L"NoRepair", 1u);
        reg_write(key, L"EstimatedSize", static_cast<DWORD>(folder_size_kb(appDir) + 1100));
        RegCloseKey(key);
    }
    if (RegCreateKeyExW(HKEY_CURRENT_USER, kAppKey, 0, nullptr, 0, KEY_WRITE, nullptr, &key, nullptr) == ERROR_SUCCESS) {
        reg_write(key, L"VodkaDir", vodka.wstring());
        RegCloseKey(key);
    }

    // 5. Guide
    const int r = dialog(
        L"Tekila Map instalado!",
        L"Abra o jogo, carregue o modo história e aperte Home.\n\n"
        L"• Arrastar move o mapa; a roda do mouse dá zoom\n"
        L"• Clique num ícone para ver a ficha (Coletei, Marcar no jogo, GPS)\n"
        L"• Botão direito num ícone marca no mapa do jogo; num lugar vazio põe o GPS ali\n"
        L"• Digite para buscar; Esc fecha a ficha e depois o mapa\n"
        L"• Na barra lateral liga e desliga cada categoria\n\n"
        L"Seu progresso fica em mods\\shvi\\TekilaMap e pode ser exportado e importado pelo próprio mapa.",
        {{100, L"Abrir o guia completo"}, {IDOK, L"Concluir"}}, TD_INFORMATION_ICON,
        L"Para remover: Configurações > Aplicativos > Tekila Map.");
    if (r == 100) ShellExecuteW(nullptr, L"open", (appDir / L"LEIA-ME.txt").c_str(), nullptr, nullptr, SW_SHOWNORMAL);
    return 0;
}

// ---------------------------------------------------------------------------
// Uninstall

int uninstall() {
    fs::path plugins = reg_read(HKEY_CURRENT_USER, kUninstallKey, L"InstallLocation");
    if (plugins.empty()) plugins = fs::path(self_path()).parent_path().parent_path();
    const int start = dialog(L"Remover o Tekila Map?", (L"O mod será removido de:\n" + plugins.wstring()).c_str(),
                             {{IDYES, L"Remover"}, {IDCANCEL, L"Cancelar"}}, TD_WARNING_ICON);
    if (start != IDYES) return 1;
    if (!wait_game_closed()) return 1;

    std::error_code ec;
    fs::remove(plugins / L"tekila_map.asi", ec);
    fs::remove(plugins / L"tekila_map.asi.bak", ec);
    const fs::path progress = plugins.parent_path() / L"TekilaMap";
    if (path_exists(progress)) {
        const int r = dialog(L"Apagar também o seu progresso?",
                             (L"Coletados, marcas e configurações ficam em:\n" + progress.wstring()).c_str(),
                             {{IDNO, L"Manter o progresso\nÚtil se for instalar de novo depois"},
                              {IDYES, L"Apagar o progresso"}});
        if (r == IDYES) fs::remove_all(progress, ec);
    }
    RegDeleteTreeW(HKEY_CURRENT_USER, kUninstallKey);

    dialog(L"Tekila Map removido.", L"Obrigado por usar o Tekila Map!", {{IDOK, L"Fechar"}});
    // This .exe lives in the folder being removed: a hidden cmd finishes the cleanup after it exits.
    const fs::path appDir = plugins / L"TekilaMap";
    std::wstring cmdline = L"cmd /c ping 127.0.0.1 -n 3 >nul & rmdir /s /q \"" + appDir.wstring() + L"\"";
    STARTUPINFOW si{};
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi{};
    if (CreateProcessW(nullptr, cmdline.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi)) {
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
    }
    return 0;
}

} // namespace

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR cmd, int) {
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    INITCOMMONCONTROLSEX icc{sizeof(icc), ICC_STANDARD_CLASSES};
    InitCommonControlsEx(&icc);
    const std::wstring args = cmd ? cmd : L"";
    const int code = args.find(L"/uninstall") != std::wstring::npos ? uninstall() : install();
    CoUninitialize();
    return code;
}
