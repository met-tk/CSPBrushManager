// Test-only shell adapter. Production builds never compile this file, and the
// lifecycle build has no WindowsShell, registry or browser-launching code.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Windows.Forms;

internal static class SandboxIntegration
{
    internal static string LocalDirectory()
    {
        string root = Path.GetFullPath(Environment.GetEnvironmentVariable("CSP_SETUP_TEST_HOME"));
        if (!root.Contains(@"\.qa\setup-") || !File.Exists(Path.Combine(root, "sandbox-only")))
            throw new InvalidOperationException("Invalid isolated test directory");
        return root;
    }

    internal static void Drive(SetupWindow form, bool remove)
    {
        string home = LocalDirectory();
        form.ShowInTaskbar = false;
        form.StartPosition = FormStartPosition.Manual;
        form.Location = new Point(-32000, -32000);
        form.Opacity = 0;
        var click = form.Controls.OfType<Button>().Single();
        var timer = new Timer { Interval = 100 };
        int ticks = 0;
        timer.Tick += delegate {
            if (form.Succeeded || ++ticks > 600 || (ticks > 2 && click.Enabled))
            {
                timer.Stop();
                if (form.Succeeded)
                {
                    using (var image = new Bitmap(form.Width, form.Height))
                    {
                        form.DrawToBitmap(image, new Rectangle(Point.Empty, form.Size));
                        image.Save(Path.Combine(home, remove ? "removed.png" : "installed.png"),
                                   System.Drawing.Imaging.ImageFormat.Png);
                    }
                }
                if (remove && form.Succeeded) click.PerformClick();
                else form.Close();
            }
        };
        form.Shown += delegate {
            if (!remove) form.Controls.OfType<CheckBox>().Single().Checked = true;
            timer.Start();
            click.PerformClick();
        };
        form.FormClosed += delegate {
            timer.Dispose();
            File.WriteAllText(Path.Combine(home, remove ? "removed.txt" : "installed.txt"),
                              form.Succeeded ? "success" : "failure");
        };
    }

    internal static int Scenario(string[] args)
    {
        string mode = args[1];
        string home = LocalDirectory();
        if (mode == "links")
        {
            foreach (bool desktop in new[] { true, false })
            {
                string path = SystemShell.ShortcutPath(desktop);
                if ((!desktop || File.Exists(path)) && !ShortcutFile.Owned(path))
                    throw new IOException("Shortcut does not point to the installed launcher");
            }
            return 0;
        }
        if (mode == "render" || mode == "remove-view")
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            using (var setup = new SetupWindow(mode == "remove-view"))
            {
                setup.ShowInTaskbar = false;
                setup.StartPosition = FormStartPosition.Manual;
                setup.Location = new Point(-32000, -32000);
                setup.Opacity = 0;
                setup.Show();
                Application.DoEvents();
                using (var image = new Bitmap(setup.Width, setup.Height))
                {
                    setup.DrawToBitmap(image, new Rectangle(Point.Empty, setup.Size));
                    image.Save(Path.Combine(home, mode + ".png"), System.Drawing.Imaging.ImageFormat.Png);
                }
                var action = setup.Controls.OfType<Button>().Single();
                if (String.IsNullOrWhiteSpace(action.AccessibleName) || action.Text.Length != 0 || !action.TabStop)
                    throw new InvalidOperationException("Invalid action accessibility");
            }
            return 0;
        }
#if UNINSTALL
        if (mode != "remove") return 2;
        Program.Manual(true, false, delegate { });
#else
        if (mode != "install" && mode != "minimal" && mode != "repair") return 2;
        Program.Manual(false, mode == "install", delegate { });
#endif
        return 0;
    }
}

internal static class SystemShell
{
    private static readonly string Local = SandboxIntegration.LocalDirectory();
    private static readonly string Registration = Path.Combine(Local, "registration.txt");
    private static bool injected;
    internal static string ShortcutPath(bool desktop)
    {
        return Path.Combine(Local, desktop ? "desktop.lnk" : "menu.lnk");
    }

    internal static Dictionary<string, object> ReadRegistration()
    {
        if (!File.Exists(Registration)) return null;
        return File.ReadAllLines(Registration).Select(line => line.Split(new[] { '=' }, 2))
            .ToDictionary(pair => pair[0], pair => (object)pair[1]);
    }

    internal static void WriteRegistration(Dictionary<string, object> values)
    {
        if (values == null) File.Delete(Registration);
        else File.WriteAllLines(Registration, values.Select(pair => pair.Key + "=" + pair.Value));
        if (!injected && Environment.GetEnvironmentVariable("CSP_SETUP_FAIL") == "registration")
        {
            injected = true;
            throw new IOException("Simulated shell integration failure.");
        }
    }

    internal static void Launch()
    {
        File.AppendAllText(Path.Combine(Local, "restarts.txt"), File.ReadAllText(Path.Combine(Distribution.Root, "VERSION")).Trim() + "\n");
    }
}
