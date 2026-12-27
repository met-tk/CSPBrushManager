using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;

internal sealed class SetupWindow : Form
{
    private static readonly Color Ink = Color.FromArgb(237, 238, 241);
    private static readonly Color Dim = Color.FromArgb(178, 181, 189);
    private static readonly Color Blue = Color.FromArgb(183, 213, 255);
    private static readonly Color Red = Color.FromArgb(255, 173, 157);
    private static readonly Color Teal = Color.FromArgb(136, 213, 186);
    private readonly ToolTip tips = new ToolTip { InitialDelay = 280, ReshowDelay = 80 };
    private readonly CheckBox desktop = new CheckBox();
    private readonly Label heading, detail, note, state;
    private readonly IconButton action = new IconButton();
    private readonly bool remove;
    private bool busy, blocked;
    private int progress;
    internal bool Succeeded { get; private set; }

    [DllImport("dwmapi.dll")] private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int value, int size);

    internal SetupWindow(bool uninstall)
    {
        remove = uninstall;
        Text = Distribution.Title;
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = MinimizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        AutoScaleMode = AutoScaleMode.None;
        ClientSize = new Size(456, 206);
        DoubleBuffered = true;
        BackColor = Color.FromArgb(43, 44, 48);
        ForeColor = Ink;
        Font = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Regular, GraphicsUnit.Point);

        heading = Caption(88, 19, 348, 32, Ink);
        heading.Font = new Font(Font.FontFamily, 14, FontStyle.Bold, GraphicsUnit.Point);
        detail = Caption(88, 52, 348, 28, Dim);
        detail.Text = @"%LOCALAPPDATA%\Programs\CSPBrushManager";
        detail.AccessibleDescription = Distribution.Root;
        detail.AutoEllipsis = true;
        tips.SetToolTip(detail, Distribution.Root);

        desktop.SetBounds(27, 91, 22, 26);
        desktop.AccessibleName = "创建桌面快捷方式";
        desktop.TabIndex = 0;
        desktop.FlatStyle = FlatStyle.Standard;
        Controls.Add(desktop);
        note = Caption(50, 90, 376, 28, Ink);
        note.Text = remove ? "保留草稿、备份和设置" : desktop.AccessibleName;
        if (remove) note.Left = 25;
        else note.Click += delegate { if (desktop.Enabled) desktop.Checked = !desktop.Checked; };
        desktop.Visible = !remove;
        state = Caption(25, 140, 342, 54, Dim);
        state.BackColor = Color.Transparent;
        state.AutoEllipsis = true;
        state.AccessibleRole = AccessibleRole.StatusBar;

        action.SetBounds(379, 146, 52, 42);
        action.TabIndex = 1;
        action.Click += delegate { Proceed(); };
        action.GotFocus += delegate { if (Visible) tips.Show(action.AccessibleName, action, 0, -28, 1300); };
        action.LostFocus += delegate { tips.Hide(action); };
        Controls.Add(action);
        if (!remove) AcceptButton = action;
        try
        {
            string old = InstallEngine.Existing();
            InstallEngine.CheckVersion(old, remove, false);
            string verb = remove ? "卸载" : old == null ? "安装" : old == Distribution.Version ? "修复" : "升级至";
            heading.Text = verb + " v" + Distribution.Version;
            state.Text = old != null && old != Distribution.Version ? "当前版本  v" + old : "仅当前用户";
            if (!remove)
            {
                string path = SystemShell.ShortcutPath(true);
                desktop.Checked = File.Exists(path) && ShortcutFile.Owned(path);
            }
            string actionName = remove ? "卸载管理器并保留用户数据" : verb + " v" + Distribution.Version;
            SetAction(remove ? "remove" : "install", actionName, remove ? Red : Blue);
        }
        catch (Exception error) { Block(error.Message); }
        // The .NET Framework scales point-size fonts automatically, but not our
        // hand-painted controls. Apply the display factor once to their bounds.
        using (var graphics = CreateGraphics())
        {
            float factor = graphics.DpiX / 96f;
            if (Math.Abs(factor - 1f) > .01f)
            {
                Scale(new SizeF(factor, factor));
                ClientSize = new Size((int)Math.Round(456 * factor), (int)Math.Round(206 * factor));
            }
        }
    }

    private Label Caption(int x, int y, int w, int h, Color color)
    {
        var label = new Label { ForeColor = color, TextAlign = ContentAlignment.MiddleLeft, UseMnemonic = false };
        label.SetBounds(x, y, w, h);
        Controls.Add(label);
        return label;
    }

    private void SetAction(string glyph, string name, Color accent)
    {
        action.Glyph = glyph;
        action.AccessibleName = name;
        action.BackColor = accent;
        tips.SetToolTip(action, name);
        action.Invalidate();
    }

    private void Block(string message)
    {
        blocked = true;
        heading.Text = "未能继续";
        state.Text = message;
        state.ForeColor = Red;
        desktop.Enabled = false;
        SetAction("close", "关闭", Blue);
    }

    internal static void ShowFailure(string message)
    {
        using (var form = new SetupWindow(false))
        {
            form.Block(message);
            form.ShowDialog();
        }
    }

    private void Proceed()
    {
        if (busy) return;
        if (blocked || (Succeeded && remove)) { Close(); return; }
        if (Succeeded)
        {
            try { SystemShell.Launch(); Close(); }
            catch (Exception error) { state.Text = error.Message; state.ForeColor = Red; }
            return;
        }
        bool shortcut = desktop.Checked;
        busy = true;
        progress = 0;
        tips.Hide(action);
        state.ForeColor = Dim;
        state.Text = remove ? "正在卸载…" : "正在校验并安装…";
        action.Enabled = desktop.Enabled = false;
        var worker = new Thread(delegate()
        {
            Exception failure = null;
            try
            {
                Program.Manual(remove, shortcut, delegate(int n) {
                    BeginInvoke(new Action(delegate { progress = n; Invalidate(); }));
                });
            }
            catch (Exception error) { failure = error; }
            BeginInvoke(new Action(delegate
            {
                busy = false;
                action.Enabled = true;
                tips.SetToolTip(state, "");
                if (failure != null)
                {
                    progress = 0;
                    state.Text = failure.Message;
                    tips.SetToolTip(state, failure.Message);
                    state.ForeColor = Red;
                    desktop.Enabled = true;
                    SetAction("retry", "重试", Blue);
                }
                else
                {
                    Succeeded = true;
                    heading.Text = remove ? "卸载完成" : "已安装 v" + Distribution.Version;
                    if (remove)
                    {
                        detail.Text = @"%LOCALAPPDATA%\CSPBrushManager";
                        detail.AccessibleDescription = Distribution.Storage;
                        tips.SetToolTip(detail, Distribution.Storage);
                        note.Text = "草稿、备份和设置已保留";
                    }
                    state.Text = remove ? "" : "可以启动管理器了";
                    state.ForeColor = Teal;
                    SetAction(remove ? "done" : "launch", remove ? "完成" : "启动管理器", Teal);
                    AcceptButton = action;
                }
                action.Focus();
                Invalidate();
            }));
        });
        worker.SetApartmentState(ApartmentState.STA);
        worker.Start();
    }

    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);
        int enabled = 1;
        try { DwmSetWindowAttribute(Handle, 20, ref enabled, sizeof(int)); }
        catch (DllNotFoundException) { }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (busy) e.Cancel = true;
        base.OnFormClosing(e);
    }

    protected override bool ProcessCmdKey(ref Message msg, Keys key)
    {
        if (key == Keys.Escape && !busy) { Close(); return true; }
        return base.ProcessCmdKey(ref msg, key);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g = e.Graphics;
        float scale = ClientSize.Width / 456f;
        int side = (int)Math.Round(48 * scale);
        int inset = (int)Math.Round(24 * scale);
        g.DrawIcon(Icon, new Rectangle(inset, inset, side, side));
        g.ScaleTransform(scale, ClientSize.Height / 206f);
        using (var backdrop = new SolidBrush(Color.FromArgb(34, 35, 38))) g.FillRectangle(backdrop, 0, 130, 456, 76);
        using (var line = new SolidBrush(Color.FromArgb(24, 25, 27))) g.FillRectangle(line, 0, 129, 456, 1);
        if (progress > 0)
            using (var fill = new SolidBrush(Succeeded ? Teal : Blue)) g.FillRectangle(fill, 0, 128, progress * 4.56f, 2);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) tips.Dispose();
        base.Dispose(disposing);
    }

    private sealed class IconButton : Button
    {
        internal string Glyph;
        internal IconButton()
        {
            DoubleBuffered = true;
            Cursor = Cursors.Hand;
            UseVisualStyleBackColor = false;
            SetStyle(ControlStyles.UserPaint, true);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.ScaleTransform(Width / 52f, Height / 42f);
            g.Clear(Color.FromArgb(34, 35, 38));
            using (var shape = new GraphicsPath())
            {
                shape.AddArc(3, 3, 10, 10, 180, 90);
                shape.AddArc(39, 3, 10, 10, 270, 90);
                shape.AddArc(39, 29, 10, 10, 0, 90);
                shape.AddArc(3, 29, 10, 10, 90, 90);
                shape.CloseFigure();
                bool over = ClientRectangle.Contains(PointToClient(Cursor.Position));
                var fill = !Enabled ? Color.Gray : over ? ControlPaint.Light(BackColor, .25f) : BackColor;
                using (var brush = new SolidBrush(fill)) g.FillPath(brush, shape);
                if (Focused) using (var focus = new Pen(Color.White, 2f)) g.DrawPath(focus, shape);
            }
            g.TranslateTransform(14, 9);
            using (var p = new Pen(Color.FromArgb(33, 39, 47), 1.9f))
            {
                p.StartCap = p.EndCap = LineCap.Round;
                p.LineJoin = LineJoin.Round;
                if (Glyph == "install") {
                    g.DrawLine(p, 12, 3, 12, 15);
                    g.DrawLines(p, new[] { new Point(7, 10), new Point(12, 15), new Point(17, 10) });
                    g.DrawLines(p, new[] { new Point(4, 15), new Point(4, 20), new Point(20, 20), new Point(20, 15) });
                } else if (Glyph == "remove") {
                    g.DrawLine(p, 4, 6, 20, 6); g.DrawLine(p, 9, 3, 15, 3);
                    g.DrawLines(p, new[] { new Point(6, 6), new Point(7, 20), new Point(17, 20), new Point(18, 6) });
                    g.DrawLine(p, 10, 10, 10, 16); g.DrawLine(p, 14, 10, 14, 16);
                } else if (Glyph == "launch") {
                    g.DrawPolygon(p, new[] { new Point(7, 4), new Point(20, 12), new Point(7, 20) });
                } else if (Glyph == "done") {
                    g.DrawLines(p, new[] { new Point(4, 13), new Point(10, 18), new Point(20, 6) });
                } else if (Glyph == "retry") {
                    g.DrawArc(p, 4, 4, 16, 16, -90, 285);
                    g.DrawLines(p, new[] { new Point(3, 5), new Point(4, 11), new Point(10, 10) });
                } else {
                    g.DrawLine(p, 6, 6, 18, 18); g.DrawLine(p, 6, 18, 18, 6);
                }
            }
        }
    }
}
