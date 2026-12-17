#if DEBUG
using Godot;
using Astral.Core;
using System;
using System.Threading.Tasks;

namespace Astral;

// Opt in with play.cmd -Verify. Exercise the viewport's real input dispatch,
// animation playback, forward renderer and menu. No hooks in the simulation.
public partial class CourtCheck : Node
{
    private Arena arena=null!;
    private async Task Frames(int count)
    {
        for(int i=0;i<count;i++)await ToSignal(GetTree(),SceneTree.SignalName.PhysicsFrame);
        await ToSignal(RenderingServer.Singleton,RenderingServer.SignalName.FramePostDraw);
    }
    private static void KeyEvent(Key key,bool down) =>
        Input.ParseInputEvent(new InputEventKey { Keycode=key,PhysicalKeycode=key,Pressed=down });
    private async Task Tap(Key key)
    {
        KeyEvent(key,true);
        await Frames(2);
        KeyEvent(key,false);
        await Frames(2);
    }
    private void Check(bool result,string label)
    {
        if (!result)throw new InvalidOperationException($"{label}: {arena.CurrentClip} frame={arena.Duel.Frame} paused={arena.Paused}");
        GD.Print("PASS ",label);
    }
    private void Shot(string name)
    {
        var view=GetViewport().GetTexture().GetImage();
        var path=ProjectSettings.GlobalizePath($"res://../Dist/{name}.png");
        if (view.SavePng(path)!=Error.Ok) throw new InvalidOperationException(path);
    }
    private void Click(float x,float y,bool down)
    {
        GetViewport().PushInput(new InputEventMouseButton {
            ButtonIndex=MouseButton.Left, Position=new(x,y), Pressed=down
        },true);
    }
    public override async void _Ready()
    {
        try
        {
            arena=(Arena)GetParent();
            await Frames(32);
            Check(arena.Choosing && arena.Duel.Frame==0 && arena.CurrentClip=="Idle","menu idle");
            Shot("CenJi");
            Click(240,480,true);
            Click(240,480,false);
            await Frames(18);
            Check(arena.Duel.Character==Hero.Redwing && arena.Choosing,"click Redwing");
            Shot("Redwing");
            Click(990,430,true);
            GetViewport().PushInput(new InputEventMouseMotion {Position=new(1240,430),Relative=new(250,0)},true);
            Click(1240,430,false);
            await Frames(6);
            Shot("RedwingBack");
            Click(300,625,true);
            Click(300,625,false);
            await Frames(12);
            Check(!arena.Choosing && arena.Duel.Frame>0 && arena.CurrentClip=="Idle","enter court");
            Shot("Court");
            Click(720,286,true);
            Click(720,286,false);
            await Frames(4);
            Check(arena.CurrentClip=="Slash","left button cut");
            await Tap(Key.Enter);
            KeyEvent(Key.A,true);
            await Frames(15);
            KeyEvent(Key.A,false);
            Check(arena.Duel.Position.X<-.4f && arena.CurrentClip=="Run","Redwing run");
            Shot("Run");
            KeyEvent(Key.J,true);
            await Frames(6);
            Check(arena.CurrentClip=="Slash","Redwing slash");
            Shot("Slash");
            await Frames(21);
            KeyEvent(Key.J,false);
            Check(arena.Duel.Targets[2].Health<180 || arena.Duel.Targets[3].Health<180,"Redwing damage");
            await Tap(Key.Space);
            Check(arena.CurrentClip=="Dodge","dodge");
            await Tap(Key.Escape);
            int frozen=arena.Duel.Frame;
            await Frames(9);
            Check(arena.Paused && arena.Duel.Frame==frozen,"pause");
            await Tap(Key.Tab);
            await Tap(Key.Key1);
            Check(arena.Choosing && arena.Duel.Character==Hero.CenJi && !arena.Paused,"reselect CenJi");
            Click(990,430,true);
            GetViewport().PushInput(new InputEventMouseMotion {Position=new(1240,430),Relative=new(250,0)},true);
            Click(1240,430,false);
            await Frames(8);
            Shot("CenJiBack");
            await Tap(Key.Enter);
            KeyEvent(Key.Shift,true);
            KeyEvent(Key.S,true);
            await Frames(18);
            Check(arena.CurrentClip=="Walk" && arena.Duel.Position.Y>0,"CenJi walk");
            KeyEvent(Key.S,false);
            KeyEvent(Key.Shift,false);
            await Tap(Key.Enter);
            KeyEvent(Key.J,true);
            await Frames(7);
            KeyEvent(Key.J,false);
            Check(arena.CurrentClip=="Slash" && arena.Duel.Targets[3].Health<180,"CenJi attack");
            Shot("CenJiSlash");
            await Tap(Key.E);
            Check(arena.Duel.Guarding && arena.CurrentClip=="Guard","guard");
            await Frames(122);
            Shot("Warning");
            await Tap(Key.Enter);
            Check(arena.Duel.Frame<15 && arena.Duel.Health==100 && arena.Duel.Targets[3].Health==180,"reset");
            await Tap(Key.R);
            await Frames(56);
            Check(arena.Duel.Targets[3].Health==0,"three pulses");
            await Tap(Key.Tab);
            await Tap(Key.Key2);
            await Tap(Key.Space);
            KeyEvent(Key.D,true);
            await Frames(125);
            KeyEvent(Key.D,false);
            Check(Mathf.IsEqualApprox(arena.Duel.Position.Length(),Duel.Limit),"boundary clamp");
            Check(arena.CurrentClip=="Idle","stop at edge");
            Shot("Boundary");
            await Tap(Key.Enter);
            await Tap(Key.Q);
            Check(arena.Duel.Position.Length()>0 && arena.Duel.Cooldown(Skill.Dash)>0,"dash and cooldown");
            await Tap(Key.F);
            Check(arena.Duel.Cooldown(Skill.Frost)>0,"fan skill");
            await Tap(Key.Enter);
            await Tap(Key.R);
            KeyEvent(Key.W,true);
            await Frames(29);
            KeyEvent(Key.W,false);
            await Frames(20);
            KeyEvent(Key.J,true);
            await Frames(720);
            KeyEvent(Key.J,false);
            Check(arena.Duel.Won && arena.Duel.Health>0,"defeat all six");
            GD.Print("Last FPS sample (test limit 120): ",Engine.GetFramesPerSecond());
            Shot("Clear");
            await Tap(Key.Tab);
            Check(arena.Choosing && arena.Duel.Frame==0,"return from victory");
            GD.Print("COURT VERIFIED");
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
