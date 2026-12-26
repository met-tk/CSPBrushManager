using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("CSP 笔刷管理器")]
[assembly: AssemblyProduct("CSP Brush Manager")]

internal static class Launcher
{
    private const string Title = "CSP 笔刷管理器";
    private static readonly string Home = AppDomain.CurrentDomain.BaseDirectory;
    private static readonly string Marker = MakeMarker();
    private static readonly StringBuilder Diagnostics = new StringBuilder();

    private delegate bool WindowCallback(IntPtr window, IntPtr ignored);
    [DllImport("user32.dll")] private static extern bool EnumWindows(WindowCallback callback, IntPtr ignored);
    [DllImport("user32.dll")] private static extern bool IsWindowVisible(IntPtr window);
    [DllImport("user32.dll")] private static extern bool IsWindow(IntPtr window);
    [DllImport("user32.dll")] private static extern bool IsIconic(IntPtr window);
    [DllImport("user32.dll")] private static extern bool ShowWindowAsync(IntPtr window, int cmd);
    [DllImport("user32.dll")] private static extern bool SetForegroundWindow(IntPtr window);
    [DllImport("user32.dll")] private static extern bool PostMessageW(IntPtr window, uint msg, IntPtr wParam, IntPtr lParam);
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr window, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int GetClassName(IntPtr window, StringBuilder text, int size);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int GetWindowText(IntPtr window, StringBuilder text, int size);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern bool SetProp(IntPtr window, string name, IntPtr value);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern IntPtr GetProp(IntPtr window, string name);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern IntPtr RemoveProp(IntPtr window, string name);

    // Distinguish two checkouts on the same machine without using a permanent lockfile.
    private static string MakeMarker()
    {
        uint n = 2166136261;
        foreach (char c in Path.GetFullPath(Home).ToUpperInvariant())
            n = unchecked((n ^ c) * 16777619);
        return "CSPBrushManager_" + n.ToString("x8");
    }

    private static void Activate(IntPtr hwnd)
    {
        if (IsIconic(hwnd)) ShowWindowAsync(hwnd, 9);
        SetForegroundWindow(hwnd);
    }

    private static void FocusExistingWindow()
    {
        for (int i = 0; i < 30; ++i)
        {
            IntPtr hit = IntPtr.Zero;
            EnumWindows(delegate(IntPtr hwnd, IntPtr unused) {
                if (GetProp(hwnd, Marker) == IntPtr.Zero) return true;
                hit = hwnd;
                return false;
            }, IntPtr.Zero);
            if (hit != IntPtr.Zero) { Activate(hit); return; }
            Thread.Sleep(100);
        }
    }

    private static List<string> BrowserPaths()
    {
        var paths = new List<string>();
        string[] roots = {
            Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
            Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)
        };
        foreach (string suffix in new[] { @"Microsoft\Edge\Application\msedge.exe", @"Google\Chrome\Application\chrome.exe" })
            foreach (string root in roots)
            {
                if (String.IsNullOrEmpty(root)) continue;
                string path = Path.Combine(root, suffix);
                if (File.Exists(path)) { paths.Add(path); break; }
            }
        if (paths.Count == 0) throw new FileNotFoundException("未找到 Microsoft Edge 或 Google Chrome。");
        return paths;
    }

    private static string PythonPath()
    {
        string portable = Path.Combine(Home, @".runtime\python.exe");
        if (File.Exists(portable)) return portable;
        string bundled = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),
            @".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe");
        if (File.Exists(bundled)) return bundled;
        throw new FileNotFoundException("未找到 .runtime 内的 Python，请确认管理器文件夹完整。");
    }

    private static Process StartService()
    {
        if (!File.Exists(Path.Combine(Home, "server.py")))
            throw new FileNotFoundException("管理器文件夹中缺少 server.py。");
        ProcessStartInfo info = new ProcessStartInfo(PythonPath(), "-E -B -s -u -X utf8 server.py --launcher " + Marker) {
            WorkingDirectory = Home,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8
        };
        info.EnvironmentVariables["OPENBLAS_NUM_THREADS"] = "1";
        Process service = new Process { StartInfo = info };
        service.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs args) {
            if (String.IsNullOrEmpty(args.Data)) return;
            lock (Diagnostics)
            {
                Diagnostics.AppendLine(args.Data);
                if (Diagnostics.Length > 1800) Diagnostics.Remove(0, Diagnostics.Length - 1800);
            }
        };
        service.Start();
        service.BeginErrorReadLine();
        return service;
    }

    private static Exception ServiceError(string text)
    {
        lock (Diagnostics) return new Exception(text + "\r\n\r\n" + Diagnostics.ToString().Trim());
    }

    private static string ReadAddress(Process service)
    {
        var first = service.StandardOutput.ReadLineAsync();
        if (!first.Wait(45000)) throw ServiceError("本地服务启动超时。");
        string address = first.Result;
        Uri uri;
        if (String.IsNullOrWhiteSpace(address) ||
            !address.StartsWith("http://127.0.0.1:", StringComparison.Ordinal) ||
            address.IndexOfAny(new[] { '"', '\\', '\r', '\n', ' ', '\t' }) >= 0 ||
            !Uri.TryCreate(address, UriKind.Absolute, out uri) ||
            uri.Host != "127.0.0.1" || uri.UserInfo.Length != 0 || uri.Port <= 0)
            throw ServiceError("本地服务未能提供有效的回环地址。");
        return address;
    }

    private static void StopService(Process service)
    {
        if (service.HasExited) return;
        try
        {
            service.StandardInput.WriteLine("stop");
            service.StandardInput.Close();
        }
        catch (IOException) { }
        catch (InvalidOperationException) { }
        // The service may be finishing a backup or a database replacement.
        // Never kill it in the middle of an operation.
        service.WaitForExit();
    }

    private static List<IntPtr> BrowserWindows()
    {
        List<IntPtr> result = new List<IntPtr>();
        StringBuilder cls = new StringBuilder(120);
        EnumWindows(delegate(IntPtr hwnd, IntPtr unused) {
            if (IsWindowVisible(hwnd) && GetClassName(hwnd, cls, cls.Capacity) > 0 &&
                cls.ToString() == "Chrome_WidgetWin_1") result.Add(hwnd);
            return true;
        }, IntPtr.Zero);
        return result;
    }

    private static IntPtr WaitForWindow(Process service, Process browser, HashSet<IntPtr> previous,
                                        string browserName, int timeout)
    {
        // Chromium may forward --app to an existing browser owning this profile.
        // Wait for the actual top-level window, not for the starter process.
        StringBuilder caption = new StringBuilder(512);
        var timer = Stopwatch.StartNew();
        while (timer.ElapsedMilliseconds < timeout)
        {
            if (service.HasExited) throw ServiceError("本地服务已退出。");
            foreach (IntPtr handle in BrowserWindows())
            {
                if (previous.Contains(handle)) continue;
                GetWindowText(handle, caption, caption.Capacity);
                if (caption.ToString().IndexOf(Title, StringComparison.Ordinal) < 0) continue;
                uint owner;
                GetWindowThreadProcessId(handle, out owner);
                if (owner == browser.Id) return handle;
                try
                {
                    using (Process proxy = Process.GetProcessById((int)owner))
                    {
                        string name = proxy.ProcessName;
                        if (String.Equals(name, browserName, StringComparison.OrdinalIgnoreCase)) return handle;
                    }
                }
                catch (ArgumentException) { }
                catch (InvalidOperationException) { }
            }
            Thread.Sleep(100);
        }
        throw new TimeoutException("浏览器未能载入管理器界面。");
    }

    private static void CloseUnloadedWindow(Process startup, HashSet<IntPtr> previous, string address)
    {
        // Only a new loopback app window owned by our own starter is eligible.
        // Never close a forwarded profile, a loaded page or an unrelated window.
        if (startup.HasExited) return;
        var caption = new StringBuilder(512);
        foreach (IntPtr hwnd in BrowserWindows())
        {
            if (previous.Contains(hwnd)) continue;
            uint pid;
            GetWindowThreadProcessId(hwnd, out pid);
            if (pid != startup.Id || startup.HasExited) continue;
            GetWindowText(hwnd, caption, caption.Capacity);
            string name = caption.ToString();
            if (name.IndexOf(Title, StringComparison.Ordinal) >= 0) continue;
            if (name.StartsWith("正在打开笔刷库", StringComparison.Ordinal) ||
                name.IndexOf(new Uri(address).Authority, StringComparison.OrdinalIgnoreCase) >= 0)
                PostMessageW(hwnd, 0x0010, IntPtr.Zero, IntPtr.Zero);
        }
    }

    private static bool TryShowApp(Process service, string browser, string address,
                                   int timeout, List<string> errors)
    {
        string name = Path.GetFileNameWithoutExtension(browser).ToLowerInvariant();
        string profileName = name == "chrome" ? ".browser-chrome" : ".browser";
        string profile = Directory.CreateDirectory(Path.Combine(Home, profileName)).FullName;
        if ((File.GetAttributes(profile) & FileAttributes.ReparsePoint) != 0)
            throw new IOException("浏览器配置目录不能指向其他目录。");
        Rectangle area = Screen.FromPoint(Cursor.Position).WorkingArea;
        int width = Math.Min(1220, area.Width);
        int height = Math.Min(825, area.Height);
        int left = area.Left + (area.Width - width) / 2;
        int top = area.Top + (area.Height - height) / 2;
        string arguments = "--user-data-dir=\"" + profile + "\"" +
            " --no-first-run --no-default-browser-check --disable-first-run-ui" +
            " --disable-background-mode --disable-sync --disable-background-networking" +
            " --disable-extensions --hide-crash-restore-bubble --disable-session-crashed-bubble" +
            " --window-size=" + width + "," + height + " --window-position=" + left + "," + top +
            " --app=\"" + address + "\"";
        var previous = new HashSet<IntPtr>(BrowserWindows());
        Process startup;
        try
        {
            startup = Process.Start(new ProcessStartInfo(browser, arguments) {
                UseShellExecute = false, WorkingDirectory = Home
            });
        }
        catch (System.ComponentModel.Win32Exception e)
        {
            errors.Add(name + " 启动失败，Windows 错误 " + e.NativeErrorCode);
            return false;
        }
        using (startup)
        {
            IntPtr window;
            try { window = WaitForWindow(service, startup, previous, name, timeout); }
            catch (TimeoutException e)
            {
                CloseUnloadedWindow(startup, previous, address);
                errors.Add(name + " " + e.Message);
                return false;
            }
            SetProp(window, Marker, new IntPtr(1));
            try
            {
                Activate(window);
                var request = service.StandardOutput.ReadLineAsync();
                bool closingForUpdate = false;
                while (IsWindow(window))
                {
                    if (!closingForUpdate && request.IsCompleted && request.Result == "restart-for-update" &&
                        GetProp(window, Marker) != IntPtr.Zero)
                    {
                        closingForUpdate = PostMessageW(window, 0x0010, IntPtr.Zero, IntPtr.Zero);
                    }
                    if (service.WaitForExit(250))
                        throw ServiceError("本地服务已意外退出，请关闭管理器窗口并重新启动。");
                }
            }
            finally
            {
                if (IsWindow(window)) RemoveProp(window, Marker);
            }
            return true;
        }
    }

    private static void ShowError(Exception error)
    {
        Application.EnableVisualStyles();
        using (Form form = new Form())
        {
            form.Text = Title;
            form.StartPosition = FormStartPosition.CenterScreen;
            form.ClientSize = new Size(520, 230);
            form.MinimumSize = new Size(350, 170);
            form.BackColor = Color.FromArgb(34, 36, 40);
            form.Padding = new Padding(20);
            form.KeyPreview = true;
            form.KeyDown += delegate(object _, KeyEventArgs e) { if (e.KeyCode == Keys.Escape) form.Close(); };
            TextBox details = new TextBox {
                Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical,
                Dock = DockStyle.Fill, BorderStyle = BorderStyle.None, BackColor = form.BackColor,
                ForeColor = Color.WhiteSmoke, Font = new Font("Microsoft YaHei UI", 10),
                Text = error.GetBaseException().Message.Trim()
            };
            form.Controls.Add(details);
            form.Shown += delegate { details.Select(0, 0); };
            form.ShowDialog();
        }
    }

    [STAThread]
    private static int Main()
    {
        try
        {
            bool first;
            using (Mutex instance = new Mutex(true, @"Local\" + Marker, out first))
            {
                if (!first) { FocusExistingWindow(); return 0; }
                var paths = BrowserPaths();
                var errors = new List<string>();
                for (int i = 0; i < paths.Count; ++i)
                {
                    // Retire the failed browser's private URL before attempting
                    // another browser, so only one session can submit changes.
                    using (Process service = StartService())
                    {
                        try
                        {
                            int timeout = i + 1 < paths.Count ? 12000 : 30000;
                            if (TryShowApp(service, paths[i], ReadAddress(service), timeout, errors))
                                return 0;
                        }
                        finally { StopService(service); }
                    }
                }
                throw new Exception("无法显示笔刷管理器。\r\n" + String.Join("\r\n", errors));
            }
        }
        catch (Exception error)
        {
            ShowError(error);
            return 1;
        }
    }
}
