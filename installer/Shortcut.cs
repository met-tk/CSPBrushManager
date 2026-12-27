using System;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;

// Also exercised in the isolated build, using .lnk files inside the QA directory.
internal static class ShortcutFile
{
    private static string Link(string path, bool save)
    {
        object shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell", true));
        object link = null;
        try
        {
            link = shell.GetType().InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { path });
            Type type = link.GetType();
            if (!save)
                return (string)type.InvokeMember("TargetPath", BindingFlags.GetProperty, null, link, null);
            type.InvokeMember("TargetPath", BindingFlags.SetProperty, null, link, new object[] { Distribution.Launcher });
            type.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, link, new object[] { Distribution.Root });
            type.InvokeMember("Description", BindingFlags.SetProperty, null, link, new object[] { Distribution.Title });
            type.InvokeMember("Save", BindingFlags.InvokeMethod, null, link, null);
            return null;
        }
        finally
        {
            if (link != null) Marshal.FinalReleaseComObject(link);
            Marshal.FinalReleaseComObject(shell);
        }
    }

    internal static bool Owned(string path)
    {
        try
        {
            string target = Link(path, false);
            return !String.IsNullOrEmpty(target) && Path.IsPathRooted(target) && Distribution.Same(target, Distribution.Launcher);
        }
        catch (TargetInvocationException) { return false; }
        catch (COMException) { return false; }
        catch (ArgumentException) { return false; }
    }
    internal static void SaveLink(string path) { Link(path, true); }
}
