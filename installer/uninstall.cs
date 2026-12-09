// 掌上系统 卸载程序：删掉安装目录、快捷方式和注册表里的卸载登记。
// 用法：卸载.exe [/S]   （/S = 静默，不弹确认框）
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;

static class Program
{
#if EN_BUILD
    internal const bool English = true;
    const string APP_NAME = "Palm System";
    const string UNINSTALL_KEY =
        "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\Palm System";
#else
    internal const bool English = false;
    const string APP_NAME = "掌上系统";
    const string UNINSTALL_KEY =
        "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\掌上系统";
#endif

    internal static string L(string zh, string en)
    {
        return English ? en : zh;
    }

    [STAThread]
    static void Main(string[] args)
    {
        bool silent = false;
        foreach (string a in args)
            if (a.ToLowerInvariant() == "/s" || a.ToLowerInvariant() == "-s")
                silent = true;

        string dir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
        if (dir == null) dir = ".";

        if (!silent)
        {
            DialogResult r = MessageBox.Show(
                L("确定卸载「", "Uninstall «") + APP_NAME + L("」吗？", "»?") +
                "\n\n" + dir + "\n\n" +
                L("（data 目录里的你的任务/便条也会一起删掉）",
                  "(your tasks and notes in data\\ will be deleted too)"),
                L("卸载 ", "Uninstall ") + APP_NAME, MessageBoxButtons.OKCancel,
                MessageBoxIcon.Question);
            if (r != DialogResult.OK) return;
        }

        try
        {
            using (RegistryKey k = Registry.CurrentUser.OpenSubKey(
                UNINSTALL_KEY, true))
            {
                if (k != null) Registry.CurrentUser.DeleteSubKeyTree(
                    UNINSTALL_KEY, false);
            }
        }
        catch { }

        RemoveShortcut(Path.Combine(Environment.GetFolderPath(
            Environment.SpecialFolder.DesktopDirectory), APP_NAME + ".lnk"));
        string startMenu = Path.Combine(Environment.GetFolderPath(
            Environment.SpecialFolder.Programs), APP_NAME);
        RemoveShortcut(Path.Combine(startMenu, APP_NAME + ".lnk"));
        RemoveShortcut(Path.Combine(startMenu,
            L("卸载 ", "Uninstall ") + APP_NAME + ".lnk"));
        try { if (Directory.Exists(startMenu)) Directory.Delete(startMenu, true); }
        catch { }

        // 自己删不掉自己所在的目录：交给 cmd 延迟一下再删
        try
        {
            ProcessStartInfo psi = new ProcessStartInfo("cmd.exe",
                "/c ping -n 3 127.0.0.1 >nul & rd /s /q \"" + dir + "\"");
            psi.CreateNoWindow = true;
            psi.UseShellExecute = false;
            Process.Start(psi);
        }
        catch { }
    }

    static void RemoveShortcut(string path)
    {
        try { if (File.Exists(path)) File.Delete(path); }
        catch { }
    }
}
