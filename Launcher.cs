using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("CSP 笔刷管理器")]
[assembly: AssemblyProduct("CSP Brush Manager")]

internal static class Launcher
{
    private const string Title = "CSP 笔刷管理器";
    private static readonly string[] AppTitles = {
        "CSP 笔刷管理器",
        "CSP Brush Manager",
        "CSP ブラシマネージャー",
        "CSP ブラシマネージャ",
        "CSP 브러시 관리자",
        "CSP 브러시 매니저"
    };
    private static readonly string[] LoadingTitles = {
        "正在打开笔刷库",
        "Opening brush library",
        "ブラシライブラリを開いています",
        "ブラシライブラリを読み込み中",
        "브러시 라이브러리 여는 중",
        "브러시 라이브러리를 여는 중"
    };
    private static readonly string Home = AppDomain.CurrentDomain.BaseDirectory;

    private static bool IsAppTitle(string text)
    {
        if (String.IsNullOrEmpty(text)) return false;
        foreach (string item in AppTitles)
            if (text.IndexOf(item, StringComparison.Ordinal) >= 0) return true;
        return false;
    }

    private static bool IsLoadingTitle(string text)
    {
        if (String.IsNullOrEmpty(text)) return false;
        foreach (string item in LoadingTitles)
            if (text.StartsWith(item, StringComparison.Ordinal)) return true;
        return false;
    }
    private static readonly string Marker = Distribution.MarkerFor(Home);
    private static readonly StringBuilder Diagnostics = new StringBuilder();

    private const int WM_DESTROY = 0x0002;
    private const int WM_CLOSE = 0x0010;
    private const int WM_CANCELMODE = 0x001F;
    private const int WM_GETMINMAXINFO = 0x0024;
    private const int WM_NCCALCSIZE = 0x0083;
    private const int WM_NCHITTEST = 0x0084;
    private const int WM_NCLBUTTONDOWN = 0x00A1;
    private const int WM_LBUTTONUP = 0x0202;
    private const int WM_DPICHANGED = 0x02E0;
    private const int VK_LBUTTON = 0x01;
    private const int HTCAPTION = 2;
    private const int HTLEFT = 10;
    private const int HTRIGHT = 11;
    private const int HTTOP = 12;
    private const int HTTOPLEFT = 13;
    private const int HTTOPRIGHT = 14;
    private const int HTBOTTOM = 15;
    private const int HTBOTTOMLEFT = 16;
    private const int HTBOTTOMRIGHT = 17;
    private const int DWMWA_USE_IMMERSIVE_DARK_MODE = 20;
    private const int DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19;
    private const int DWMWA_WINDOW_CORNER_PREFERENCE = 33;
    private const int DWMWA_BORDER_COLOR = 34;
    private const int DWMWCP_ROUND = 2;
    private const uint MONITOR_DEFAULTTONEAREST = 2;
    private const uint SWP_NOSIZE = 0x0001;
    private const uint SWP_NOMOVE = 0x0002;
    private const uint SWP_NOZORDER = 0x0004;
    private const uint SWP_NOACTIVATE = 0x0010;
    private const uint SWP_FRAMECHANGED = 0x0020;

    private delegate bool WindowCallback(IntPtr window, IntPtr ignored);

    [StructLayout(LayoutKind.Sequential)]
    private struct RECT
    {
        public int Left;
        public int Top;
        public int Right;
        public int Bottom;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct POINT
    {
        public int X;
        public int Y;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct MINMAXINFO
    {
        public POINT ptReserved;
        public POINT ptMaxSize;
        public POINT ptMaxPosition;
        public POINT ptMinTrackSize;
        public POINT ptMaxTrackSize;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct NCCALCSIZE_PARAMS
    {
        public RECT rgrc0;
        public RECT rgrc1;
        public RECT rgrc2;
        public IntPtr lppos;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct MONITORINFO
    {
        public int cbSize;
        public RECT rcMonitor;
        public RECT rcWork;
        public uint dwFlags;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct MARGINS
    {
        public int cxLeftWidth;
        public int cxRightWidth;
        public int cyTopHeight;
        public int cyBottomHeight;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct WebViewColor
    {
        public byte A;
        public byte R;
        public byte G;
        public byte B;
    }

    [DllImport("user32.dll")] private static extern bool EnumWindows(WindowCallback callback, IntPtr ignored);
    [DllImport("user32.dll")] private static extern bool EnumChildWindows(IntPtr parent, WindowCallback callback, IntPtr ignored);
    [DllImport("user32.dll")] private static extern bool IsWindowVisible(IntPtr window);
    [DllImport("user32.dll")] private static extern bool IsWindow(IntPtr window);
    [DllImport("user32.dll")] private static extern bool IsIconic(IntPtr window);
    [DllImport("user32.dll")] private static extern bool IsZoomed(IntPtr window);
    [DllImport("user32.dll")] private static extern short GetAsyncKeyState(int vKey);
    [DllImport("user32.dll")] private static extern bool GetClientRect(IntPtr window, out RECT rect);
    [DllImport("user32.dll")] private static extern bool ShowWindowAsync(IntPtr window, int cmd);
    [DllImport("user32.dll")] private static extern bool SetForegroundWindow(IntPtr window);
    [DllImport("user32.dll")] private static extern bool ReleaseCapture();
    [DllImport("user32.dll")] private static extern IntPtr SendMessage(IntPtr window, int msg, IntPtr wParam, IntPtr lParam);
    [DllImport("user32.dll")] private static extern bool PostMessageW(IntPtr window, uint msg, IntPtr wParam, IntPtr lParam);
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr window, out uint pid);
    [DllImport("user32.dll")] private static extern IntPtr MonitorFromWindow(IntPtr window, uint flags);
    [DllImport("user32.dll")] private static extern IntPtr MonitorFromPoint(POINT pt, uint flags);
    [DllImport("user32.dll")] private static extern bool GetMonitorInfo(IntPtr monitor, ref MONITORINFO info);
    [DllImport("user32.dll")] private static extern bool SetWindowPos(IntPtr window, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] private static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] private static extern bool SetProcessDpiAwarenessContext(IntPtr value);
    [DllImport("user32.dll")] private static extern uint GetDpiForWindow(IntPtr window);
    [DllImport("user32.dll")] private static extern uint GetDpiForSystem();
    [DllImport("shcore.dll")] private static extern int GetDpiForMonitor(IntPtr monitor, int dpiType, out uint dpiX, out uint dpiY);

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
    [DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(IntPtr window, int attr, ref int value, int size);
    [DllImport("dwmapi.dll")]
    private static extern int DwmExtendFrameIntoClientArea(IntPtr window, ref MARGINS margins);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr LoadLibrary(string path);
    [DllImport("kernel32.dll", CharSet = CharSet.Ansi, ExactSpelling = true, SetLastError = true)]
    private static extern IntPtr GetProcAddress(IntPtr module, string procName);

    [UnmanagedFunctionPointer(CallingConvention.StdCall, CharSet = CharSet.Unicode)]
    private delegate int CreateEnvInternalFn(
        [MarshalAs(UnmanagedType.I1)] bool checkRunningInstance,
        int runtimeType,
        [MarshalAs(UnmanagedType.LPWStr)] string userDataFolder,
        IntPtr environmentOptions,
        ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler handler);

    [ComImport, Guid("4E8A3389-C9D8-4BD2-B6B5-124FEE6CC14D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler
    {
        [PreserveSig]
        int Invoke(int errorCode, ICoreWebView2Environment createdEnvironment);
    }

    [ComImport, Guid("B96D755E-0319-4E92-A296-23436F46A1FC"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2Environment
    {
        [PreserveSig]
        int CreateCoreWebView2Controller(IntPtr parentWindow, ICoreWebView2CreateCoreWebView2ControllerCompletedHandler handler);
    }

    [ComImport, Guid("6C4819F3-C9B7-4260-8127-C9F5BDE7F68C"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2CreateCoreWebView2ControllerCompletedHandler
    {
        [PreserveSig]
        int Invoke(int errorCode, ICoreWebView2Controller createdController);
    }

    [ComImport, Guid("4D00C0D1-9434-4EB6-8078-8697A560334F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2Controller
    {
        [PreserveSig] int get_IsVisible(out int isVisible);
        [PreserveSig] int put_IsVisible(int isVisible);
        [PreserveSig] int get_Bounds(out RECT bounds);
        [PreserveSig] int put_Bounds(RECT bounds);
        [PreserveSig] int get_ZoomFactor(out double zoomFactor);
        [PreserveSig] int put_ZoomFactor(double zoomFactor);
        [PreserveSig] int add_ZoomFactorChanged(IntPtr handler, out long token);
        [PreserveSig] int remove_ZoomFactorChanged(long token);
        [PreserveSig] int SetBoundsAndZoomFactor(RECT bounds, double zoomFactor);
        [PreserveSig] int MoveFocus(int reason);
        [PreserveSig] int add_MoveFocusRequested(IntPtr handler, out long token);
        [PreserveSig] int remove_MoveFocusRequested(long token);
        [PreserveSig] int add_GotFocus(IntPtr handler, out long token);
        [PreserveSig] int remove_GotFocus(long token);
        [PreserveSig] int add_LostFocus(IntPtr handler, out long token);
        [PreserveSig] int remove_LostFocus(long token);
        [PreserveSig] int add_AcceleratorKeyPressed(IntPtr handler, out long token);
        [PreserveSig] int remove_AcceleratorKeyPressed(long token);
        [PreserveSig] int get_ParentWindow(out IntPtr parentWindow);
        [PreserveSig] int put_ParentWindow(IntPtr parentWindow);
        [PreserveSig] int NotifyParentWindowPositionChanged();
        [PreserveSig] int Close();
        [PreserveSig] int get_CoreWebView2(out ICoreWebView2 coreWebView2);
    }

    [ComImport, Guid("C979903E-D4CA-4228-92EB-47EE3FA96EAB"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2Controller2
    {
        [PreserveSig] int get_IsVisible(out int isVisible);
        [PreserveSig] int put_IsVisible(int isVisible);
        [PreserveSig] int get_Bounds(out RECT bounds);
        [PreserveSig] int put_Bounds(RECT bounds);
        [PreserveSig] int get_ZoomFactor(out double zoomFactor);
        [PreserveSig] int put_ZoomFactor(double zoomFactor);
        [PreserveSig] int add_ZoomFactorChanged(IntPtr handler, out long token);
        [PreserveSig] int remove_ZoomFactorChanged(long token);
        [PreserveSig] int SetBoundsAndZoomFactor(RECT bounds, double zoomFactor);
        [PreserveSig] int MoveFocus(int reason);
        [PreserveSig] int add_MoveFocusRequested(IntPtr handler, out long token);
        [PreserveSig] int remove_MoveFocusRequested(long token);
        [PreserveSig] int add_GotFocus(IntPtr handler, out long token);
        [PreserveSig] int remove_GotFocus(long token);
        [PreserveSig] int add_LostFocus(IntPtr handler, out long token);
        [PreserveSig] int remove_LostFocus(long token);
        [PreserveSig] int add_AcceleratorKeyPressed(IntPtr handler, out long token);
        [PreserveSig] int remove_AcceleratorKeyPressed(long token);
        [PreserveSig] int get_ParentWindow(out IntPtr parentWindow);
        [PreserveSig] int put_ParentWindow(IntPtr parentWindow);
        [PreserveSig] int NotifyParentWindowPositionChanged();
        [PreserveSig] int Close();
        [PreserveSig] int get_CoreWebView2(out ICoreWebView2 coreWebView2);
        [PreserveSig] int get_DefaultBackgroundColor(out WebViewColor color);
        [PreserveSig] int put_DefaultBackgroundColor(WebViewColor color);
    }

    [ComImport, Guid("97D418D5-A426-4E49-A151-E1A10F327D9E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2Controller4
    {
        [PreserveSig] int _c03(); [PreserveSig] int _c04(); [PreserveSig] int _c05(); [PreserveSig] int _c06();
        [PreserveSig] int _c07(); [PreserveSig] int _c08(); [PreserveSig] int _c09(); [PreserveSig] int _c10();
        [PreserveSig] int _c11(); [PreserveSig] int _c12(); [PreserveSig] int _c13(); [PreserveSig] int _c14();
        [PreserveSig] int _c15(); [PreserveSig] int _c16(); [PreserveSig] int _c17(); [PreserveSig] int _c18();
        [PreserveSig] int _c19(); [PreserveSig] int _c20(); [PreserveSig] int _c21(); [PreserveSig] int _c22();
        [PreserveSig] int _c23(); [PreserveSig] int _c24(); [PreserveSig] int _c25();
        [PreserveSig] int _c26(); [PreserveSig] int _c27();
        [PreserveSig] int _c28(); [PreserveSig] int _c29(); [PreserveSig] int _c30(); [PreserveSig] int _c31();
        [PreserveSig] int _c32(); [PreserveSig] int _c33(); [PreserveSig] int _c34(); [PreserveSig] int _c35();
        [PreserveSig] int get_AllowExternalDrop(out int allow);
        [PreserveSig] int put_AllowExternalDrop(int allow);
    }

    [ComImport, Guid("E562E4F0-D7FA-43AC-8D71-C05150499F00"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2Settings
    {
        [PreserveSig] int get_IsScriptEnabled(out int enabled);
        [PreserveSig] int put_IsScriptEnabled(int enabled);
        [PreserveSig] int get_IsWebMessageEnabled(out int enabled);
        [PreserveSig] int put_IsWebMessageEnabled(int enabled);
        [PreserveSig] int get_AreDefaultScriptDialogsEnabled(out int enabled);
        [PreserveSig] int put_AreDefaultScriptDialogsEnabled(int enabled);
        [PreserveSig] int get_IsStatusBarEnabled(out int enabled);
        [PreserveSig] int put_IsStatusBarEnabled(int enabled);
        [PreserveSig] int get_AreDevToolsEnabled(out int enabled);
        [PreserveSig] int put_AreDevToolsEnabled(int enabled);
        [PreserveSig] int get_AreDefaultContextMenusEnabled(out int enabled);
        [PreserveSig] int put_AreDefaultContextMenusEnabled(int enabled);
        [PreserveSig] int get_AreHostObjectsAllowed(out int allowed);
        [PreserveSig] int put_AreHostObjectsAllowed(int allowed);
        [PreserveSig] int get_IsZoomControlEnabled(out int enabled);
        [PreserveSig] int put_IsZoomControlEnabled(int enabled);
        [PreserveSig] int get_IsBuiltInErrorPageEnabled(out int enabled);
        [PreserveSig] int put_IsBuiltInErrorPageEnabled(int enabled);
    }

    [ComImport, Guid("0F99A40C-E962-4207-9E92-E3D542EFF849"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2WebMessageReceivedEventArgs
    {
        [PreserveSig] int get_Source([MarshalAs(UnmanagedType.LPWStr)] out string source);
        [PreserveSig] int get_WebMessageAsJson([MarshalAs(UnmanagedType.LPWStr)] out string json);
        [PreserveSig] int TryGetWebMessageAsString([MarshalAs(UnmanagedType.LPWStr)] out string message);
    }

    [ComImport, Guid("57213F19-00E6-49FA-8E07-898EA01ECBD2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2WebMessageReceivedEventHandler
    {
        [PreserveSig] int Invoke(ICoreWebView2 sender, ICoreWebView2WebMessageReceivedEventArgs args);
    }

    [ComImport, Guid("34ACB11C-FC37-4418-9132-F9C21D1EAFB9"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2NewWindowRequestedEventArgs
    {
        [PreserveSig] int get_Uri([MarshalAs(UnmanagedType.LPWStr)] out string uri);
        [PreserveSig] int put_NewWindow(ICoreWebView2 newWindow);
        [PreserveSig] int get_NewWindow(out ICoreWebView2 newWindow);
        [PreserveSig] int put_Handled(int handled);
        [PreserveSig] int get_Handled(out int handled);
    }

    [ComImport, Guid("D4C185FE-C81C-4989-97AF-2D3FA7AB5651"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2NewWindowRequestedEventHandler
    {
        [PreserveSig] int Invoke(ICoreWebView2 sender, ICoreWebView2NewWindowRequestedEventArgs args);
    }

    [ComImport, Guid("F5F2B923-953E-4042-9F95-F3A118E1AFD4"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2DocumentTitleChangedEventHandler
    {
        [PreserveSig] int Invoke(ICoreWebView2 sender, IntPtr args);
    }

    [ComImport, Guid("5C19E9E0-092F-486B-AFFA-CA8231913039"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2WindowCloseRequestedEventHandler
    {
        [PreserveSig] int Invoke(ICoreWebView2 sender, IntPtr args);
    }

    [ComImport, Guid("76ECEACB-0462-4D94-AC83-423A6793775E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ICoreWebView2
    {
        [PreserveSig] int get_Settings(out ICoreWebView2Settings settings);
        [PreserveSig] int get_Source([MarshalAs(UnmanagedType.LPWStr)] out string uri);
        [PreserveSig] int Navigate([MarshalAs(UnmanagedType.LPWStr)] string uri);
        [PreserveSig] int NavigateToString([MarshalAs(UnmanagedType.LPWStr)] string html);
        [PreserveSig] int _s07(); [PreserveSig] int _s08();
        [PreserveSig] int _s09(); [PreserveSig] int _s10();
        [PreserveSig] int _s11(); [PreserveSig] int _s12();
        [PreserveSig] int _s13(); [PreserveSig] int _s14();
        [PreserveSig] int _s15(); [PreserveSig] int _s16();
        [PreserveSig] int _s17(); [PreserveSig] int _s18();
        [PreserveSig] int _s19(); [PreserveSig] int _s20();
        [PreserveSig] int _s21(); [PreserveSig] int _s22();
        [PreserveSig] int _s23(); [PreserveSig] int _s24();
        [PreserveSig] int _s25(); [PreserveSig] int _s26();
        [PreserveSig] int _s27(); [PreserveSig] int _s28();
        [PreserveSig] int _s29(); [PreserveSig] int _s30();
        [PreserveSig] int _s31();
        [PreserveSig] int PostWebMessageAsJson([MarshalAs(UnmanagedType.LPWStr)] string json);
        [PreserveSig] int PostWebMessageAsString([MarshalAs(UnmanagedType.LPWStr)] string text);
        [PreserveSig] int add_WebMessageReceived(ICoreWebView2WebMessageReceivedEventHandler handler, out long token);
        [PreserveSig] int remove_WebMessageReceived(long token);
        [PreserveSig] int _s36(); [PreserveSig] int _s37();
        [PreserveSig] int _s38(); [PreserveSig] int _s39();
        [PreserveSig] int _s40(); [PreserveSig] int _s41();
        [PreserveSig] int _s42(); [PreserveSig] int _s43();
        [PreserveSig] int add_NewWindowRequested(ICoreWebView2NewWindowRequestedEventHandler handler, out long token);
        [PreserveSig] int remove_NewWindowRequested(long token);
        [PreserveSig] int add_DocumentTitleChanged(ICoreWebView2DocumentTitleChangedEventHandler handler, out long token);
        [PreserveSig] int remove_DocumentTitleChanged(long token);
        [PreserveSig] int get_DocumentTitle([MarshalAs(UnmanagedType.LPWStr)] out string title);
        [PreserveSig] int _s49(); [PreserveSig] int _s50();
        [PreserveSig] int _s51(); [PreserveSig] int _s52();
        [PreserveSig] int _s53(); [PreserveSig] int _s54();
        [PreserveSig] int _s55();
        [PreserveSig] int add_WindowCloseRequested(ICoreWebView2WindowCloseRequestedEventHandler handler, out long token);
    }

    private static void EnableDpiAwareness()
    {
        try
        {
            if (SetProcessDpiAwarenessContext(new IntPtr(-4))) return;
        }
        catch (EntryPointNotFoundException) { }
        catch (DllNotFoundException) { }
        try { SetProcessDPIAware(); } catch { }
    }

    private static uint GetDpiAtPoint(Point pt)
    {
        try
        {
            IntPtr mon = MonitorFromPoint(new POINT { X = pt.X, Y = pt.Y }, MONITOR_DEFAULTTONEAREST);
            if (mon != IntPtr.Zero)
            {
                uint x, y;
                if (GetDpiForMonitor(mon, 0, out x, out y) == 0 && x >= 96 && x <= 480)
                    return x;
            }
        }
        catch { }
        try
        {
            uint sys = GetDpiForSystem();
            if (sys >= 96 && sys <= 480) return sys;
        }
        catch { }
        return 96;
    }

    private static void ApplyFrameDwm(IntPtr hwnd, bool dark, Color border)
    {
        try
        {
            int on = dark ? 1 : 0;
            if (DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ref on, sizeof(int)) != 0)
                DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE_OLD, ref on, sizeof(int));
            int pref = DWMWCP_ROUND;
            DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ref pref, sizeof(int));
            // Windows 11 also draws a one-pixel DWM edge outside the resize gutter.
            int colorRef = ColorTranslator.ToWin32(border);
            DwmSetWindowAttribute(hwnd, DWMWA_BORDER_COLOR, ref colorRef, sizeof(int));
        }
        catch { }
    }

    private static Icon CreateAppIcon()
    {
        try { return Icon.ExtractAssociatedIcon(Application.ExecutablePath); }
        catch { return null; }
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

    private static string FindEmbeddedWebViewDll()
    {
        string[] roots = {
            Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
            Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)
        };
        string[] apps = {
            @"Microsoft\EdgeWebView\Application",
            @"Microsoft\Edge\Application"
        };
        foreach (string app in apps)
        {
            Version bestVersion = null;
            string bestDll = null;
            foreach (string root in roots)
            {
                if (String.IsNullOrEmpty(root)) continue;
                string dir = Path.Combine(root, app);
                if (!Directory.Exists(dir)) continue;
                try
                {
                    foreach (string sub in Directory.GetDirectories(dir))
                    {
                        string name = Path.GetFileName(sub);
                        Version v;
                        if (!Version.TryParse(name, out v)) continue;
                        string dll = Path.Combine(sub, @"EBWebView\x64\EmbeddedBrowserWebView.dll");
                        if (File.Exists(dll) && (bestVersion == null || v > bestVersion))
                        {
                            bestVersion = v;
                            bestDll = dll;
                        }
                    }
                }
                catch { }
            }
            if (bestDll != null) return bestDll;
        }
        return null;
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

    private sealed class FramelessHostForm : Form,
        ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler,
        ICoreWebView2CreateCoreWebView2ControllerCompletedHandler,
        ICoreWebView2WebMessageReceivedEventHandler,
        ICoreWebView2NewWindowRequestedEventHandler,
        ICoreWebView2DocumentTitleChangedEventHandler,
        ICoreWebView2WindowCloseRequestedEventHandler
    {
        private readonly Process _service;
        private readonly string _address;
        private readonly string _profile;
        private readonly CreateEnvInternalFn _createEnv;
        private readonly int _timeoutMs;
        private readonly Stopwatch _startupTimer = Stopwatch.StartNew();
        private readonly Task<string> _updateRequest;
        private readonly System.Windows.Forms.Timer _watch;
        private ICoreWebView2Environment _environment;
        private ICoreWebView2Controller _controller;
        private ICoreWebView2 _webView;
        private bool _markerTagged;
        private bool _closingForUpdate;
        private bool _lastMaximized;
        private bool _darkFrame = true;
        private Color _frameEdge = Color.FromArgb(66, 68, 74);
        private Color _webBackground = Color.FromArgb(34, 35, 38);
        public bool Ready;
        public string FailureReason;
        public Exception FatalError;

        public FramelessHostForm(Process service, string address, string profile, CreateEnvInternalFn createEnv, int timeoutMs)
        {
            _service = service;
            _address = address;
            _profile = profile;
            _createEnv = createEnv;
            _timeoutMs = timeoutMs;
            _updateRequest = service.StandardOutput.ReadLineAsync();

            Point cursor = Cursor.Position;
            Rectangle area = Screen.FromPoint(cursor).WorkingArea;
            uint dpi = GetDpiAtPoint(cursor);
            double scale = dpi / 96.0;
            int margin = (int)Math.Round(32 * scale);
            int width = Math.Min((int)Math.Round(1280 * scale), Math.Max(360, area.Width - margin));
            int height = Math.Min((int)Math.Round(840 * scale), Math.Max(320, area.Height - margin));
            int left = area.Left + Math.Max(0, (area.Width - width) / 2);
            int top = area.Top + Math.Max(0, (area.Height - height) / 2);

            Text = "正在打开笔刷库";
            StartPosition = FormStartPosition.Manual;
            Bounds = new Rectangle(left, top, width, height);
            FormBorderStyle = FormBorderStyle.Sizable;
            BackColor = Color.FromArgb(43, 44, 48);
            DoubleBuffered = true;
            ResizeRedraw = true;
            Icon appIcon = CreateAppIcon();
            if (appIcon != null) Icon = appIcon;

            _watch = new System.Windows.Forms.Timer();
            _watch.Interval = 150;
            _watch.Tick += OnWatchTick;
            _watch.Start();
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            ApplyFrameDwm(Handle, _darkFrame, _frameEdge);
            try
            {
                MARGINS m = new MARGINS { cxLeftWidth = 1, cxRightWidth = 1, cyTopHeight = 1, cyBottomHeight = 1 };
                DwmExtendFrameIntoClientArea(Handle, ref m);
            }
            catch { }
            SetWindowPos(Handle, IntPtr.Zero, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED);
        }

        protected override void OnShown(EventArgs e)
        {
            base.OnShown(e);
            try
            {
                int hr = _createEnv(true, 0, _profile, IntPtr.Zero, this);
                if (hr < 0)
                {
                    FailAndClose("WebView2 初始化失败 (0x" + hr.ToString("x8") + ")");
                }
            }
            catch (Exception ex)
            {
                FailAndClose("WebView2 启动异常: " + ex.Message);
            }
        }

        private void FailAndClose(string reason)
        {
            if (FailureReason == null) FailureReason = reason;
            if (!IsDisposed) Close();
        }

        private void OnWatchTick(object sender, EventArgs e)
        {
            if (_service.HasExited)
            {
                FatalError = ServiceError("本地服务已意外退出，请关闭管理器窗口并重新启动。");
                Close();
                return;
            }
            if (!Ready && _webView != null)
            {
                string currentTitle;
                if (_webView.get_DocumentTitle(out currentTitle) >= 0 && !String.IsNullOrEmpty(currentTitle))
                    MarkTitle(currentTitle);
            }
            if (!Ready && _startupTimer.ElapsedMilliseconds >= _timeoutMs)
            {
                FailAndClose("浏览器未能载入管理器界面。");
                return;
            }
            if (Ready && !_closingForUpdate && _updateRequest.IsCompleted &&
                _updateRequest.Result == "restart-for-update" &&
                GetProp(Handle, Marker) != IntPtr.Zero)
            {
                _closingForUpdate = true;
                Close();
            }
        }

        private void MarkTitle(string title)
        {
            Text = title;
            if (!Ready && IsAppTitle(title))
            {
                Ready = true;
                if (!_markerTagged)
                {
                    SetProp(Handle, Marker, new IntPtr(1));
                    _markerTagged = true;
                }
                Launcher.Activate(Handle);
                PostWindowState();
            }
        }

        int ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler.Invoke(int errorCode, ICoreWebView2Environment createdEnvironment)
        {
            if (IsDisposed) return 0;
            if (errorCode < 0 || createdEnvironment == null)
            {
                FailAndClose("WebView2 环境创建失败 (0x" + errorCode.ToString("x8") + ")");
                return 0;
            }
            _environment = createdEnvironment;
            int hr = _environment.CreateCoreWebView2Controller(Handle, this);
            if (hr < 0)
                FailAndClose("WebView2 控制器创建失败 (0x" + hr.ToString("x8") + ")");
            return 0;
        }

        int ICoreWebView2CreateCoreWebView2ControllerCompletedHandler.Invoke(int errorCode, ICoreWebView2Controller createdController)
        {
            if (IsDisposed) return 0;
            if (errorCode < 0 || createdController == null)
            {
                FailAndClose("WebView2 视图创建失败 (0x" + errorCode.ToString("x8") + ")");
                return 0;
            }
            _controller = createdController;
            UpdateWebBackground();
            try
            {
                ICoreWebView2Controller4 c4 = _controller as ICoreWebView2Controller4;
                if (c4 != null)
                {
                    int cur;
                    if (c4.get_AllowExternalDrop(out cur) == 0 && (cur == 0 || cur == 1))
                        c4.put_AllowExternalDrop(0);
                }
            }
            catch { }

            _controller.put_IsVisible(1);
            UpdateWebViewBounds();

            ICoreWebView2 view;
            if (_controller.get_CoreWebView2(out view) < 0 || view == null)
            {
                FailAndClose("无法取得 WebView2 实例。");
                return 0;
            }
            _webView = view;

            ICoreWebView2Settings settings;
            if (_webView.get_Settings(out settings) >= 0 && settings != null)
            {
                settings.put_IsScriptEnabled(1);
                settings.put_IsWebMessageEnabled(1);
                settings.put_IsStatusBarEnabled(0);
                settings.put_AreDefaultContextMenusEnabled(0);
                settings.put_IsZoomControlEnabled(0);
            }

            long token;
            _webView.add_WebMessageReceived(this, out token);
            _webView.add_NewWindowRequested(this, out token);
            _webView.add_DocumentTitleChanged(this, out token);
            _webView.add_WindowCloseRequested(this, out token);
            _webView.Navigate(_address);
            return 0;
        }

        int ICoreWebView2DocumentTitleChangedEventHandler.Invoke(ICoreWebView2 sender, IntPtr args)
        {
            if (IsDisposed || sender == null) return 0;
            string title;
            if (sender.get_DocumentTitle(out title) >= 0 && !String.IsNullOrEmpty(title))
                MarkTitle(title);
            return 0;
        }

        int ICoreWebView2NewWindowRequestedEventHandler.Invoke(ICoreWebView2 sender, ICoreWebView2NewWindowRequestedEventArgs args)
        {
            if (args != null) args.put_Handled(1);
            return 0;
        }

        int ICoreWebView2WindowCloseRequestedEventHandler.Invoke(ICoreWebView2 sender, IntPtr args)
        {
            if (!IsDisposed) Close();
            return 0;
        }

        int ICoreWebView2WebMessageReceivedEventHandler.Invoke(ICoreWebView2 sender, ICoreWebView2WebMessageReceivedEventArgs args)
        {
            if (IsDisposed || args == null) return 0;
            string source;
            if (args.get_Source(out source) < 0 || String.IsNullOrEmpty(source) ||
                !source.StartsWith(_address, StringComparison.Ordinal))
                return 0;

            string msg;
            if (args.TryGetWebMessageAsString(out msg) < 0 || String.IsNullOrEmpty(msg))
                return 0;

            string cmd = msg;
            // Never run modal window operations synchronously inside a WebView2 COM callback.
            BeginInvoke((MethodInvoker)delegate { HandleWindowCommand(cmd); });
            return 0;
        }

        private void UpdateWebBackground()
        {
            try
            {
                ICoreWebView2Controller2 c2 = _controller as ICoreWebView2Controller2;
                if (c2 != null)
                    c2.put_DefaultBackgroundColor(new WebViewColor {
                        A = 255, R = _webBackground.R, G = _webBackground.G, B = _webBackground.B
                    });
            }
            catch (COMException) { }
        }

        private void ApplyFrameTheme(string message)
        {
            // Use the renderer's resolved CSS tokens, including live previews and system changes.
            var match = System.Text.RegularExpressions.Regex.Match(message,
                @"\Awin:theme:(light|dark):#([0-9a-fA-F]{6}):#([0-9a-fA-F]{6}):#([0-9a-fA-F]{6})\z");
            if (!match.Success) return;
            _darkFrame = match.Groups[1].Value == "dark";
            BackColor = ColorTranslator.FromHtml("#" + match.Groups[2].Value);
            _webBackground = ColorTranslator.FromHtml("#" + match.Groups[3].Value);
            _frameEdge = ColorTranslator.FromHtml("#" + match.Groups[4].Value);
            UpdateWebBackground();
            ApplyFrameDwm(Handle, _darkFrame, _frameEdge);
            Invalidate();
        }

        private void HandleWindowCommand(string msg)
        {
            if (IsDisposed || !IsHandleCreated) return;
            if (msg.StartsWith("win:theme:", StringComparison.Ordinal))
            {
                ApplyFrameTheme(msg);
                return;
            }
            if (msg.StartsWith("win:title:", StringComparison.Ordinal))
            {
                string title = msg.Substring("win:title:".Length).Trim();
                if (title.Length > 0 && title.Length <= 200 && title.IndexOfAny(new[] { '\r', '\n', '\0' }) < 0)
                    MarkTitle(title);
                return;
            }
            switch (msg)
            {
                case "win:ready":
                    PostWindowState();
                    break;
                case "win:min":
                    WindowState = FormWindowState.Minimized;
                    break;
                case "win:max":
                    WindowState = WindowState == FormWindowState.Maximized
                        ? FormWindowState.Normal
                        : FormWindowState.Maximized;
                    UpdateWebViewBounds();
                    PostWindowState();
                    break;
                case "win:close":
                    Close();
                    break;
                case "win:drag":
                    BeginNcDrag(HTCAPTION);
                    break;
            }
        }

        private void ResetChildInput()
        {
            if (IsDisposed || !IsHandleCreated) return;
            if ((GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0) return;
            EnumChildWindows(Handle, delegate(IntPtr child, IntPtr unused) {
                PostMessageW(child, WM_CANCELMODE, IntPtr.Zero, IntPtr.Zero);
                PostMessageW(child, WM_LBUTTONUP, IntPtr.Zero, IntPtr.Zero);
                return true;
            }, IntPtr.Zero);
        }

        private void BeginNcDrag(int hitTest)
        {
            if (IsDisposed || !IsHandleCreated) return;
            if (hitTest != HTCAPTION && WindowState == FormWindowState.Maximized) return;
            if ((GetAsyncKeyState(VK_LBUTTON) & 0x8000) == 0) return;
            ReleaseCapture();
            SendMessage(Handle, WM_NCLBUTTONDOWN, new IntPtr(hitTest), IntPtr.Zero);
            ResetChildInput();
        }

        private void PostWindowState()
        {
            if (_webView == null || IsDisposed) return;
            bool max = WindowState == FormWindowState.Maximized;
            _lastMaximized = max;
            _webView.PostWebMessageAsJson("{\"type\":\"win\",\"maximized\":" + (max ? "true" : "false") + "}");
        }

        private int ResizePad()
        {
            if (WindowState == FormWindowState.Maximized) return 0;
            uint dpi = 96;
            try { if (IsHandleCreated) dpi = GetDpiForWindow(Handle); } catch { }
            if (dpi < 96) dpi = 96;
            return Math.Max(4, (int)Math.Round(3.5 * dpi / 96.0));
        }

        private void UpdateWebViewBounds()
        {
            if (_controller == null || IsDisposed || WindowState == FormWindowState.Minimized) return;
            RECT rc;
            if (!GetClientRect(Handle, out rc))
            {
                Rectangle c = ClientRectangle;
                rc = new RECT { Left = 0, Top = 0, Right = Math.Max(0, c.Width), Bottom = Math.Max(0, c.Height) };
            }
            int pad = ResizePad();
            RECT bounds = new RECT {
                Left = pad,
                Top = pad,
                Right = Math.Max(pad, rc.Right - pad),
                Bottom = Math.Max(pad, rc.Bottom - pad)
            };
            _controller.put_Bounds(bounds);
            _controller.NotifyParentWindowPositionChanged();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            if (WindowState == FormWindowState.Maximized) return;
            using (Pen border = new Pen(_frameEdge, 1f))
            {
                e.Graphics.DrawRectangle(border, 0, 0, Math.Max(0, ClientSize.Width - 1), Math.Max(0, ClientSize.Height - 1));
            }
        }

        protected override void OnResize(EventArgs e)
        {
            base.OnResize(e);
            UpdateWebViewBounds();
            bool max = WindowState == FormWindowState.Maximized;
            if (max != _lastMaximized) PostWindowState();
        }

        protected override void OnMove(EventArgs e)
        {
            base.OnMove(e);
            if (_controller != null && !IsDisposed)
                _controller.NotifyParentWindowPositionChanged();
        }

        protected override void OnActivated(EventArgs e)
        {
            base.OnActivated(e);
            if (_controller != null && !IsDisposed)
                _controller.MoveFocus(0);
        }

        protected override void WndProc(ref Message m)
        {
            if (m.Msg == WM_NCHITTEST && WindowState != FormWindowState.Maximized)
            {
                int sx = unchecked((short)((long)m.LParam & 0xFFFF));
                int sy = unchecked((short)(((long)m.LParam >> 16) & 0xFFFF));
                Point pt = PointToClient(new Point(sx, sy));
                int pad = ResizePad() + 2;
                int corner = Math.Max(14, pad * 3);
                bool l = pt.X < pad, r = pt.X >= ClientSize.Width - pad;
                bool t = pt.Y < pad, b = pt.Y >= ClientSize.Height - pad;
                if ((l && pt.Y < corner) || (t && pt.X < corner)) { m.Result = (IntPtr)HTTOPLEFT; return; }
                if ((r && pt.Y < corner) || (t && pt.X >= ClientSize.Width - corner)) { m.Result = (IntPtr)HTTOPRIGHT; return; }
                if ((l && pt.Y >= ClientSize.Height - corner) || (b && pt.X < corner)) { m.Result = (IntPtr)HTBOTTOMLEFT; return; }
                if ((r && pt.Y >= ClientSize.Height - corner) || (b && pt.X >= ClientSize.Width - corner)) { m.Result = (IntPtr)HTBOTTOMRIGHT; return; }
                if (t) { m.Result = (IntPtr)HTTOP; return; }
                if (b) { m.Result = (IntPtr)HTBOTTOM; return; }
                if (l) { m.Result = (IntPtr)HTLEFT; return; }
                if (r) { m.Result = (IntPtr)HTRIGHT; return; }
            }
            if (m.Msg == WM_DPICHANGED && m.LParam != IntPtr.Zero)
            {
                RECT rc = (RECT)Marshal.PtrToStructure(m.LParam, typeof(RECT));
                SetWindowPos(Handle, IntPtr.Zero, rc.Left, rc.Top, rc.Right - rc.Left, rc.Bottom - rc.Top,
                    SWP_NOZORDER | SWP_NOACTIVATE);
                UpdateWebViewBounds();
                m.Result = IntPtr.Zero;
                return;
            }
            if (m.Msg == WM_NCCALCSIZE && m.WParam != IntPtr.Zero)
            {
                if (IsZoomed(Handle))
                {
                    IntPtr mon = MonitorFromWindow(Handle, MONITOR_DEFAULTTONEAREST);
                    MONITORINFO info = new MONITORINFO();
                    info.cbSize = Marshal.SizeOf(typeof(MONITORINFO));
                    if (mon != IntPtr.Zero && GetMonitorInfo(mon, ref info))
                    {
                        NCCALCSIZE_PARAMS p = (NCCALCSIZE_PARAMS)Marshal.PtrToStructure(m.LParam, typeof(NCCALCSIZE_PARAMS));
                        p.rgrc0 = info.rcWork;
                        Marshal.StructureToPtr(p, m.LParam, false);
                    }
                }
                m.Result = IntPtr.Zero;
                return;
            }
            if (m.Msg == WM_GETMINMAXINFO)
            {
                MINMAXINFO mmi = (MINMAXINFO)Marshal.PtrToStructure(m.LParam, typeof(MINMAXINFO));
                uint dpi = 96;
                try { dpi = GetDpiForWindow(Handle); } catch { }
                if (dpi < 96) dpi = 96;
                mmi.ptMinTrackSize.X = (int)(360 * dpi / 96);
                mmi.ptMinTrackSize.Y = (int)(320 * dpi / 96);
                IntPtr mon = MonitorFromWindow(Handle, MONITOR_DEFAULTTONEAREST);
                MONITORINFO info = new MONITORINFO();
                info.cbSize = Marshal.SizeOf(typeof(MONITORINFO));
                if (mon != IntPtr.Zero && GetMonitorInfo(mon, ref info))
                {
                    mmi.ptMaxPosition.X = info.rcWork.Left - info.rcMonitor.Left;
                    mmi.ptMaxPosition.Y = info.rcWork.Top - info.rcMonitor.Top;
                    mmi.ptMaxSize.X = info.rcWork.Right - info.rcWork.Left;
                    mmi.ptMaxSize.Y = info.rcWork.Bottom - info.rcWork.Top;
                }
                Marshal.StructureToPtr(mmi, m.LParam, true);
                m.Result = IntPtr.Zero;
                return;
            }
            base.WndProc(ref m);
        }

        protected override void OnFormClosed(FormClosedEventArgs e)
        {
            _watch.Stop();
            _watch.Dispose();
            if (_markerTagged && IsWindow(Handle))
            {
                RemoveProp(Handle, Marker);
                _markerTagged = false;
            }
            if (_controller != null)
            {
                try { _controller.Close(); } catch { }
                _controller = null;
            }
            _webView = null;
            _environment = null;
            base.OnFormClosed(e);
        }
    }

    private static bool TryShowWebView2(Process service, string browser, string address,
                                        string profile, int timeout, List<string> errors)
    {
        try
        {
            FileInfo edgeInfo = new FileInfo(browser);
            if (!edgeInfo.Exists || edgeInfo.Length < 4096) return false;
        }
        catch { return false; }

        string dllPath = FindEmbeddedWebViewDll();
        if (String.IsNullOrEmpty(dllPath)) return false;

        IntPtr module = LoadLibrary(dllPath);
        if (module == IntPtr.Zero) return false;

        IntPtr proc = GetProcAddress(module, "CreateWebViewEnvironmentWithOptionsInternal");
        if (proc == IntPtr.Zero) return false;

        CreateEnvInternalFn createEnv = (CreateEnvInternalFn)Marshal.GetDelegateForFunctionPointer(
            proc, typeof(CreateEnvInternalFn));

        string wvProfile = Directory.CreateDirectory(Path.Combine(profile, "wv2")).FullName;
        Application.EnableVisualStyles();
        using (FramelessHostForm form = new FramelessHostForm(service, address, wvProfile, createEnv, timeout))
        {
            Application.Run(form);
            if (form.FatalError != null) throw form.FatalError;
            if (form.Ready) return true;
            if (!String.IsNullOrEmpty(form.FailureReason))
                errors.Add("webview2 " + form.FailureReason);
            return false;
        }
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
                if (!IsAppTitle(caption.ToString())) continue;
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
            if (IsAppTitle(name)) continue;
            if (IsLoadingTitle(name) ||
                name.IndexOf(new Uri(address).Authority, StringComparison.OrdinalIgnoreCase) >= 0)
                PostMessageW(hwnd, WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
        }
    }

    private static bool TryShowApp(Process service, string browser, string address,
                                   int timeout, List<string> errors)
    {
        string name = Path.GetFileNameWithoutExtension(browser).ToLowerInvariant();
        string profileName = name == "chrome" ? ".browser-chrome" : ".browser";
        string profile = Directory.CreateDirectory(Path.Combine(Distribution.UserDirectory(Home), profileName)).FullName;
        if ((File.GetAttributes(profile) & FileAttributes.ReparsePoint) != 0)
            throw new IOException("浏览器配置目录不能指向其他目录。");

        if (name == "msedge")
        {
            int wvBefore = errors.Count;
            if (TryShowWebView2(service, browser, address, profile, timeout, errors))
                return true;
            // If WebView2 loaded Edge and timed out (e.g. renderer stalled), move on to the next candidate.
            if (errors.Count > wvBefore && errors[errors.Count - 1].IndexOf("未能载入", StringComparison.Ordinal) >= 0)
                return false;
        }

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
            // External browsers manage their own frame from the page's color scheme.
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
                        closingForUpdate = PostMessageW(window, WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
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
        EnableDpiAwareness();
        try
        {
            bool first;
            using (Mutex instance = new Mutex(true, @"Local\" + Marker, out first))
            {
                if (!first) { FocusExistingWindow(); return 0; }
                Distribution.UserDirectory(Home);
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
