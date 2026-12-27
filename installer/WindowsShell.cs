using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using Microsoft.Win32;

// Only included in production builds. The isolated lifecycle build uses SandboxShell.
internal static class SystemShell
{
    private const string Key = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\" + Distribution.Id;

    internal static string ShortcutPath(bool desktop)
    {
        string location = Environment.GetFolderPath(desktop ? Environment.SpecialFolder.DesktopDirectory :
                                                   Environment.SpecialFolder.Programs);
        if (!Path.IsPathRooted(location)) throw new IOException("无法定位快捷方式目录。");
        return Path.Combine(location, Distribution.Title + ".lnk");
    }

    internal static Dictionary<string, object> ReadRegistration()
    {
        using (var key = Registry.CurrentUser.OpenSubKey(Key))
        {
            if (key == null) return null;
            var result = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase);
            foreach (string name in key.GetValueNames()) result.Add(name, key.GetValue(name));
            return result;
        }
    }

    internal static void WriteRegistration(Dictionary<string, object> values)
    {
        if (values == null) { Registry.CurrentUser.DeleteSubKey(Key, false); return; }
        using (var key = Registry.CurrentUser.CreateSubKey(Key))
            foreach (var item in values) key.SetValue(item.Key, item.Value);
    }

    internal static void Launch()
    {
        using (Process.Start(new ProcessStartInfo(Distribution.Launcher) {
            WorkingDirectory = Distribution.Root, UseShellExecute = false
        })) { }
    }
}
