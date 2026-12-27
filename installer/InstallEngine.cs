using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading;

// Journal includes shortcut/registration edits. On an incomplete rollback leave the
// backup in place so a locked file cannot silently destroy the previous version.
internal sealed class Journal
{
    private readonly Stack<Action> undo = new Stack<Action>();
    internal void Before(Action rollback) { undo.Push(rollback); }

    internal void Move(string source, string target)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(target));
        File.Move(source, target);
        Before(delegate { File.Move(target, source); });
    }

    internal bool Restore()
    {
        bool ok = true;
        while (undo.Count > 0)
        {
            try { undo.Pop()(); }
            catch { ok = false; }
        }
        return ok;
    }
}

internal static class InstallEngine
{
    internal static readonly string Root = Distribution.Root;
    internal static readonly string AppMutex = @"Local\" + Distribution.MarkerFor(Root);
    internal static readonly string SetupMutex = AppMutex + "_Setup";
    private static readonly string Programs = Path.GetDirectoryName(Root);
    internal static readonly string Record = Path.Combine(Root, Payload.Record);

    // A broken junction must not be mistaken for an absent directory.
    internal static bool Plain(string path, bool directory)
    {
        FileAttributes attributes;
        try { attributes = File.GetAttributes(path); }
        catch (FileNotFoundException) { return false; }
        catch (DirectoryNotFoundException) { return false; }
        if ((attributes & FileAttributes.ReparsePoint) != 0 ||
            ((attributes & FileAttributes.Directory) != 0) != directory)
            throw new IOException("路径包含链接或类型异常 · " + path);
        return true;
    }

    internal static string Existing()
    {
        Plain(Distribution.Local, true);
        Plain(Programs, true);
        if (!Plain(Root, true) || !Directory.EnumerateFileSystemEntries(Root).Any()) return null;
        if (!Plain(Record, false) || new FileInfo(Record).Length > 1024 ||
            Directory.Exists(Path.Combine(Root, ".git")))
            throw new IOException("安装目录已有其他文件，已停止操作。");
        string record = File.ReadAllText(Record).Trim();
        var match = Regex.Match(record, @"""version"":""(\d{1,5}\.\d{1,5}\.\d{1,5})""");
        string version = match.Groups[1].Value;
        if (!match.Success || record != Distribution.InstallRecord(version))
            throw new IOException("安装标记不属于此应用，已停止操作。");
        return version;
    }

    internal static void CheckVersion(string old, bool remove, bool update)
    {
        Version current = new Version(Distribution.Version);
        if (remove && old != Distribution.Version)
            throw new IOException("请使用当前安装目录中的卸载程序。");
        if (update && (old == null || new Version(old) >= current))
            throw new IOException("已安装版本已变化，取消本次更新。");
        if (!remove && old != null && new Version(old) > current)
            throw new IOException("已安装更高版本，不支持直接降级。");
    }

    private static string UnderRoot(string name, HashSet<string> parents)
    {
        string file = Path.GetFullPath(Path.Combine(Root, name));
        if (!file.StartsWith(Root + "\\", StringComparison.OrdinalIgnoreCase))
            throw new IOException("文件超出安装目录。");
        // Walk from the trusted root down. No path below an unverified junction
        // may enter the list of empty directories cleaned during rollback.
        string dir = Root;
        string[] parts = name.Split('/');
        for (int i = 0; i < parts.Length - 1; i++)
        {
            dir = Path.Combine(dir, parts[i]);
            if (parents.Contains(dir)) continue;
            Plain(dir, true);
            parents.Add(dir);
        }
        Plain(file, false);
        return file;
    }

    private static void CleanEmpty(IEnumerable<string> folders)
    {
        foreach (string dir in folders.OrderByDescending(p => p.Length))
        {
            try { if (Plain(dir, true)) Directory.Delete(dir, false); }
            catch (IOException) { } // Unmanaged entries stay exactly where they were.
            catch (UnauthorizedAccessException) { }
        }
    }

    // This is only called on a fresh transaction directory, never the program or data directory.
    private static void CleanStage(string stage)
    {
        if (!Plain(stage, true)) return;
        foreach (string path in Directory.EnumerateFileSystemEntries(stage))
        {
            FileAttributes attr = File.GetAttributes(path);
            if ((attr & FileAttributes.ReparsePoint) != 0) throw new IOException("暂存区出现链接。");
            if ((attr & FileAttributes.Directory) != 0) CleanStage(path);
            else File.Delete(path);
        }
        Directory.Delete(stage, false);
    }

    private static void CommitFiles(string stage, string old, bool remove, Journal journal,
                                    HashSet<string> folders, Action<int> progress)
    {
        var files = Payload.Files();
        var names = new HashSet<string>(files.Keys, Payload.Paths);
        string index = Path.Combine(Root, Payload.Index);
        var obsolete = new Dictionary<string, string>(Payload.Paths);
        if (!remove && old != null && Plain(index, false))
        {
            // Only retire old runtime files when both the old path and its digest match.
            // No writable inventory can authorize removal of arbitrary application/user files.
            foreach (var entry in Payload.ReadIndex(File.OpenRead(index)))
                if (!names.Contains(entry.Key) && entry.Key.StartsWith(".runtime/", StringComparison.Ordinal))
                    obsolete.Add(entry.Key, entry.Value);
        }
        names.UnionWith(obsolete.Keys);
        names.UnionWith(new[] { Payload.Index, Payload.Record, Payload.Remove });
        var paths = names.ToDictionary(name => name, name => UnderRoot(name, folders), Payload.Paths);
        int completed = 0, last = -1;
        foreach (var pair in paths.OrderBy(p => p.Key == Payload.Record ? 1 : 0))
        {
            string name = pair.Key, path = pair.Value, expected;
            bool retire = obsolete.TryGetValue(name, out expected);
            if (File.Exists(path))
            {
                if (retire)
                {
                    using (Stream input = File.OpenRead(path))
                        if (Payload.Hash(input) != expected) continue;
                }
                journal.Move(path, Path.Combine(stage, "previous", name));
            }
            if (!remove && !retire) journal.Move(Path.Combine(stage, "new", name), path);
            int percent = 75 + 23 * ++completed / names.Count;
            if (percent != last) progress(last = percent);
        }
    }

    // Caller holds both the setup lock and the same installation-scoped mutex as Launcher.
    internal static void Change(bool remove, bool update, bool? desktop, Action<int> progress)
    {
        string old = Existing();
        CheckVersion(old, remove, update);
        Directory.CreateDirectory(Programs);
        string stage = Path.Combine(Programs, ".csp-" + Guid.NewGuid().ToString("N"));
        if (Plain(stage, true)) throw new IOException("暂存目录冲突。");
        Directory.CreateDirectory(stage);
        var journal = new Journal();
        bool keepBackup = false;
        var folders = new HashSet<string>(Payload.Paths) { Root };
        try
        {
#if !UNINSTALL
            if (!remove) Payload.Extract(Path.Combine(stage, "new"), progress);
#endif
            if (Existing() != old) throw new IOException("安装目录已变化。");
            CommitFiles(stage, old, remove, journal, folders, progress);
            Integration.Apply(remove, desktop, journal);
            progress(100);
        }
        catch (Exception error)
        {
            keepBackup = !journal.Restore();
            if (keepBackup) throw new IOException("部分文件被占用，旧版已保留在 " + stage, error);
            throw;
        }
        finally
        {
            CleanEmpty(folders);
            if (!keepBackup)
            {
                try { CleanStage(stage); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }
    }

    internal static Mutex Acquire(string name, int timeout)
    {
        var handle = new Mutex(false, name);
        try { if (handle.WaitOne(timeout)) return handle; }
        catch (AbandonedMutexException) { return handle; }
        handle.Dispose();
        throw new IOException(name == SetupMutex ? "已有安装程序正在运行。" : "请先关闭 CSP 笔刷管理器，再重试。");
    }
}
