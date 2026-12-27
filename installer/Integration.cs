using System;
using System.Collections.Generic;
using System.IO;

// Keep user-created shortcuts with a colliding name and never target another install.
internal static class Integration
{
    private static void Shortcut(string path, bool wanted, Journal journal)
    {
        if (InstallEngine.Plain(path, false))
        {
            if (!ShortcutFile.Owned(path)) return;
            if (wanted) return;
            byte[] original = File.ReadAllBytes(path);
            File.Delete(path);
            journal.Before(delegate
            {
                using (var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write))
                    stream.Write(original, 0, original.Length);
            });
            return;
        }
        if (!wanted) return;
        string temp = Path.Combine(Path.GetDirectoryName(path), ".csp-" + Guid.NewGuid().ToString("N") + ".lnk");
        try
        {
            ShortcutFile.SaveLink(temp);
            File.Move(temp, path);
            journal.Before(delegate { File.Delete(path); });
        }
        finally { if (File.Exists(temp)) File.Delete(temp); }
    }

    internal static void Apply(bool remove, bool? desktop, Journal journal)
    {
        var previous = SystemShell.ReadRegistration();
        object location;
        if (previous != null && (!previous.TryGetValue("InstallLocation", out location) ||
            !(location is string) || !Distribution.Same((string)location, Distribution.Root)))
            throw new IOException("已有其他安装记录，未修改原记录。");

        Shortcut(SystemShell.ShortcutPath(false), !remove, journal);
        if (remove || desktop.HasValue)
            Shortcut(SystemShell.ShortcutPath(true), !remove && desktop.GetValueOrDefault(), journal);

        var values = new Dictionary<string, object> {
            { "DisplayName", Distribution.Title },
            { "DisplayVersion", Distribution.Version },
            { "Publisher", "met-tk" },
            { "DisplayIcon", "\"" + Distribution.Launcher + "\",0" },
            { "InstallLocation", Distribution.Root },
            { "UninstallString", "\"" + Distribution.Uninstaller + "\"" },
            { "URLInfoAbout", "https://github.com/met-tk/CSPBrushManager" },
            { "URLUpdateInfo", "https://github.com/met-tk/CSPBrushManager/releases" },
            { "NoModify", 1 }, { "NoRepair", 1 }
        };
        journal.Before(delegate { SystemShell.WriteRegistration(previous); });
        SystemShell.WriteRegistration(remove ? null : values);
    }
}
