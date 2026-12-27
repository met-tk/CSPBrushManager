using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyProduct("CSP Brush Manager")]
[assembly: AssemblyCompany("met-tk")]
#if UNINSTALL
[assembly: AssemblyTitle("CSP Brush Manager Uninstaller")]
#else
[assembly: AssemblyTitle("CSP Brush Manager Setup")]
#endif

internal static class Program
{
    [DllImport("user32.dll")] private static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] private static extern bool SetProcessDpiAwarenessContext(IntPtr context);

    private static void WithLock(string name, int timeout, Action action)
    {
        using (var guard = InstallEngine.Acquire(name, timeout))
        {
            try { action(); }
            finally { guard.ReleaseMutex(); }
        }
    }

    internal static void Manual(bool remove, bool? desktop, Action<int> progress)
    {
        WithLock(InstallEngine.SetupMutex, 0, delegate {
            WithLock(InstallEngine.AppMutex, 0, delegate {
                InstallEngine.Change(remove, false, desktop, progress);
            });
        });
    }

#if UNINSTALL
    // Running inside the installation would keep Uninstall.exe locked. Only a
    // same-build temporary copy can display the confirmation and perform removal.
    private static int Uninstall(string[] args)
    {
        string exe = Application.ExecutablePath;
        string temp = Path.GetFullPath(Path.GetTempPath());
        if (args.Length == 0 && Distribution.Same(exe, Distribution.Uninstaller))
        {
            InstallEngine.CheckVersion(InstallEngine.Existing(), true, false);
            string copy = Path.Combine(temp, "CSPBrushManager-remove-" + Guid.NewGuid().ToString("N") + ".exe");
            File.Copy(exe, copy, false);
            using (Process.Start(new ProcessStartInfo(copy, "--confirm") { UseShellExecute = false, WorkingDirectory = temp })) { }
            return 0;
        }
        if (args.Length != 1 || args[0] != "--confirm" || !Distribution.Same(Path.GetDirectoryName(exe), temp) ||
            !Regex.IsMatch(Path.GetFileName(exe), @"^CSPBrushManager-remove-[0-9a-f]{32}\.exe$")) return 2;
        using (Stream copy = File.OpenRead(exe))
        using (Stream origin = File.OpenRead(Distribution.Uninstaller))
            if (Payload.Hash(copy) != Payload.Hash(origin)) return 2;
        return ShowWindow(true);
    }
#else
    private static void Signal(string folder, string name)
    {
        using (File.Open(Path.Combine(folder, name), FileMode.CreateNew, FileAccess.Write)) { }
    }

    private static int Update(string[] args)
    {
        int id;
        if (args.Length != 4 || args[1] != Distribution.Version || !int.TryParse(args[2], out id) ||
            args[3] != Distribution.MarkerFor(Distribution.Root)) return 2;
        string job = Path.GetDirectoryName(Application.ExecutablePath);
        string jobs = Path.Combine(Distribution.Storage, ".updates");
        if (!Distribution.Same(Path.GetDirectoryName(job), jobs) ||
            !Regex.IsMatch(Path.GetFileName(job), @"^stage-[a-z0-9_]{8}$") ||
            !Distribution.Same(Application.ExecutablePath, Path.Combine(job, "setup.exe")) ||
            !InstallEngine.Plain(Distribution.Storage, true) || !InstallEngine.Plain(jobs, true) ||
            !InstallEngine.Plain(job, true)) return 2;

        bool approved = false;
        bool exited = false;
        bool installed = false;
        try
        {
            using (var parent = Process.GetProcessById(id))
            {
                // Open a durable handle before acknowledging, so a recycled PID
                // or an unrelated application cannot authorize replacement.
                if (parent.Handle == IntPtr.Zero || !Distribution.Same(parent.MainModule.FileName, Distribution.Launcher))
                    return 2;
                WithLock(InstallEngine.SetupMutex, 0, delegate {
                    InstallEngine.CheckVersion(InstallEngine.Existing(), false, true);
                    using (var running = Mutex.OpenExisting(InstallEngine.AppMutex))
                    {
                        Payload.Extract(null, delegate { });
                        using (var output = new StreamWriter(Console.OpenStandardOutput(), Encoding.ASCII))
                        {
                            output.WriteLine("ready");
                            output.Flush();
                        }
                        using (var input = new StreamReader(Console.OpenStandardInput(), Encoding.ASCII))
                            if (input.ReadLine() != "apply") return;
                        approved = true;
                        if (!parent.WaitForExit(120000)) throw new IOException("等待管理器退出超时。");
                        exited = true;
                        WithLock(InstallEngine.AppMutex, 30000, delegate {
                            InstallEngine.Change(false, true, null, delegate { });
                            installed = true;
                        });
                    }
                });
            }
        }
        finally
        {
            if (approved)
            {
                try { Signal(job, installed ? "done" : "failed"); }
                finally { if (exited && File.Exists(Distribution.Launcher)) SystemShell.Launch(); }
            }
        }
        return installed ? 0 : 1;
    }
#endif

    private static int ShowWindow(bool remove)
    {
        using (var form = new SetupWindow(remove))
        {
#if INSTALLER_TEST
            SandboxIntegration.Drive(form, remove);
#endif
            Application.Run(form);
            return form.Succeeded ? 0 : 1;
        }
    }

    [STAThread]
    private static int Main(string[] args)
    {
        try
        {
#if INSTALLER_TEST
            if (args.Length > 0 && args[0] == "--scenario") return SandboxIntegration.Scenario(args);
#endif
#if !UNINSTALL
            if (args.Length == 1 && args[0] == "--verify") { Payload.Extract(null, delegate { }); return 0; }
            if (args.Length > 0 && args[0] == "--update") return Update(args);
            if (args.Length != 0) return 2;
#endif
            try { SetProcessDpiAwarenessContext(new IntPtr(-4)); }
            catch (EntryPointNotFoundException) { SetProcessDPIAware(); }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
#if UNINSTALL
            return Uninstall(args);
#else
            return ShowWindow(false);
#endif
        }
        catch (Exception error)
        {
#if !INSTALLER_TEST
            if (args.Length == 0 || args[0] == "--confirm")
                SetupWindow.ShowFailure(error.Message);
            else
#endif
            {
                try { Console.Error.WriteLine(error.Message); } catch { }
            }
            return 1;
        }
    }
}
