using System;
using System.IO;
using System.Reflection;

// One path and mutex protocol for the installed launcher, setup and uninstaller.
internal static class Distribution
{
    internal const string Name = "CSPBrushManager";
    internal const string Title = "CSP 笔刷管理器";
    internal const string Id = "io.github.met-tk.CSPBrushManager";
    internal static readonly string Version = Assembly.GetExecutingAssembly().GetName().Version.ToString(3);
    internal static readonly string Local = GetLocal();
    internal static readonly string Root = Path.Combine(Local, "Programs", Name);
    internal static readonly string Storage = Path.Combine(Local, Name);
    internal static readonly string Launcher = Path.Combine(Root, Name + ".exe");
    internal static readonly string Uninstaller = Path.Combine(Root, "Uninstall.exe");

    private static string GetLocal()
    {
#if INSTALLER_TEST
        return SandboxIntegration.LocalDirectory();
#else
        string folder = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        if (String.IsNullOrEmpty(folder) || !Path.IsPathRooted(folder))
            throw new InvalidOperationException("无法定位当前用户目录");
        return folder;
#endif
    }

    internal static bool Same(string a, string b)
    {
        return String.Equals(Path.GetFullPath(a).TrimEnd('\\'), Path.GetFullPath(b).TrimEnd('\\'),
                             StringComparison.OrdinalIgnoreCase);
    }

    internal static string MarkerFor(string directory)
    {
        uint n = 2166136261;
        foreach (char c in (Path.GetFullPath(directory).TrimEnd('\\') + "\\").ToUpperInvariant())
            n = unchecked((n ^ c) * 16777619);
        return Name + "_" + n.ToString("x8");
    }

    internal static string InstallRecord(string version)
    {
        return "{\"appId\":\"" + Id + "\",\"installed\":true,\"version\":\"" + version + "\"}";
    }

    internal static string UserDirectory(string home)
    {
        bool inPlace = Same(home, Root);
        string record = Path.Combine(home, "installed.json");
        if (!inPlace && !File.Exists(record)) return home;
        if (!inPlace || !File.Exists(record) || !File.Exists(Uninstaller) ||
            (File.GetAttributes(record) & FileAttributes.ReparsePoint) != 0 ||
            new FileInfo(record).Length > 1024 || File.ReadAllText(record).Trim() != InstallRecord(Version))
            throw new IOException("安装标记异常，请从原安装目录启动或使用安装包修复。");
        if (Directory.Exists(Storage) && (File.GetAttributes(Storage) & FileAttributes.ReparsePoint) != 0)
            throw new IOException("用户数据目录不能是链接。");
        return Storage;
    }
}
