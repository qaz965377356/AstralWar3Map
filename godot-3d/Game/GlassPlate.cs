#if DEBUG
using System;
using System.IO;
using System.Threading.Tasks;
using Astral.Core;
using Godot;

namespace Astral;

// Short in-engine art review. Captures come from the real viewport before
// display presentation. They cannot diagnose cabling, VRR or panel electronics.
public partial class Arena
{
    private async void GlassPlate(string id)
    {
        var args=OS.GetCmdlineUserArgs();
        bool Has(string key)=>Array.IndexOf(args,"--"+key)>=0;
        string folder=ProjectSettings.GlobalizePath("res://../Dist/Glass");
        Directory.CreateDirectory(folder);
        async Task Next() => await ToSignal(RenderingServer.Singleton,RenderingServer.SignalName.FramePostDraw);
        async Task Until(int frame)
        {
            while(Duel.Frame<frame && !Finished && !Duel.AwaitingBoon)
            {
                if (Duel.AwaitingRelic) Pick(0);
                await Next();
            }
        }
        void Snap(string label,Image? image=null)
        {
            var buffer=image ?? GetViewport().GetTexture().GetImage();
            if (buffer.SavePng($"{folder}/{id}-{label}.png")!=Error.Ok) throw new IOException(label);
            if (image==null) buffer.Dispose();
        }
        try
        {
            await Next();await Next();await Next();
            if (Has("exhibition"))
            {
                void Press(Key key)
                {
                    _UnhandledInput(new InputEventKey{Keycode=key,Pressed=true});
                    _UnhandledInput(new InputEventKey{Keycode=key,Pressed=false});
                }
                void Brace(bool hold)=>_UnhandledInput(new InputEventMouseButton{ButtonIndex=MouseButton.Right,Pressed=hold});
                void Pursue()
                {
                    var target=Duel.Closest(Duel.Position);
                    if(target==null) return;
                    var pixel=Screen(target.Position,1.13f);
                    _UnhandledInput(new InputEventMouseButton{Position=pixel,ButtonIndex=MouseButton.Left,Pressed=true});
                    _UnhandledInput(new InputEventMouseButton{Position=pixel,ButtonIndex=MouseButton.Left,Pressed=false});
                }
                foreach (var hero in new[]{Hero.CenJi,Hero.Redwing,Hero.NineTail})
                {
                    Choose(hero);
                    for(int i=0;i<43;i++) await Next();
                    inscription=Crest.Mirror;
                    Begin(true,true);
                    await Until(21);
                    if(hero==Hero.Redwing) Pursue();
                    else Press(Key.W);
                    await Until(57);
                    if(hero==Hero.Redwing) Press(Key.W);
                    await Until(117);
                    Brace(true);
                    await Until(134);
                    Brace(false);
                    await Until(158);
                    Press(Key.R);
                    await Until(220);
                    if(hero!=Hero.NineTail) Press(Key.Q);
                    await Until(238);Pursue();
                    await Until(308);
                    GD.Print($"SHOW {hero} parry={Duel.Parries} hp={Duel.Health} dealt={Duel.Targets[0].MaxHealth-Duel.Targets[0].Health}");
                }
                GetTree().Quit();return;
            }
            Choose(Has("fox") ? Hero.NineTail : Has("red") ? Hero.Redwing : Hero.CenJi);
            for (int i=0;i<25;i++) await Next();
            GD.Print($"GLASS {GetWindow().Mode} {GetWindow().Size} {GetViewport().GetTexture().GetSize()}");
            Snap("select");
            Plan();
            for(int i=0;i<17;i++) await Next();
            Snap("plan");
            inscription=Crest.Mirror;
            Begin(true,!Has("waves"));
            await Until(18); Snap("stage");
            await Until(48);
            if (Has("guard"))
            {
                await Until(108);
                _UnhandledInput(new InputEventMouseButton {ButtonIndex=MouseButton.Right,Pressed=true});
                await Until(122); Snap("ward");
                await Until(134); Snap("counter");
                _UnhandledInput(new InputEventMouseButton {ButtonIndex=MouseButton.Right,Pressed=false});
                GD.Print($"GUARD {Duel.Parries} hp {Duel.Health}");
                GetTree().Quit();
                return;
            }
            if (Has("sparks"))
            {
                request=Skill.Egret;
                await Until(58);
            }
            if (Has("burst"))
            {
                // Relative comparison of neighbouring frames. Sample the actual
                // RGBA8 pixels, including any transient holes in the effect mesh.
                byte[]? previous=null,older=null;
                using var report=new StreamWriter($"{folder}/{id}.csv");
                report.WriteLine("frame,mean,delta,large_change,pulse,center");
                int offset=Duel.Frame;
                for(int j=0;j<76;j++)
                {
                    await Next();
                    using var im=GetViewport().GetTexture().GetImage();
                    if (j is 0 or 1 or 2 or 22 or 44 or 53) Snap($"frame{j}",im);
                    var raw=im.GetData();
                    int h=im.GetHeight(),w=im.GetWidth(),channels=raw.Length/h/w;
                    long diff=0,sum=0,peak=0,centre=0,flash=0,count=0;
                    for(int y=h/12;y<11*h/12;y+=4)
                    for(int x=w/12;x<11*w/12;x+=4)
                    {
                        int k=(y*w+x)*channels+1;
                        int l=raw[k]; sum+=l; count++;
                        if (previous==null) continue;
                        int d=Math.Abs(l-previous[k]);diff+=d;
                        if(d>55) peak++;
                        if(older!=null && d>45 && Math.Abs(l-older[k])<9)
                        {
                            flash++;
                            if(x>w/3 && x<2*w/3) centre++;
                        }
                    }
                    report.WriteLine($"{Duel.Frame-offset},{sum/(double)count:F3},{diff/(double)count:F3},{peak},{flash},{centre}");
                    older=previous;previous=raw;
                }
            }
            if(!Has("sparks"))
            {
                await Until(62);
                request=Has("red") ? Skill.Dash : Skill.Frost;
                await Until(72); Snap("strike");
                await Until(91);
                request=Skill.Egret;
                await Until(106);Snap("ult");
                await Until(118);Snap("ult2");
                await Until(129);Snap("ult3");
            }
            if(!Has("waves"))
            {
                await Until(260); Snap("bats");
                await Until(283); Snap("blood");
            }
            GD.Print("GLASS END");
            GetTree().Quit();
        }
        catch(Exception e)
        {
            GD.PushError(e.ToString());
            GetTree().Quit(1);
        }
    }
}
#endif
