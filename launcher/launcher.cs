// 掌上系统 的 exe 启动器：编译成无控制台的 Windows 程序，图标就是桌宠那张脸。
// csc /target:winexe /win32icon:assets\icon.ico /out:启动.exe tools\launcher.cs
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

static class Program
{
#if EN_BUILD
    const string APP_NAME = "Palm System";
    const bool English = true;
#else
    const string APP_NAME = "掌上系统";
    const bool English = false;
#endif

    static string L(string zh, string en)
    {
        return English ? en : zh;
    }

    [STAThread]
    static void Main(string[] args)
    {
        string exe = Application.ExecutablePath;
        string dir = Path.GetDirectoryName(exe);
        string name = Path.GetFileNameWithoutExtension(exe);

        bool shortcut = name.IndexOf("快捷", StringComparison.Ordinal) >= 0;
        foreach (string a in args)
        {
            if (a == "--shortcut") shortcut = true;
        }

        string runPy = Path.Combine(dir, "run.pyw");
        if (!File.Exists(runPy))
        {
            MessageBox.Show(L("找不到 run.pyw。\n请把本程序放回程序文件夹里再运行。",
                              "run.pyw not found.\nPut this launcher back into the app folder."),
                            APP_NAME, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }

        string py = Path.Combine(dir, Path.Combine("runtime", "pythonw.exe"));
        if (!File.Exists(py)) py = Path.Combine(dir, Path.Combine("runtime", "python.exe"));
        if (!File.Exists(py)) py = FindOnPath("pythonw.exe");
        if (py == null) py = FindOnPath("python.exe");
        if (py == null || !File.Exists(py))
        {
            MessageBox.Show(L("没找到 Python。\n请重新解压完整包（里面带 runtime 文件夹），\n"
                              + "或者安装 Python 3.10+ 并勾选 Add python.exe to PATH。",
                              "Python not found.\nRe-extract the full package (it ships a runtime folder),\n"
                              + "or install Python 3.10+ and tick \"Add python.exe to PATH\"."),
                            APP_NAME, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }

        string arguments = "\"" + runPy + "\"" + (shortcut ? " --shortcut" : "");
        ProcessStartInfo psi = new ProcessStartInfo(py, arguments);
        psi.WorkingDirectory = dir;
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        try
        {
            Process.Start(psi);
        }
        catch (Exception ex)
        {
            MessageBox.Show(L("启动失败：", "Failed to start: ") + ex.Message,
                            APP_NAME, MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    static string FindOnPath(string name)
    {
        string path = Environment.GetEnvironmentVariable("PATH");
        if (path == null) return null;
        string[] parts = path.Split(';');
        foreach (string part in parts)
        {
            string p = part.Trim();
            if (p.Length == 0) continue;
            try
            {
                string full = Path.Combine(p, name);
                if (File.Exists(full)) return full;
            }
            catch { }
        }
        return null;
    }
}
