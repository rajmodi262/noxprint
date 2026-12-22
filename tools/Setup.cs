// Compile with build_installer.ps1. Installs for the current user only.
using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;
using System.Drawing;
using System.Threading.Tasks;
[assembly: AssemblyTitle("NOxPrint 3.0.1 Setup")]
[assembly: AssemblyVersion("3.0.1.0")]
[assembly: AssemblyCompany("Raj Modi")]

class Setup {
    const string Name = "NOxPrint 3.0.1";
    static void Expand(string dest, IProgress<int> progress) {
        if (Directory.Exists(dest) || File.Exists(dest)) throw new IOException("This release already exists. Keep the existing installation or choose the portable ZIP.");
        string staging = dest + ".installing-" + Guid.NewGuid().ToString("N");
        Directory.CreateDirectory(staging);
        string prefix = Path.GetFullPath(staging) + Path.DirectorySeparatorChar;
        using (Stream source = Assembly.GetExecutingAssembly().GetManifestResourceStream("distribution"))
        using (ZipArchive zip = new ZipArchive(source,ZipArchiveMode.Read)) {
            int n = 0;
            foreach (ZipArchiveEntry entry in zip.Entries) {
                if (!entry.FullName.StartsWith("NOxPrint/", StringComparison.Ordinal)) throw new InvalidDataException("Unexpected directory");
                string path = Path.GetFullPath(Path.Combine(staging,entry.FullName.Substring(9)));
                if (!path.StartsWith(prefix,StringComparison.OrdinalIgnoreCase)) throw new InvalidDataException("Unexpected file");
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                using (var input = entry.Open())
                using (var output = new FileStream(path,FileMode.CreateNew,FileAccess.Write)) input.CopyTo(output);
                if (new FileInfo(path).Length != entry.Length) throw new InvalidDataException("Incomplete file");
                if (++n % 12 == 0 && progress != null) progress.Report(100*n/zip.Entries.Count);
            }
        }
        if (!File.Exists(Path.Combine(staging,"NOxPrint.exe"))) throw new IOException("Missing application");
        Directory.Move(staging,dest);
    }

    [STAThread] static int Main(string[] args) {
        // Self-test only. Never install shortcuts in this mode.
        if (args.Length==1 && args[0]=="--verify") {
            try {
                string testRoot=Path.Combine(Path.GetTempPath(),"NOxPrintCheck-"+Guid.NewGuid().ToString("N"));
                Expand(testRoot,null);
                if (!File.Exists(Path.Combine(testRoot,"START-HERE.html"))) return 3;
                if (Path.GetDirectoryName(Path.GetFullPath(testRoot))==Path.GetFullPath(Path.GetTempPath()).TrimEnd('\\')
                    && Path.GetFileName(testRoot).StartsWith("NOxPrintCheck-"))
                    Directory.Delete(testRoot,true);
                return 0;
            } catch { return 2; }
        }
        Application.EnableVisualStyles();
        var form = new Form {Text=Name+"  /  Setup",ClientSize=new Size(555,290),StartPosition=FormStartPosition.CenterScreen,
                             MaximizeBox=false,FormBorderStyle=FormBorderStyle.FixedDialog,BackColor=Color.White,Font=new Font("Segoe UI",10)};
        form.Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        var banner=new Label {Text="  NOxPrint   /   Engineering studio",Font=new Font("Segoe UI",19,FontStyle.Bold),
                             Size=new Size(555,69),BackColor=Color.FromArgb(14,34,50),ForeColor=Color.White,TextAlign=ContentAlignment.MiddleLeft};
        string dest=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","NOxPrint","3.0.1");
        var info=new Label {Location=new Point(24,87),Size=new Size(508,82),Text="Install the offline evaluation build for your Windows account and add a Start menu shortcut.\r\n\r\n"+dest};
        var bar=new ProgressBar {Location=new Point(24,179),Size=new Size(506,10)};
        var ok=new Button {Text="Install",Location=new Point(390,216),Size=new Size(139,44),BackColor=Color.Teal,ForeColor=Color.White,FlatStyle=FlatStyle.Flat};
        var cancel=new Button {Text="Cancel",Location=new Point(255,216),Size=new Size(112,44)};
        cancel.Click += (sender,e) => form.Close();
        bool installing=false;
        form.FormClosing += (sender,e) => e.Cancel=installing;
        ok.Click += async (sender,e) => {
            installing=true;
            ok.Enabled=cancel.Enabled=false;
            try {
                var progress=new Progress<int>(value=>bar.Value=value);
                info.Text="Extracting application, models and example recordings...";
                await Task.Run(()=>Expand(dest,progress));
                bar.Value=100;
                string link=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),Name+".lnk");
                if (!File.Exists(link)) {
                    dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
                    dynamic shortcut=shell.CreateShortcut(link);
                    shortcut.TargetPath=Path.Combine(dest,"NOxPrint.exe");
                    shortcut.WorkingDirectory=dest;
                    shortcut.Save();
                }
                info.Text="Installed. Open NOxPrint 3.0.1 from Start or run NOxPrint.exe in\r\n"+dest;
            } catch (Exception problem) { info.Text=problem.Message; }
            finally { installing=false; cancel.Text="Close";cancel.Enabled=true;ok.Visible=false; }
        };
        form.Controls.AddRange(new Control[]{banner,info,bar,ok,cancel});
        Application.Run(form);
        return 0;
    }
}
