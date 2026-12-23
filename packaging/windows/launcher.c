/*
 * Нативный лаунчер Anime Downloader для Windows (MinGW UCRT64).
 *
 * Компилируется в два бинарника из одного исходника:
 *   - bin/AnimeDlpDesktop.exe      (-mwindows -DANIME_DLP_GUI): без консоли, с иконкой и AppUserModelID
 *   - bin/anime-dlp-desktop-cli.exe (-mconsole): консольный режим для --self-test / --logging / отладки
 *
 * Встраивает CPython (libpython3.XX.dll) напрямую в процесс, чтобы в Диспетчере задач
 * и на панели задач Windows отображался именно AnimeDlpDesktop.exe с иконкой приложения.
 */

#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define WIN32_LEAN_AND_MEAN

#include <windows.h>
#include <shellapi.h>
#include <shobjidl.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>

#include <Python.h>

#define MAX_PATH_BUF 32768

static void show_fatal_error(const wchar_t *msg) {
#ifdef ANIME_DLP_GUI
    MessageBoxW(NULL, msg, L"Anime Downloader — Ошибка запуска", MB_OK | MB_ICONERROR);
#else
    fwprintf(stderr, L"FATAL: %ls\n", msg);
#endif
}

static void set_env_both(const wchar_t *name, const wchar_t *value) {
    SetEnvironmentVariableW(name, value);
    _wputenv_s(name, value);
}

static int file_or_dir_exists(const wchar_t *path) {
    DWORD attrs = GetFileAttributesW(path);
    return attrs != INVALID_FILE_ATTRIBUTES;
}

static int resolve_dirs(wchar_t *exe_path, wchar_t *bin_dir, wchar_t *app_dir) {
    DWORD len = GetModuleFileNameW(NULL, exe_path, MAX_PATH_BUF);
    if (len == 0 || len >= MAX_PATH_BUF) {
        return 0;
    }

    wcscpy_s(bin_dir, MAX_PATH_BUF, exe_path);
    wchar_t *last_sep = wcsrchr(bin_dir, L'\\');
    if (!last_sep) {
        last_sep = wcsrchr(bin_dir, L'/');
    }
    if (!last_sep) {
        return 0;
    }
    *last_sep = L'\0';

    wcscpy_s(app_dir, MAX_PATH_BUF, bin_dir);
    wchar_t *parent_sep = wcsrchr(app_dir, L'\\');
    if (!parent_sep) {
        parent_sep = wcsrchr(app_dir, L'/');
    }
    if (parent_sep) {
        *parent_sep = L'\0';
    }
    return 1;
}

static void setup_environment(const wchar_t *bin_dir, const wchar_t *app_dir) {
    static wchar_t buf[MAX_PATH_BUF];
    static wchar_t old_path[MAX_PATH_BUF];
    static wchar_t new_path[MAX_PATH_BUF];

    SetDllDirectoryW(bin_dir);

    /* Python isolation */
    set_env_both(L"PYTHONHOME", app_dir);
    swprintf(buf, MAX_PATH_BUF, L"%ls\\lib\\site-packages", app_dir);
    set_env_both(L"PYTHONPATH", buf);
    set_env_both(L"PYTHONNOUSERSITE", L"1");
    set_env_both(L"PYTHONDONTWRITEBYTECODE", L"1");
    set_env_both(L"PYTHONUTF8", L"1");

    /* GTK4 / GLib / GI / GSettings / Icon themes */
    swprintf(buf, MAX_PATH_BUF, L"%ls\\lib\\girepository-1.0", app_dir);
    set_env_both(L"GI_TYPELIB_PATH", buf);

    swprintf(buf, MAX_PATH_BUF, L"%ls\\share\\glib-2.0\\schemas", app_dir);
    set_env_both(L"GSETTINGS_SCHEMA_DIR", buf);

    set_env_both(L"GTK_DATA_PREFIX", app_dir);

    swprintf(buf, MAX_PATH_BUF, L"%ls\\share", app_dir);
    set_env_both(L"XDG_DATA_DIRS", buf);

    swprintf(buf, MAX_PATH_BUF, L"%ls\\lib\\gdk-pixbuf-2.0\\2.10.0\\loaders.cache", app_dir);
    if (file_or_dir_exists(buf)) {
        set_env_both(L"GDK_PIXBUF_MODULE_FILE", buf);
    }

    swprintf(buf, MAX_PATH_BUF, L"%ls\\etc\\fonts", app_dir);
    if (file_or_dir_exists(buf)) {
        set_env_both(L"FONTCONFIG_PATH", buf);
    }

    /* libmpv */
    swprintf(buf, MAX_PATH_BUF, L"%ls\\libmpv-2.dll", bin_dir);
    if (file_or_dir_exists(buf)) {
        set_env_both(L"ANIME_DLP_LIBMPV", buf);
    }

    /* CA certificates for requests / urllib3 */
    swprintf(buf, MAX_PATH_BUF, L"%ls\\lib\\site-packages\\certifi\\cacert.pem", app_dir);
    if (file_or_dir_exists(buf)) {
        set_env_both(L"SSL_CERT_FILE", buf);
        set_env_both(L"REQUESTS_CA_BUNDLE", buf);
    }

    /* Prepend bundled bin/ to PATH (for ffmpeg.exe and transitive DLLs) */
    DWORD old_len = GetEnvironmentVariableW(L"PATH", old_path, MAX_PATH_BUF);
    if (old_len > 0 && old_len < MAX_PATH_BUF) {
        swprintf(new_path, MAX_PATH_BUF, L"%ls;%ls", bin_dir, old_path);
    } else {
        wcscpy_s(new_path, MAX_PATH_BUF, bin_dir);
    }
    set_env_both(L"PATH", new_path);
}

static int run_embedded_python(int argc, wchar_t **argv) {
    static wchar_t exe_path[MAX_PATH_BUF];
    static wchar_t bin_dir[MAX_PATH_BUF];
    static wchar_t app_dir[MAX_PATH_BUF];

    if (!resolve_dirs(exe_path, bin_dir, app_dir)) {
        show_fatal_error(L"Не удалось определить каталог установки приложения.");
        return 1;
    }

    setup_environment(bin_dir, app_dir);

    PyPreConfig preconfig;
    PyPreConfig_InitPythonConfig(&preconfig);
    preconfig.utf8_mode = 1;

    PyStatus status = Py_PreInitialize(&preconfig);
    if (PyStatus_Exception(status)) {
        show_fatal_error(L"Ошибка предварительной инициализации встроенного Python.");
        return 1;
    }

    PyConfig config;
    PyConfig_InitPythonConfig(&config);
    config.parse_argv = 0;
    config.user_site_directory = 0;
    config.write_bytecode = 0;
    config.use_environment = 1;

    status = PyConfig_SetString(&config, &config.program_name, exe_path);
    if (PyStatus_Exception(status)) {
        goto fail;
    }
    status = PyConfig_SetString(&config, &config.home, app_dir);
    if (PyStatus_Exception(status)) {
        goto fail;
    }
    status = PyConfig_SetString(&config, &config.run_module, L"anime_dlp_desktop.main");
    if (PyStatus_Exception(status)) {
        goto fail;
    }
    status = PyConfig_SetArgv(&config, argc, argv);
    if (PyStatus_Exception(status)) {
        goto fail;
    }

    status = Py_InitializeFromConfig(&config);
    PyConfig_Clear(&config);
    if (PyStatus_Exception(status)) {
        goto fail_no_clear;
    }

    return Py_RunMain();

fail:
    PyConfig_Clear(&config);
fail_no_clear:
    if (PyStatus_IsExit(status)) {
        return status.exitcode;
    }
    {
        wchar_t err_buf[1024];
        if (status.err_msg) {
            swprintf(err_buf, 1024, L"Ошибка инициализации Python: %hs", status.err_msg);
        } else {
            wcscpy_s(err_buf, 1024, L"Неизвестная ошибка инициализации встроенного Python.");
        }
        show_fatal_error(err_buf);
    }
    return 1;
}

#ifdef ANIME_DLP_GUI
int WINAPI wWinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPWSTR lpCmdLine, int nCmdShow) {
    (void)hInstance;
    (void)hPrevInstance;
    (void)lpCmdLine;
    (void)nCmdShow;

    SetCurrentProcessExplicitAppUserModelID(L"io.github.alttux.AnimeDlp");

    /* Гарантируем валидные стандартные потоки в GUI-подсистеме Windows (-mwindows). */
    FILE *nul_in = NULL;
    FILE *nul_out = NULL;
    FILE *nul_err = NULL;
    _wfreopen_s(&nul_in, L"NUL", L"r", stdin);
    _wfreopen_s(&nul_out, L"NUL", L"w", stdout);
    _wfreopen_s(&nul_err, L"NUL", L"w", stderr);

    int argc = 0;
    wchar_t **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv || argc <= 0) {
        wchar_t *fallback_argv[1] = { L"AnimeDlpDesktop.exe" };
        return run_embedded_python(1, fallback_argv);
    }

    int rc = run_embedded_python(argc, argv);
    LocalFree(argv);
    return rc;
}
#else
int wmain(int argc, wchar_t **argv) {
    return run_embedded_python(argc, argv);
}
#endif
