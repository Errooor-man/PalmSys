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
    const string APP_NAME = "掌上系统";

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
                "确定卸载「" + APP_NAME + "」吗？\n\n" + dir + "\n\n" +
                "（data 目录里的你的任务/便条也会一起删掉）",
                "卸载 " + APP_NAME, MessageBoxButtons.OKCancel,
                MessageBoxIcon.Question);
            if (r != DialogResult.OK) return;
        }

        try
        {
            using (RegistryKey k = Registry.CurrentUser.OpenSubKey(
                "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\掌上系统", true))
            {
                if (k != null) Registry.CurrentUser.DeleteSubKeyTree(
                    "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\掌上系统", false);
            }
        }
        catch { }

        RemoveShortcut(Path.Combine(Environment.GetFolderPath(
            Environment.SpecialFolder.DesktopDirectory), APP_NAME + ".lnk"));
        string startMenu = Path.Combine(Environment.GetFolderPath(
            Environment.SpecialFolder.Programs), APP_NAME);
        RemoveShortcut(Path.Combine(startMenu, APP_NAME + ".lnk"));
        RemoveShortcut(Path.Combine(startMenu, "卸载 " + APP_NAME + ".lnk"));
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
