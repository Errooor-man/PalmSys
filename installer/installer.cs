// 掌上系统 安装程序：单文件 EXE，双击就能装，不用解压。
// 里面用 /resource:payload.zip 把整个程序目录打进去，运行时装到
//   %LOCALAPPDATA%\掌上系统（中文）/ %LOCALAPPDATA%\Palm System（英文）
// 并创建桌面 + 开始菜单快捷方式，装完直接启动。
//
// 安装程序**自带中英文两套界面**：窗口右上角选语言（默认跟随系统），
// 选中的语言会写进 app\_build_lang.py，首次启动的注册界面和默认数据就用它。
//
// **装到同一个目录 = 升级**：程序文件直接覆盖，data\（用户进度）不会动。
// 装之前会自动把那个目录里正在运行的掌上系统关掉，否则 pythonw.exe 被占用会写不进去。
//
// 静默安装（自动化测试用）：
//   掌上系统安装程序.exe /S /DIR="D:\some\dir" /NORUN /NOSHORTCUT /LANG=en
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

static class Program
{
    const string PAYLOAD = "payload.zip";
    //: 版本号（改版本就改这里；和 app/manager.py 的 APP_VERSION 保持一致）
    const string APP_VERSION = "0.5.1";

    //: 安装界面 / 装完后的程序默认语言；启动时按系统语言猜一个，用户可改
    internal static bool English = System.Globalization.CultureInfo
        .CurrentUICulture.TwoLetterISOLanguageName == "zh" ? false : true;

    /// <summary>安装目录 / 快捷方式 / 卸载登记用的名字，跟着选中的语言走。</summary>
    internal static string APP_NAME
    {
        get { return English ? "Palm System" : "掌上系统"; }
    }

    internal static string UNINSTALL_KEY
    {
        get
        {
            return "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\"
                + APP_NAME;
        }
    }

    /// <summary>中英文案。</summary>
    internal static string L(string zh, string en)
    {
        return English ? en : zh;
    }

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
            else if (low.StartsWith("/lang="))
                English = a.Substring(6).Trim('"').ToLowerInvariant() != "zh";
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

    /// <summary>两种语言的卸载登记都查一下（升级时可能还是另一种语言装的）。</summary>
    static string PreviousDir()
    {
        foreach (string key in new string[] { UNINSTALL_KEY, OtherKey() })
        {
            try
            {
                using (RegistryKey k = Registry.CurrentUser.OpenSubKey(key))
                {
                    if (k == null) continue;
                    string dir = k.GetValue("InstallLocation") as string;
                    if (!string.IsNullOrEmpty(dir) && Directory.Exists(dir))
                        return dir;
                }
            }
            catch { }
        }
        return null;
    }

    static string OtherKey()
    {
        return "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\"
            + (English ? "掌上系统" : "Palm System");
    }

    static string PreviousVersion()
    {
        foreach (string key in new string[] { UNINSTALL_KEY, OtherKey() })
        {
            try
            {
                using (RegistryKey k = Registry.CurrentUser.OpenSubKey(key))
                {
                    if (k == null) continue;
                    return (k.GetValue("DisplayVersion") as string) ?? "";
                }
            }
            catch { }
        }
        return "";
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
        readonly Label sub = new Label();
        readonly Label lbl = new Label();
        readonly Label ver = new Label();
        readonly Label title = new Label();
        readonly RadioButton rbZh = new RadioButton();
        readonly RadioButton rbEn = new RadioButton();

        public InstallerForm()
        {
            ClientSize = new Size(520, 320);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            StartPosition = FormStartPosition.CenterScreen;
            MaximizeBox = false;
            MinimizeBox = false;
            BackColor = Color.FromArgb(10, 22, 38);
            ForeColor = Color.FromArgb(223, 244, 255);
            Font = new Font("Microsoft YaHei UI", 9f);

            title.Font = new Font("Microsoft YaHei UI", 18f, FontStyle.Bold);
            title.ForeColor = Color.FromArgb(53, 208, 255);
            title.AutoSize = true;
            title.Location = new Point(24, 16);
            Controls.Add(title);

            ver.ForeColor = Color.FromArgb(120, 170, 200);
            ver.AutoSize = true;
            ver.Location = new Point(190, 32);
            Controls.Add(ver);

            // 语言选择（右上角）：两枚单选，切换后整个窗口的文字立刻变
            rbZh.Text = "中文";
            rbZh.AutoSize = true;
            rbZh.Location = new Point(352, 18);
            rbZh.ForeColor = Color.FromArgb(200, 225, 240);
            rbZh.BackColor = Color.Transparent;
            rbZh.Checked = !English;
            rbZh.CheckedChanged += delegate { SwitchLanguage(false); };
            Controls.Add(rbZh);

            rbEn.Text = "English";
            rbEn.AutoSize = true;
            rbEn.Location = new Point(424, 18);
            rbEn.ForeColor = Color.FromArgb(200, 225, 240);
            rbEn.BackColor = Color.Transparent;
            rbEn.Checked = English;
            rbEn.CheckedChanged += delegate { SwitchLanguage(true); };
            Controls.Add(rbEn);

            sub.ForeColor = Color.FromArgb(160, 200, 225);
            sub.AutoSize = true;
            sub.Location = new Point(26, 58);
            Controls.Add(sub);

            // 装了旧版就提示会升级到哪里
            note.AutoSize = true;
            note.ForeColor = Color.FromArgb(247, 190, 120);
            note.Location = new Point(26, 84);
            Controls.Add(note);

            lbl.AutoSize = true;
            lbl.Location = new Point(26, 116);
            Controls.Add(lbl);

            pathBox.Location = new Point(26, 138);
            pathBox.Width = 380;
            pathBox.BackColor = Color.FromArgb(16, 40, 64);
            pathBox.ForeColor = Color.FromArgb(223, 244, 255);
            pathBox.BorderStyle = BorderStyle.FixedSingle;
            Controls.Add(pathBox);

            browse.Location = new Point(414, 137);
            browse.Width = 80;
            browse.Click += delegate
            {
                using (FolderBrowserDialog dlg = new FolderBrowserDialog())
                {
                    dlg.Description = L("选择安装目录", "Choose install folder");
                    if (dlg.ShowDialog() == DialogResult.OK)
                        pathBox.Text = Path.Combine(dlg.SelectedPath, APP_NAME);
                }
            };
            Controls.Add(browse);

            bar.Location = new Point(26, 180);
            bar.Width = 468;
            bar.Height = 14;
            bar.Style = ProgressBarStyle.Continuous;
            Controls.Add(bar);

            status.AutoSize = true;
            status.ForeColor = Color.FromArgb(160, 200, 225);
            status.Location = new Point(26, 200);
            Controls.Add(status);

            install.Location = new Point(330, 242);
            install.Width = 80;
            install.Click += delegate { DoInstall(); };
            Controls.Add(install);

            cancel.Location = new Point(416, 242);
            cancel.Width = 78;
            cancel.Click += delegate { Close(); };
            Controls.Add(cancel);

            pathBox.Text = TargetDir;
            ApplyTexts();
        }

        /// <summary>切换语言：改全局标记，并重画所有文案（安装目录名字也跟着换）。</summary>
        void SwitchLanguage(bool en)
        {
            if (English == en) { ApplyTexts(); return; }
            English = en;
            string oldName = en ? "掌上系统" : "Palm System";
            string newName = en ? "Palm System" : "掌上系统";
            // 路径里如果还带着另一种语言的默认目录名，跟着改过来
            try
            {
                if (pathBox.Text.EndsWith(oldName, StringComparison.OrdinalIgnoreCase))
                    pathBox.Text = pathBox.Text.Substring(
                        0, pathBox.Text.Length - oldName.Length) + newName;
            }
            catch { }
            ApplyTexts();
        }

        void ApplyTexts()
        {
            Text = L(APP_NAME + " 安装程序", APP_NAME + " Setup");
            title.Text = APP_NAME;
            ver.Text = L("版本 ", "Version ") + APP_VERSION;
            sub.Text = L("装到下面这个目录，会在桌面创建快捷方式，装完直接启动。",
                         "Installs into the folder below, adds a desktop shortcut "
                         + "and starts right after.");
            lbl.Text = L("安装位置", "Install location");
            browse.Text = L("浏览…", "Browse…");
            install.Text = L("开始安装", "Install");
            cancel.Text = L("取消", "Cancel");
            status.Text = L("点「开始安装」", "Click Install to start");
            rbZh.Text = "中文";
            rbEn.Text = "English";

            string prevVer = PreviousVersion();
            string prevDir = PreviousDir();
            if (prevDir != null)
            {
                note.Text = prevVer.Length > 0
                    ? L("检测到已安装 ", "Found installed ") + prevVer +
                      L(" → 将升级到 ", " → will upgrade to ") + APP_VERSION +
                      L("（用户进度不会动）", " (your progress is kept)")
                    : L("检测到已安装，将就地升级到 ",
                        "Found an existing install; will upgrade to ") +
                      APP_VERSION + L("（用户进度不会动）",
                                      " (your progress is kept)");
            }
            else
            {
                note.Text = "";
            }
        }

        void DoInstall()
        {
            install.Enabled = false;
            browse.Enabled = false;
            pathBox.Enabled = false;
            rbZh.Enabled = false;
            rbEn.Enabled = false;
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
                status.Text = L("安装完成，正在启动…", "Installed — starting…");
                Application.DoEvents();
                if (!NoRun) Launch();
                if (Warnings.Count > 0)
                    MessageBox.Show(L("安装完成，但有几点请注意：\n\n",
                                      "Installed, but please check:\n\n") +
                                    string.Join("\n", Warnings.ToArray()),
                                    APP_NAME, MessageBoxButtons.OK,
                                    MessageBoxIcon.Warning);
                Close();
            }
            catch (Exception ex)
            {
                MessageBox.Show(L("安装失败：", "Install failed: ") + ex.Message,
                                APP_NAME, MessageBoxButtons.OK,
                                MessageBoxIcon.Error);
                install.Enabled = true;
                browse.Enabled = true;
                pathBox.Enabled = true;
                rbZh.Enabled = true;
                rbEn.Enabled = true;
            }
        }
    }

    // ---------------- 已知文件夹（桌面可能被 OneDrive 重定向） ----------------
    const int CSIDL_DESKTOPDIRECTORY = 0x0010;
    const int CSIDL_COMMON_DESKTOPDIRECTORY = 0x0019;

    [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
    static extern int SHGetFolderPathW(IntPtr hwnd, int csidl, IntPtr hToken,
                                       uint dwFlags, StringBuilder pszPath);

    static string KnownFolder(int csidl, string fallback)
    {
        try
        {
            StringBuilder sb = new StringBuilder(512);
            int hr = SHGetFolderPathW(IntPtr.Zero, csidl, IntPtr.Zero, 0, sb);
            if (hr == 0 && sb.Length > 0)
                return sb.ToString();
        }
        catch { }
        return fallback;
    }

    static void Report(Action<int, string> progress, int pct, string text)
    {
        if (progress != null) progress(pct, text);
    }

    static void Install(Action<int, string> progress)
    {
        if (TargetDir.Length == 0)
            throw new Exception(L("安装目录不能为空",
                                 "Install folder cannot be empty"));
        Directory.CreateDirectory(TargetDir);

        Report(progress, 1, L("关闭正在运行的掌上系统…",
                              "Closing the running app…"));
        int closed = CloseRunning(TargetDir);
        bool upgrade = File.Exists(Path.Combine(TargetDir, "启动.exe"));

        Report(progress, 2, upgrade
                ? L("解压文件…（升级安装）", "Extracting… (upgrade)")
                : L("解压文件…", "Extracting…"));
        string payload = Path.Combine(Path.GetTempPath(),
            "zhangshang-" + Guid.NewGuid().ToString("N") + ".zip");
        try
        {
            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream src = asm.GetManifestResourceStream(PAYLOAD))
            {
                if (src == null) throw new Exception(
                        L("安装包里找不到程序文件",
                          "Program files not found in the package"));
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
                               L("解压文件…", "Extracting…"));
                    }
                }
            }

            Report(progress, 46, L("写入文件…", "Writing files…"));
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
                            Warnings.Add(L("写入 ", "Failed to write ") + name +
                                         L(" 失败：", ": ") + ex.Message);
                        }
                    }
                    done++;
                    if (done % 40 == 0 || done == all)
                        Report(progress, 46 + (int)(done * 34L / all),
                               L("写入文件… ", "Writing files… ") + done + "/" + all);
                }
            }

            // 把选中的语言写进 app\_build_lang.py：首次启动的注册界面和
            // 默认任务/成就/物品就用这个语言（已有档案不受影响）
            try
            {
                File.WriteAllText(
                    Path.Combine(TargetDir, "app", "_build_lang.py"),
                    "DEFAULT_LANG = \"" + (English ? "en" : "zh") + "\"\n",
                    new System.Text.UTF8Encoding(false));
            }
            catch (Exception ex)
            {
                Warnings.Add(L("写入语言设置失败：", "Failed to write language setting: ")
                             + ex.Message);
            }
        }
        finally
        {
            try { File.Delete(payload); } catch { }
        }

        if (!NoShortcut)
        {
            Report(progress, 84, L("创建快捷方式…", "Creating shortcuts…"));
            string exe = Path.Combine(TargetDir, "启动.exe");
            string unexe = Path.Combine(TargetDir, "卸载.exe");
            string icon = Path.Combine(TargetDir, "assets", "icon.ico");
            string linkName = APP_NAME + ".lnk";

            // 桌面：先用户桌面，再公共桌面（桌面被 OneDrive / 安全策略挡住时还能成）
            string desktop = KnownFolder(CSIDL_DESKTOPDIRECTORY,
                Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
            string publicDesk = KnownFolder(CSIDL_COMMON_DESKTOPDIRECTORY,
                Path.Combine(Environment.GetEnvironmentVariable("PUBLIC")
                             ?? "C:\\Users\\Public", "Desktop"));
            string[] deskDirs = new string[] { desktop, publicDesk };
            bool deskDone = false;
            string lastErr = "";
            foreach (string dir in deskDirs)
            {
                if (string.IsNullOrEmpty(dir)) continue;
                try
                {
                    Directory.CreateDirectory(dir);
                    CreateShortcut(Path.Combine(dir, linkName),
                                   exe, TargetDir, icon, APP_NAME);
                    deskDone = true;
                    break;
                }
                catch (Exception ex) { lastErr = ex.Message; }
            }
            if (!deskDone)
            {
                // 最后兜底：在安装目录里放一个快捷方式，用户自己拖到桌面就行
                try
                {
                    string local = Path.Combine(TargetDir,
                        L("启动 ", "Launch ") + APP_NAME + ".lnk");
                    CreateShortcut(local, exe, TargetDir, icon, APP_NAME);
                    lastErr = L("桌面写入被拒绝，已在安装目录生成「",
                                "Desktop was not writable; created «")
                              + Path.GetFileName(local) + L("」，可自行拖到桌面。",
                              "» in the install folder — drag it to the desktop.");
                }
                catch (Exception ex)
                {
                    lastErr = L("创建快捷方式失败：",
                                "Failed to create shortcut: ") + ex.Message;
                }
                Warnings.Add(lastErr);
            }

            // 开始菜单（失败不影响桌面结果，单独记录）
            try
            {
                string startMenu = Path.Combine(Environment.GetFolderPath(
                    Environment.SpecialFolder.Programs), APP_NAME);
                Directory.CreateDirectory(startMenu);
                CreateShortcut(Path.Combine(startMenu, linkName),
                               exe, TargetDir, icon, APP_NAME);
                CreateShortcut(Path.Combine(startMenu,
                               L("卸载 ", "Uninstall ") + APP_NAME + ".lnk"),
                               unexe, TargetDir, icon,
                               L("卸载 ", "Uninstall ") + APP_NAME);
            }
            catch (Exception ex)
            {
                Warnings.Add(L("开始菜单快捷方式创建失败：",
                               "Failed to create Start-menu shortcut: ") + ex.Message);
            }
        }

        Report(progress, 92, L("登记卸载信息…", "Registering uninstaller…"));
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
        catch (Exception ex) { Warnings.Add(
            L("登记卸载信息失败：", "Failed to register uninstaller: ") + ex.Message); }

        // 有失败项就写一份日志到安装目录（静默安装时看不到弹窗，靠它排查）
        try
        {
            if (Warnings.Count > 0)
                File.WriteAllLines(Path.Combine(TargetDir, "install-warnings.txt"),
                                   Warnings.ToArray(),
                                   new System.Text.UTF8Encoding(false));
        }
        catch { }

        Report(progress, 100, L("完成", "Done"));
    }

    // ---------------- 快捷方式：优先原生 IShellLink（不依赖 WSH） ----------------
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    internal class ShellLinkCoClass { }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown),
     Guid("000214F9-0000-0000-C000-000000000046")]
    internal interface IShellLinkW
    {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszFile,
                     int cch, IntPtr pfd, uint fFlags);
        void GetIDList(out IntPtr ppidl);
        void SetIDList(IntPtr pidl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszName,
                            int cch);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string pszName);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszDir,
                                 int cch);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string pszDir);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszArgs,
                          int cch);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string pszArgs);
        void GetHotkey(out short pwHotkey);
        void SetHotkey(short wHotkey);
        void GetShowCmd(out int piShowCmd);
        void SetShowCmd(int iShowCmd);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszIconPath,
                             int cch, out int piIcon);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string pszIconPath, int iIcon);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string pszPathRel,
                             int dwReserved);
        void Resolve(IntPtr hwnd, uint fFlags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string pszFile);
    }

    [ComImport, Guid("0000010b-0000-0000-C000-000000000046"),
     InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    internal interface IPersistFile
    {
        void GetClassID(out Guid pClassID);
        void IsDirty();
        void Load([MarshalAs(UnmanagedType.LPWStr)] string pszFileName, uint dwMode);
        void Save([MarshalAs(UnmanagedType.LPWStr)] string pszFileName,
                  [MarshalAs(UnmanagedType.Bool)] bool fRemember);
        void SaveCompleted([MarshalAs(UnmanagedType.LPWStr)] string pszFileName);
        void GetCurFile([MarshalAs(UnmanagedType.LPWStr)] out string ppszFileName);
    }

    static void CreateShortcut(string lnk, string target, string workdir,
                               string icon, string desc)
    {
        Exception first = null;
        try
        {
            CreateShortcutNative(lnk, target, workdir, icon, desc);
            return;
        }
        catch (Exception ex) { first = ex; }
        // 万一原生 COM 被拦（极少数安全软件），退回 WScript.Shell
        try
        {
            CreateShortcutWsh(lnk, target, workdir, icon, desc);
        }
        catch (Exception ex)
        {
            throw new Exception(first != null
                ? first.Message + " / " + ex.Message
                : ex.Message);
        }
    }

    /// <summary>原生 IShellLinkW + IPersistFile，不依赖 Windows Script Host。</summary>
    static void CreateShortcutNative(string lnk, string target, string workdir,
                                     string icon, string desc)
    {
        // 删除旧文件，避免 Save 时被旧快捷方式挡住
        try { if (File.Exists(lnk)) File.Delete(lnk); } catch { }
        object obj = Activator.CreateInstance(
            Type.GetTypeFromCLSID(new Guid("00021401-0000-0000-C000-000000000046")));
        IShellLinkW link = (IShellLinkW)obj;
        link.SetPath(target);
        if (!string.IsNullOrEmpty(workdir))
            link.SetWorkingDirectory(workdir);
        if (!string.IsNullOrEmpty(desc))
            link.SetDescription(desc);
        if (!string.IsNullOrEmpty(icon) && File.Exists(icon))
            link.SetIconLocation(icon, 0);
        ((IPersistFile)link).Save(lnk, true);
        if (!File.Exists(lnk))
            throw new Exception("shortcut file was not created: " + lnk);
    }

    static void CreateShortcutWsh(string lnk, string target, string workdir,
                                  string icon, string desc)
    {
        Type shellType = Type.GetTypeFromProgID("WScript.Shell");
        if (shellType == null)
            throw new Exception("WScript.Shell is not available");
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
