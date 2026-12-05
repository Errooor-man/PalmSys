// 掌上系统 安装程序：单文件 EXE，双击就能装，不用解压。
// 里面用 /resource:payload.zip 把整个程序目录打进去，运行时装到
//   %LOCALAPPDATA%\掌上系统（不需要管理员权限）
// 并创建桌面 + 开始菜单快捷方式，装完直接启动。
//
// **装到同一个目录 = 升级**：程序文件直接覆盖，data\（用户进度）不会动。
// 装之前会自动把那个目录里正在运行的掌上系统关掉，否则 pythonw.exe 被占用会写不进去。
//
// 静默安装（自动化测试用）：
//   掌上系统安装程序.exe /S /DIR="D:\some\dir" /NORUN /NOSHORTCUT
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;

static class Program
{
    const string APP_NAME = "掌上系统";
    const string PAYLOAD = "payload.zip";
    //: 版本号（改版本就改这里；和 app/manager.py 的 APP_VERSION 保持一致）
    const string APP_VERSION = "0.3.3";
    const string UNINSTALL_KEY =
        "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\掌上系统";

    static string TargetDir = "";
    static bool Silent = false;
    static bool NoRun = false;
    static bool NoShortcut = false;
    internal static readonly System.Collections.Generic.List<string> Warnings =
        new System.Collections.Generic.List<string>();

    [STAThread]
    static void Main(string[] args)
    {
        foreach (string a in args)
        {
            string low = a.ToLowerInvariant();
            if (low == "/s" || low == "-s") Silent = true;
            else if (low.StartsWith("/dir=")) TargetDir = a.Substring(5).Trim('"');
            else if (low == "/norun") NoRun = true;
            else if (low == "/noshortcut") NoShortcut = true;
        }
        if (TargetDir.Length == 0)
            TargetDir = PreviousDir() ?? Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                APP_NAME);

        if (Silent)
        {
            try
            {
                Install(null);
                Environment.Exit(0);
            }
            catch (Exception ex)
            {
                Console.Error.WriteLine(ex.Message);
                Environment.Exit(1);
            }
            return;
        }
        Application.EnableVisualStyles();
        Application.Run(new InstallerForm());
    }

    /// <summary>上次装到哪了（有就默认装回同一个目录 = 升级）。</summary>
    static string PreviousDir()
    {
        try
        {
            using (RegistryKey k = Registry.CurrentUser.OpenSubKey(UNINSTALL_KEY))
            {
                if (k == null) return null;
                string dir = k.GetValue("InstallLocation") as string;
                if (!string.IsNullOrEmpty(dir) && Directory.Exists(dir))
                    return dir;
            }
        }
        catch { }
        return null;
    }

    static string PreviousVersion()
    {
        try
        {
            using (RegistryKey k = Registry.CurrentUser.OpenSubKey(UNINSTALL_KEY))
            {
                if (k == null) return "";
                return (k.GetValue("DisplayVersion") as string) ?? "";
            }
        }
        catch { return ""; }
    }

    /// <summary>把安装目录里正在运行的掌上系统关掉（不然文件被占用没法覆盖）。</summary>
    static int CloseRunning(string dir)
    {
        int closed = 0;
        foreach (string name in new string[] { "pythonw", "python" })
        {
            Process[] list;
            try { list = Process.GetProcessesByName(name); }
            catch { continue; }
            foreach (Process p in list)
            {
                try
                {
                    string path = null;
                    try { path = p.MainModule.FileName; } catch { }
                    if (path == null ||
                        !path.StartsWith(dir, StringComparison.OrdinalIgnoreCase))
                        continue;
                    p.Kill();
                    try { p.WaitForExit(5000); } catch { }
                    closed++;
                }
                catch { }
            }
        }
        return closed;
    }

    internal class InstallerForm : Form
    {
        readonly TextBox pathBox = new TextBox();
        readonly Button browse = new Button();
        readonly Button install = new Button();
        readonly Button cancel = new Button();
        readonly ProgressBar bar = new ProgressBar();
        readonly Label status = new Label();
        readonly Label note = new Label();

        public InstallerForm()
        {
            Text = APP_NAME + " 安装程序";
            ClientSize = new Size(520, 294);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            StartPosition = FormStartPosition.CenterScreen;
            MaximizeBox = false;
            MinimizeBox = false;
            BackColor = Color.FromArgb(10, 22, 38);
            ForeColor = Color.FromArgb(223, 244, 255);
            Font = new Font("Microsoft YaHei UI", 9f);

            Label title = new Label();
            title.Text = APP_NAME;
            title.Font = new Font("Microsoft YaHei UI", 18f, FontStyle.Bold);
            title.ForeColor = Color.FromArgb(53, 208, 255);
            title.AutoSize = true;
            title.Location = new Point(24, 16);
            Controls.Add(title);

            Label ver = new Label();
            ver.Text = "版本 " + APP_VERSION;
            ver.ForeColor = Color.FromArgb(120, 170, 200);
            ver.AutoSize = true;
            ver.Location = new Point(150, 32);
            Controls.Add(ver);

            Label sub = new Label();
            sub.Text = "装到下面这个目录，会在桌面创建快捷方式，装完直接启动。";
            sub.ForeColor = Color.FromArgb(160, 200, 225);
            sub.AutoSize = true;
            sub.Location = new Point(26, 58);
            Controls.Add(sub);

            // 装了旧版就提示会升级到哪里
            note.AutoSize = true;
            note.ForeColor = Color.FromArgb(247, 190, 120);
            note.Location = new Point(26, 80);
            string prevVer = PreviousVersion();
            string prevDir = PreviousDir();
            if (prevDir != null)
            {
                note.Text = prevVer.Length > 0
                    ? "检测到已安装 " + prevVer + " → 将升级到 " + APP_VERSION +
                      "（用户进度不会动）"
                    : "检测到已安装，将就地升级到 " + APP_VERSION +
                      "（用户进度不会动）";
            }
            else
            {
                note.Text = "";
            }
            Controls.Add(note);

            Label lbl = new Label();
            lbl.Text = "安装位置";
            lbl.AutoSize = true;
            lbl.Location = new Point(26, 110);
            Controls.Add(lbl);

            pathBox.Text = TargetDir;
            pathBox.Location = new Point(26, 132);
            pathBox.Width = 380;
            pathBox.BackColor = Color.FromArgb(16, 40, 64);
            pathBox.ForeColor = Color.FromArgb(223, 244, 255);
            pathBox.BorderStyle = BorderStyle.FixedSingle;
            Controls.Add(pathBox);

            browse.Text = "浏览…";
            browse.Location = new Point(414, 131);
            browse.Width = 80;
            browse.Click += delegate
            {
                using (FolderBrowserDialog dlg = new FolderBrowserDialog())
                {
                    dlg.Description = "选择安装目录";
                    if (dlg.ShowDialog() == DialogResult.OK)
                        pathBox.Text = Path.Combine(dlg.SelectedPath, APP_NAME);
                }
            };
            Controls.Add(browse);

            bar.Location = new Point(26, 174);
            bar.Width = 468;
            bar.Height = 14;
            bar.Style = ProgressBarStyle.Continuous;
            Controls.Add(bar);

            status.Text = "点「开始安装」";
            status.AutoSize = true;
            status.ForeColor = Color.FromArgb(160, 200, 225);
            status.Location = new Point(26, 194);
            Controls.Add(status);

            install.Text = "开始安装";
            install.Location = new Point(330, 236);
            install.Width = 80;
            install.Click += delegate { DoInstall(); };
            Controls.Add(install);

            cancel.Text = "取消";
            cancel.Location = new Point(416, 236);
            cancel.Width = 78;
            cancel.Click += delegate { Close(); };
            Controls.Add(cancel);
        }

        void DoInstall()
        {
            install.Enabled = false;
            browse.Enabled = false;
            pathBox.Enabled = false;
            TargetDir = pathBox.Text.Trim();
            try
            {
                Install(delegate(int pct, string text)
                {
                    if (pct >= 0)
                    {
                        bar.Value = Math.Max(0, Math.Min(100, pct));
                        status.Text = text;
                    }
                    Application.DoEvents();
                });
                status.Text = "安装完成，正在启动…";
                Application.DoEvents();
                if (!NoRun) Launch();
                if (Warnings.Count > 0)
                    MessageBox.Show("安装完成，但有几点请注意：\n\n" +
                                    string.Join("\n", Warnings.ToArray()),
                                    APP_NAME, MessageBoxButtons.OK,
                                    MessageBoxIcon.Warning);
                Close();
            }
            catch (Exception ex)
            {
                MessageBox.Show("安装失败：" + ex.Message, APP_NAME,
                                MessageBoxButtons.OK, MessageBoxIcon.Error);
                install.Enabled = true;
                browse.Enabled = true;
                pathBox.Enabled = true;
            }
        }
    }

    static void Report(Action<int, string> progress, int pct, string text)
    {
        if (progress != null) progress(pct, text);
    }

    static void Install(Action<int, string> progress)
    {
        if (TargetDir.Length == 0)
            throw new Exception("安装目录不能为空");
        Directory.CreateDirectory(TargetDir);

        Report(progress, 1, "关闭正在运行的掌上系统…");
        int closed = CloseRunning(TargetDir);
        bool upgrade = File.Exists(Path.Combine(TargetDir, "启动.exe"));

        Report(progress, 2, upgrade ? "解压文件…（升级安装）" : "解压文件…");
        string payload = Path.Combine(Path.GetTempPath(),
            "zhangshang-" + Guid.NewGuid().ToString("N") + ".zip");
        try
        {
            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream src = asm.GetManifestResourceStream(PAYLOAD))
            {
                if (src == null) throw new Exception("安装包里找不到程序文件");
                using (FileStream dst = File.Create(payload))
                {
                    byte[] buf = new byte[81920];
                    int n, total = 0;
                    long size = src.Length;
                    while ((n = src.Read(buf, 0, buf.Length)) > 0)
                    {
                        dst.Write(buf, 0, n);
                        total += n;
                        Report(progress, 2 + (int)(total * 40L / Math.Max(1L, size)),
                               "解压文件…");
                    }
                }
            }

            Report(progress, 46, "写入文件…");
            using (ZipArchive zip = ZipFile.OpenRead(payload))
            {
                int done = 0, all = Math.Max(1, zip.Entries.Count);
                foreach (ZipArchiveEntry e in zip.Entries)
                {
                    string name = e.FullName.Replace('/', Path.DirectorySeparatorChar);
                    string dest = Path.Combine(TargetDir, name);
                    if (name.EndsWith(Path.DirectorySeparatorChar.ToString()))
                    {
                        Directory.CreateDirectory(dest);
                    }
                    else
                    {
                        Directory.CreateDirectory(Path.GetDirectoryName(dest));
                        try
                        {
                            e.ExtractToFile(dest, true);
                        }
                        catch (Exception ex)
                        {
                            // 单个文件被占用（比如旧版没关干净）时不中断整个安装
                            Warnings.Add("写入 " + name + " 失败：" + ex.Message);
                        }
                    }
                    done++;
                    if (done % 40 == 0 || done == all)
                        Report(progress, 46 + (int)(done * 34L / all),
                               "写入文件… " + done + "/" + all);
                }
            }
        }
        finally
        {
            try { File.Delete(payload); } catch { }
        }

        if (!NoShortcut)
        {
            Report(progress, 84, "创建快捷方式…");
            try
            {
                string exe = Path.Combine(TargetDir, "启动.exe");
                string icon = Path.Combine(TargetDir, "assets", "icon.ico");
                CreateShortcut(Path.Combine(Environment.GetFolderPath(
                    Environment.SpecialFolder.DesktopDirectory), APP_NAME + ".lnk"),
                    exe, TargetDir, icon, APP_NAME);
                string startMenu = Path.Combine(Environment.GetFolderPath(
                    Environment.SpecialFolder.Programs), APP_NAME);
                Directory.CreateDirectory(startMenu);
                CreateShortcut(Path.Combine(startMenu, APP_NAME + ".lnk"),
                               exe, TargetDir, icon, APP_NAME);
                CreateShortcut(Path.Combine(startMenu, "卸载 " + APP_NAME + ".lnk"),
                               Path.Combine(TargetDir, "卸载.exe"), TargetDir,
                               icon, "卸载 " + APP_NAME);
            }
            catch (Exception ex) { Warnings.Add("创建快捷方式失败：" + ex.Message); }
        }

        Report(progress, 92, "登记卸载信息…");
        try
        {
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(UNINSTALL_KEY))
            {
                k.SetValue("DisplayName", APP_NAME);
                k.SetValue("DisplayIcon", Path.Combine(TargetDir, "assets", "icon.ico"));
                k.SetValue("DisplayVersion", APP_VERSION);
                k.SetValue("InstallLocation", TargetDir);
                k.SetValue("UninstallString",
                           "\"" + Path.Combine(TargetDir, "卸载.exe") + "\"");
                k.SetValue("NoModify", 1, RegistryValueKind.DWord);
                k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            }
        }
        catch (Exception ex) { Warnings.Add("登记卸载信息失败：" + ex.Message); }

        Report(progress, 100, "完成");
    }

    static void CreateShortcut(string lnk, string target, string workdir,
                               string icon, string desc)
    {
        Type shellType = Type.GetTypeFromProgID("WScript.Shell");
        object shell = Activator.CreateInstance(shellType);
        object sc = shellType.InvokeMember("CreateShortcut",
            BindingFlags.InvokeMethod, null, shell, new object[] { lnk });
        Type scType = sc.GetType();
        scType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, sc,
                            new object[] { target });
        scType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, sc,
                            new object[] { workdir });
        scType.InvokeMember("Description", BindingFlags.SetProperty, null, sc,
                            new object[] { desc });
        if (File.Exists(icon))
            scType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, sc,
                                new object[] { icon + ",0" });
        scType.InvokeMember("Save", BindingFlags.InvokeMethod, null, sc, null);
    }

    static void Launch()
    {
        try
        {
            Process.Start(new ProcessStartInfo(Path.Combine(TargetDir, "启动.exe"))
            {
                WorkingDirectory = TargetDir,
                UseShellExecute = true
            });
        }
        catch { }
    }
}
