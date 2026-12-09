// 掌上系统 卸载程序：删掉安装目录、快捷方式和注册表里的卸载登记。
// 用法：卸载.exe [/S]   （/S = 静默，不弹确认框）
//
// 界面语言跟着安装目录里的 app\_build_lang.py 走（安装时选的语言），
// 并且中英文两种卸载登记 / 快捷方式都会清掉，避免升级换过语言后留下垃圾。
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text.RegularExpressions;
using System.Windows.Forms;
using Microsoft.Win32;

static class Program
{
    const string ZH_NAME = "掌上系统";
    const string EN_NAME = "Palm System";

    static string Dir = ".";

    static bool English
    {
        get
        {
            try
            {
                string p = Path.Combine(Dir, "app", "_build_lang.py");
                if (File.Exists(p))
                    return Regex.IsMatch(File.ReadAllText(p),
                                         "DEFAULT_LANG\\s*=\\s*\"en\"");
            }
            catch { }
            return false;
        }
    }

    static string APP_NAME { get { return English ? EN_NAME : ZH_NAME; } }

    static string L(string zh, string en)
    {
        return English ? en : zh;
    }

    static string KeyFor(string name)
    {
        return "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\" + name;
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
        Dir = dir;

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

        // 两种语言的登记都清掉（换过语言的旧安装也能卸干净）
        foreach (string name in new string[] { ZH_NAME, EN_NAME })
        {
            try
            {
                string key = KeyFor(name);
                using (RegistryKey k = Registry.CurrentUser.OpenSubKey(key, true))
                {
                    if (k != null)
                        Registry.CurrentUser.DeleteSubKeyTree(key, false);
                }
            }
            catch { }
        }

        RemoveShortcut(Path.Combine(Environment.GetFolderPath(
            Environment.SpecialFolder.DesktopDirectory), APP_NAME + ".lnk"));
        foreach (string name in new string[] { ZH_NAME, EN_NAME })
        {
            RemoveShortcut(Path.Combine(Environment.GetFolderPath(
                Environment.SpecialFolder.DesktopDirectory), name + ".lnk"));
        }

        string startMenu = Path.Combine(Environment.GetFolderPath(
            Environment.SpecialFolder.Programs), APP_NAME);
        RemoveShortcut(Path.Combine(startMenu, APP_NAME + ".lnk"));
        RemoveShortcut(Path.Combine(startMenu,
            L("卸载 ", "Uninstall ") + APP_NAME + ".lnk"));
        try { if (Directory.Exists(startMenu)) Directory.Delete(startMenu, true); }
        catch { }
        // 另一种语言留下的开始菜单目录也顺手删掉
        foreach (string name in new string[] { ZH_NAME, EN_NAME })
        {
            try
            {
                string other = Path.Combine(Environment.GetFolderPath(
                    Environment.SpecialFolder.Programs), name);
                if (Directory.Exists(other)) Directory.Delete(other, true);
            }
            catch { }
        }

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
