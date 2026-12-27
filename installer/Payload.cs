using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

// Entry names and hashes are compiled into both executables. Never extract using
// a path supplied by the zip or accept the caller's choice of installation root.
internal static class Payload
{
    internal const string Index = "installed.files";
    internal const string Record = "installed.json";
    internal const string Remove = "Uninstall.exe";
    internal static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);
    internal static readonly StringComparer Paths = StringComparer.OrdinalIgnoreCase;
    private static readonly Regex Part = new Regex(
        @"\A(?!(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\.|\z))[a-z0-9_.+-]+(?<!\.)\z",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    internal static Stream Open(string name)
    {
        var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
        if (stream == null) throw new InvalidDataException("安装文件不完整，请重新下载。");
        return stream;
    }

    internal static Dictionary<string, string> ReadIndex(Stream stream)
    {
        var entries = new Dictionary<string, string>(Paths);
        using (var reader = new StreamReader(stream, Utf8))
        {
            if (stream.Length > 2 * 1024 * 1024) throw new InvalidDataException("文件清单过大。");
            string line;
            while ((line = reader.ReadLine()) != null)
            {
                if (line.Length < 67 || line.Length > 281 || line.Substring(64, 2) != "  " ||
                    !Regex.IsMatch(line.Substring(0, 64), "^[a-f0-9]{64}$") || entries.Count >= 6000)
                    throw new InvalidDataException("安装清单格式错误。");
                string name = line.Substring(66);
                foreach (string part in name.Split('/'))
                    if (!Part.IsMatch(part))
                        throw new InvalidDataException("清单路径无效。");
                entries.Add(name, line.Substring(0, 64));
            }
        }
        foreach (var name in new[] { "VERSION", "CSPBrushManager.exe", "server.py", ".runtime/python.exe", "ui/index.html" })
            if (!entries.ContainsKey(name)) throw new InvalidDataException("安装清单不完整。");
        return entries;
    }

    internal static Dictionary<string, string> Files()
    {
        return ReadIndex(Open("inventory"));
    }

    internal static string Hash(Stream stream)
    {
        using (var sha = SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
    }

#if !UNINSTALL
    private static void CopyResource(string resource, string destination)
    {
        using (Stream input = Open(resource))
        using (var output = new FileStream(destination, FileMode.CreateNew, FileAccess.Write))
            input.CopyTo(output);
    }

    // A null destination is the read-only --verify path used by the release build.
    internal static void Extract(string destination, Action<int> progress)
    {
        var remaining = Files();
        int count = remaining.Count;
        long total = 0;
        using (Stream input = Open("portable"))
        using (var archive = new ZipArchive(input, ZipArchiveMode.Read))
        {
            if (archive.Entries.Count != count) throw new InvalidDataException("安装文件数量不符。");
            const string prefix = "CSPBrushManager/";
            int last = -1;
            foreach (var entry in archive.Entries)
            {
                if (!entry.FullName.StartsWith(prefix, StringComparison.Ordinal))
                    throw new InvalidDataException("安装包根目录无效。");
                string name = entry.FullName.Substring(prefix.Length);
                string expected;
                if (!remaining.TryGetValue(name, out expected) || (total += entry.Length) > 768L * 1024 * 1024)
                    throw new InvalidDataException("安装包目录与清单不符。");
                remaining.Remove(name);
                if (destination == null)
                {
                    using (var stream = entry.Open())
                        if (Hash(stream) != expected) throw new InvalidDataException("校验失败 · " + name);
                }
                else
                {
                    string path = Path.Combine(destination, name);
                    Directory.CreateDirectory(Path.GetDirectoryName(path));
                    using (var file = new FileStream(path, FileMode.CreateNew, FileAccess.ReadWrite))
                    {
                        using (var stream = entry.Open()) stream.CopyTo(file);
                        file.Position = 0;
                        if (file.Length != entry.Length || Hash(file) != expected)
                            throw new InvalidDataException("校验失败 · " + name);
                    }
                }
                int percent = 75 * (count - remaining.Count) / count;
                if (last != percent) progress(last = percent);
            }
            using (var reader = new StreamReader(archive.GetEntry(prefix + "VERSION").Open()))
                if (reader.ReadToEnd().Trim() != Distribution.Version)
                    throw new InvalidDataException("安装包版本不符。");
        }
        using (Stream uninstaller = Open("uninstaller"))
        using (var expected = new StreamReader(Open("uninstaller-hash")))
            if (Hash(uninstaller) != expected.ReadToEnd().Trim())
                throw new InvalidDataException("卸载程序校验失败。");
        if (destination == null) return;
        CopyResource("inventory", Path.Combine(destination, Index));
        CopyResource("uninstaller", Path.Combine(destination, Remove));
        File.WriteAllText(Path.Combine(destination, Record), Distribution.InstallRecord(Distribution.Version), Utf8);
    }
#endif
}
