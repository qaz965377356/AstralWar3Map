// Lightweight local Windows entry point. Launches only the bundled build, with
// an isolated search path. No installation or changes to machine settings.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using System.Reflection;
[assembly: AssemblyTitle("Astral Spire · Scarlet Night")]
[assembly: AssemblyDescription("星穹回廊 · 红月之夜")]
[assembly: AssemblyVersion("0.2.0.0")]

internal static class Player
{
    [STAThread]
    private static int Main(string[] args)
    {
        try
        {
            string root=AppDomain.CurrentDomain.BaseDirectory;
            string runtime=Path.Combine(root,"Runtime");
            var p=new ProcessStartInfo(Path.Combine(runtime,"Godot.exe"));
            p.UseShellExecute=false;
            p.WorkingDirectory=root;
            p.CreateNoWindow=true;
            p.Arguments="--path Game --max-fps 120";
            p.EnvironmentVariables["DOTNET_ROOT"]=Path.Combine(runtime,"dotnet");
            p.EnvironmentVariables["DOTNET_ROOT_X64"]=Path.Combine(runtime,"dotnet");
            p.EnvironmentVariables["PATH"]=Path.Combine(runtime,"dotnet")+";"+p.EnvironmentVariables["PATH"];
            if (args.Length==1 && (args[0]=="--verify" || args[0]=="--fox" || args[0]=="--cen" || args[0]=="--court"))
            {
                string logDir=Path.Combine(root,"Dist");
                Directory.CreateDirectory(logDir);
                p.Arguments+=" --log-file \""+Path.Combine(logDir,"playback.log")+"\" --quit-after 19000 -- "+
                    (args[0]=="--court" ? "--verify-court" : "--verify-scarlet "+args[0]);
            }
            using (Process engine=Process.Start(p))
            {
                engine.WaitForExit();
                return engine.ExitCode;
            }
        }
        catch(Exception ex)
        {
            MessageBox.Show(ex.Message,"Astral Spire",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
