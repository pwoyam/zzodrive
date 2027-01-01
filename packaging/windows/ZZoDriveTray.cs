// Native Windows system-tray wrapper for zzoDrive (no Python GUI toolkit needed).
//
// Build (on Windows, with the .NET Framework csc.exe that ships with Windows):
//   csc /target:winexe /out:zzoDriveTray.exe packaging\windows\ZZoDriveTray.cs /reference:System.Windows.Forms.dll
//
// Put zzoDriveTray.exe next to the PyInstaller `zzodrive.exe` build (or in the
// same folder as it) and run it. It starts the bundled server if one is not
// already listening, lives in the notification area, auto-mounts the drive as
// a network drive (\wsl / net use) and lets the user open the dashboard,
// copy the WebDAV URL, restart the server or quit. The "Start with Windows"
// entry writes a shortcut to the per-user Startup folder.
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace ZzoDriveTray
{
    static class Program
    {
        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new TrayContext());
        }
    }

    public sealed class TrayContext : ApplicationContext
    {
        const string AutoMountKey = @"Software\ZZoDrive";
        const string AutoMountValue = "AutoMount";
        const string DriveLetter = "Z";
        const int DefaultPort = 8765;
        const int ScanUpper = 8790;

        readonly NotifyIcon _tray;
        readonly Control _invoker = new Control();
        readonly ToolStripMenuItem _statusItem = new ToolStripMenuItem("Starting…");
        readonly ToolStripMenuItem _openItem = new ToolStripMenuItem("Open dashboard");
        readonly ToolStripMenuItem _copyUrlItem = new ToolStripMenuItem("Copy URL");
        readonly ToolStripMenuItem _copyDavItem = new ToolStripMenuItem("Copy WebDAV URL");
        readonly ToolStripMenuItem _mountItem = new ToolStripMenuItem("Mount drive");
        readonly ToolStripMenuItem _autoMountItem = new ToolStripMenuItem("Auto-mount on start");
        readonly ToolStripMenuItem _startupItem = new ToolStripMenuItem("Start with Windows");
        readonly ToolStripMenuItem _restartItem = new ToolStripMenuItem("Restart server");
        readonly ToolStripMenuItem _quitItem = new ToolStripMenuItem("Quit");

        Process _server;
        bool _ownsServer;
        int _port = DefaultPort;

        public TrayContext()
        {
            _tray = new NotifyIcon
            {
                Icon = CreateIcon(),
                Text = "zzoDrive",
                Visible = true,
                ContextMenuStrip = BuildMenu(),
            };
            _tray.DoubleClick += (s, e) => OpenDashboard();

            var existing = FindServerPort();
            if (existing.HasValue)
            {
                _port = existing.Value;
                _ownsServer = false;
                UpdateMenu();
                if (AutoMountEnabled) AutoMountIfNeeded();
                if (!OpenDashboardOnly()) _tray.ShowBalloonTip(2000, "zzoDrive", "Dashboard not responding yet", ToolTipIcon.Warning);
            }
            else
            {
                StartServer();
            }
        }

        ContextMenuStrip BuildMenu()
        {
            var menu = new ContextMenuStrip();
            _statusItem.Enabled = false;
            menu.Items.Add(_statusItem);
            menu.Items.Add(new ToolStripSeparator());
            _openItem.Click += (s, e) => OpenDashboard();
            menu.Items.Add(_openItem);
            _copyUrlItem.Click += (s, e) => CopyText(Url());
            menu.Items.Add(_copyUrlItem);
            _copyDavItem.Click += (s, e) => CopyText(DavUrl());
            menu.Items.Add(_copyDavItem);
            menu.Items.Add(new ToolStripSeparator());
            _mountItem.Click += (s, e) => MountDrive(true);
            menu.Items.Add(_mountItem);
            _autoMountItem.CheckOnClick = true;
            _autoMountItem.Checked = AutoMountEnabled;
            _autoMountItem.Click += (s, e) => SetAutoMount(_autoMountItem.Checked);
            menu.Items.Add(_autoMountItem);
            _startupItem.CheckOnClick = true;
            _startupItem.Checked = StartupEnabled;
            _startupItem.Click += (s, e) => SetStartup(_startupItem.Checked);
            menu.Items.Add(_startupItem);
            _restartItem.Click += (s, e) => RestartServer();
            menu.Items.Add(_restartItem);
            menu.Items.Add(new ToolStripSeparator());
            _quitItem.Click += (s, e) => ExitApp();
            menu.Items.Add(_quitItem);
            return menu;
        }

        static Icon CreateIcon()
        {
            using (var bmp = new Bitmap(32, 32))
            using (var g = Graphics.FromImage(bmp))
            {
                g.Clear(Color.Transparent);
                using (var brush = new SolidBrush(Color.FromArgb(10, 111, 224)))
                    g.FillEllipse(brush, 1, 1, 30, 30);
                using (var font = new Font("Segoe UI", 15, FontStyle.Bold))
                using (var text = new SolidBrush(Color.White))
                    g.DrawString("z", font, text, 7, 3);
                return Icon.FromHandle(bmp.GetHicon());
            }
        }

        string Url() { return "http://127.0.0.1:" + _port + "/"; }

        string DavUrl() { return "http://127.0.0.1:" + _port + "/dav/"; }

        bool AutoMountEnabled
        {
            get
            {
                using (var k = Registry.CurrentUser.OpenSubKey(AutoMountKey))
                {
                    if (k == null) return true;
                    var v = k.GetValue(AutoMountValue);
                    if (v == null) return true;
                    return Convert.ToInt32(v) != 0;
                }
            }
        }

        void SetAutoMount(bool on)
        {
            using (var k = Registry.CurrentUser.CreateSubKey(AutoMountKey))
                k.SetValue(AutoMountValue, on ? 1 : 0, RegistryValueKind.DWord);
            _autoMountItem.Checked = AutoMountEnabled;
        }

        string StartupShortcutPath()
        {
            return Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.Startup),
                "zzoDriveTray.lnk");
        }

        bool StartupEnabled { get { return File.Exists(StartupShortcutPath()); } }

        void SetStartup(bool on)
        {
            var path = StartupShortcutPath();
            try
            {
                if (!on)
                {
                    if (File.Exists(path)) File.Delete(path);
                }
                else
                {
                    var exe = Application.ExecutablePath;
                    var ps = "try{$w=New-Object -ComObject WScript.Shell;$s=$w.CreateShortcut('" +
                             path.Replace("'", "''") + "');$s.TargetPath='" + exe.Replace("'", "''") +
                             "';$s.WorkingDirectory='" + Path.GetDirectoryName(exe).Replace("'", "''") +
                             "';$s.Save()}catch{}";
                    RunHidden("powershell", "-NoProfile -ExecutionPolicy Bypass -Command \"" + ps + "\"");
                }
            }
            catch (Exception ex)
            {
                _tray.ShowBalloonTip(2000, "zzoDrive", "Could not update startup shortcut: " + ex.Message, ToolTipIcon.Warning);
            }
            _startupItem.Checked = StartupEnabled;
        }

        string ServerExe()
        {
            var dir = Path.GetDirectoryName(Application.ExecutablePath);
            var local = Path.Combine(dir, "zzodrive.exe");
            if (File.Exists(local)) return local;
            var sub = Path.Combine(dir, "zzodrive", "zzodrive.exe");
            if (File.Exists(sub)) return sub;
            return local;
        }

        void StartServer()
        {
            var exe = ServerExe();
            _statusItem.Text = "Starting server…";
            if (!File.Exists(exe))
            {
                _statusItem.Text = "Server not found";
                _tray.ShowBalloonTip(4000, "zzoDrive", "Could not find zzodrive.exe next to zzoDriveTray.exe.", ToolTipIcon.Error);
                return;
            }
            try
            {
                var psi = new ProcessStartInfo(exe, "--port " + DefaultPort + " --no-browser")
                {
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    WorkingDirectory = Path.GetDirectoryName(exe),
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                };
                _server = Process.Start(psi);
                _ownsServer = true;
                if (_server != null)
                {
                    _server.OutputDataReceived += (s, e) => { };
                    _server.ErrorDataReceived += (s, e) => { };
                    _server.BeginOutputReadLine();
                    _server.BeginErrorReadLine();
                    _server.Exited += (s, e) =>
                    {
                        if (_ownsServer) BeginInvokeSafe(() => { _statusItem.Text = "Server stopped"; UpdateMenu(); });
                    };
                    _server.EnableRaisingEvents = true;
                }
                StartWatcher();
            }
            catch (Exception ex)
            {
                _statusItem.Text = "Server failed to start";
                _tray.ShowBalloonTip(4000, "zzoDrive", "Failed to start server: " + ex.Message, ToolTipIcon.Error);
            }
        }

        void StartWatcher()
        {
            var t = new Thread(() =>
            {
                var deadline = DateTime.UtcNow.AddSeconds(30);
                while (DateTime.UtcNow < deadline)
                {
                    var p = FindServerPort();
                    if (p.HasValue)
                    {
                        _port = p.Value;
                        BeginInvokeSafe(() =>
                        {
                            UpdateMenu();
                            if (AutoMountEnabled) AutoMountIfNeeded();
                        });
                        return;
                    }
                    Thread.Sleep(500);
                }
                BeginInvokeSafe(() => { _statusItem.Text = "Server not reachable"; UpdateMenu(); });
            });
            t.IsBackground = true;
            t.Start();
        }

        void BeginInvokeSafe(Action action)
        {
            try
            {
                if (_invoker.InvokeRequired) _invoker.BeginInvoke(action);
                else action();
            }
            catch { }
        }

        void UpdateMenu()
        {
            _statusItem.Text = "zzoDrive — " + Url();
            _autoMountItem.Checked = AutoMountEnabled;
            _startupItem.Checked = StartupEnabled;
        }

        void OpenDashboard()
        {
            try { Process.Start(new ProcessStartInfo(Url()) { UseShellExecute = true }); } catch { }
        }

        bool OpenDashboardOnly()
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create(Url() + "api/stats");
                req.Timeout = 2000;
                using (var resp = (HttpWebResponse)req.GetResponse())
                    return (int)resp.StatusCode == 200;
            }
            catch { return false; }
        }

        void CopyText(string text)
        {
            try { Clipboard.SetText(text); } catch { }
        }

        void MountDrive(bool showErrors)
        {
            var letter = DriveLetter + ":";
            try
            {
                if (Directory.Exists(letter + "\\"))
                {
                    if (!IsZzoDriveMount(letter)) { }
                    else { if (showErrors) _tray.ShowBalloonTip(1500, "zzoDrive", "Drive already mounted at " + letter, ToolTipIcon.Info); return; }
                }
                if (Directory.Exists(letter + "\\"))
                {
                    RunHidden("net", "use " + letter + " /delete /y");
                }
                var result = RunHiddenCapture("net", "use " + letter + " \\\\127.0.0.1@" + _port + "\\DavWWWRoot /persistent:no");
                if (!Directory.Exists(letter + "\\"))
                {
                    RunHidden("cmd", "/c start \"\" explorer.exe " + DavUrl());
                    if (showErrors)
                        _tray.ShowBalloonTip(3000, "zzoDrive", "Opening " + letter + ":\\WebDAV via Explorer…", ToolTipIcon.Info);
                }
                else if (showErrors)
                    _tray.ShowBalloonTip(1500, "zzoDrive", "Mounted at " + letter, ToolTipIcon.Info);
            }
            catch (Exception ex)
            {
                if (showErrors) _tray.ShowBalloonTip(3000, "zzoDrive", "Mount failed: " + ex.Message, ToolTipIcon.Warning);
            }
        }

        void AutoMountIfNeeded()
        {
            if (!AutoMountEnabled) return;
            var t = new Thread(() => MountDrive(false));
            t.IsBackground = true; t.Start();
        }

        bool IsZzoDriveMount(string letter)
        {
            try
            {
                var psi = new ProcessStartInfo("cmd.exe", "/c dir " + letter + "\\ >nul 2>&1")
                { UseShellExecute = false, CreateNoWindow = true };
                using (var p = Process.Start(psi)) { p.WaitForExit(3000); return p.ExitCode == 0; }
            }
            catch { return false; }
        }

        void RestartServer()
        {
            try
            {
                if (_ownsServer && _server != null && !_server.HasExited) _server.Kill();
            }
            catch { }
            var existing = FindServerPort();
            if (!existing.HasValue) StartServer();
            else { _port = existing.Value; UpdateMenu(); }
        }

        void ExitApp()
        {
            try
            {
                if (_ownsServer && _server != null && !_server.HasExited) _server.Kill();
            }
            catch { }
            _tray.Visible = false;
            _tray.Dispose();
            Application.Exit();
        }

        static bool RunHidden(string file, string args)
        {
            try
            {
                var psi = new ProcessStartInfo(file, args)
                { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true };
                using (var p = Process.Start(psi))
                {
                    p.WaitForExit(15000);
                    return p.ExitCode == 0;
                }
            }
            catch { return false; }
        }

        static string RunHiddenCapture(string file, string args)
        {
            try
            {
                var psi = new ProcessStartInfo(file, args)
                { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true };
                using (var p = Process.Start(psi))
                {
                    var output = p.StandardOutput.ReadToEnd() + p.StandardError.ReadToEnd();
                    p.WaitForExit(15000);
                    return output;
                }
            }
            catch (Exception ex) { return ex.Message; }
        }

        static int? FindServerPort()
        {
            var props = IPGlobalProperties.GetIPGlobalProperties();
            var listeners = props.GetActiveTcpListeners();
            for (int port = DefaultPort; port <= ScanUpper; port++)
            {
                bool listening = false;
                foreach (var ep in listeners)
                    if (ep.Port == port && IPAddress.IsLoopback(ep.Address)) { listening = true; break; }
                if (!listening) continue;
                try
                {
                    var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/api/stats");
                    req.Timeout = 800;
                    using (var resp = (HttpWebResponse)req.GetResponse())
                    {
                        var sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8);
                        var body = sr.ReadToEnd();
                        if (body.Contains("total_size") && body.Contains("count")) return port;
                    }
                }
                catch { }
            }
            return null;
        }
    }
}
