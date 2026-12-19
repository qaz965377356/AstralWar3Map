using Astral.Core;
using Godot;
using System;
using V=System.Numerics.Vector2;
namespace Astral;

public partial class Arena
{
    private const string OptionsPath="user://court_controls.cfg";
    private bool clickToWalk, pointerDown, mouseBrace;
    private V destination;
    private Target? pursuit;
    private int clickTick=-200;
    private Vector2 pressPixel;
    private int toastTicks;
    private bool debugDriver;
    internal bool CursorDrive {get;private set;}=true;
    internal bool Temporal {get;private set;}
    internal string Toast { get; private set; }="";
    internal int MessageTicks=>toastTicks;
    internal int MarkerAge=>Duel.Frame-clickTick;
    internal V Waypoint=>destination;
    internal bool HasWaypoint=>CursorDrive && clickToWalk;
    internal Target? LockedFoe=>pursuit is {Health:>0} ? pursuit : Duel.Closest(Duel.Position);
    internal string SignatureKey=>CursorDrive ? "W" : "F";

    private void CancelPointer()
    {
        pointerDown=mouseBrace=clickToWalk=false;
        pursuit=null;
        clickTick=-200;
    }
    private void LoadPreferences()
    {
        Temporal=DisplayServer.ScreenGetSize(GetWindow().CurrentScreen).Y>=1800;
        var opts=new ConfigFile();
        if(opts.Load(OptionsPath)==Error.Ok)
        {
            CursorDrive=opts.GetValue("input","cursor",true).AsBool();
            Temporal=opts.GetValue("screen","temporal",Temporal).AsBool();
        }
#if DEBUG
        var args=OS.GetCmdlineUserArgs();
        debugDriver=Array.Exists(args,arg=>arg is "--verify-court" or "--verify-scarlet" || arg.StartsWith("--glass="));
        if (debugDriver)
        {
            CursorDrive=Array.Exists(args,arg=>arg=="--pointer");
            Temporal=Array.Exists(args,arg=>arg=="--taa");
        }
#endif
        GetWindow().SizeChanged+=ScaleRender;
        ApplyScreen();
    }

    private void ScaleRender()
    {
        // Size this from the physical drawable, never the 1440-wide HUD canvas.
        int pixels=GetWindow().Size.X;
        float supersample=pixels>0 ? Mathf.Clamp(1920f/pixels,1,1.36f) : 1f;
        GetViewport().Scaling3DScale=supersample;
    }

    private void SavePreferences()
    {
        if (debugDriver) return;
        var opts=new ConfigFile();
        opts.SetValue("input","cursor",CursorDrive);
        opts.SetValue("screen","temporal",Temporal);
        opts.Save(OptionsPath);
    }

    private void ApplyScreen()
    {
        var vp=GetViewport();
        // The normal path maintains zero history across fast translucent
        // shapes. Temporal AA is optional on panels susceptible to shimmer.
        vp.Msaa3D=Temporal ? Viewport.Msaa.Disabled : Viewport.Msaa.Msaa4X;
        vp.ScreenSpaceAA=Temporal ? Viewport.ScreenSpaceAAEnum.Disabled : Viewport.ScreenSpaceAAEnum.Smaa;
        vp.UseTaa=Temporal;
        ScaleRender();
        if (!debugDriver) DisplayServer.WindowSetVsyncMode(DisplayServer.VSyncMode.Enabled);
    }

    private void Message(string text)
    {
        Toast=text; toastTicks=139;
        hud.QueueRedraw();
    }

    private bool SystemKey(InputEvent e)
    {
        if (e is not InputEventKey {Pressed:true,Echo:false} k) return false;
        if (k.Keycode==Key.F11 || (k.Keycode==Key.Enter && k.AltPressed))
        {
            var w=GetWindow();
            bool full=w.Mode is Window.ModeEnum.Fullscreen or Window.ModeEnum.ExclusiveFullscreen;
            w.Mode=full ? Window.ModeEnum.Windowed : Window.ModeEnum.Fullscreen;
            CancelPointer();
            ApplyScreen();
            Message(full ? "窗口模式" : "无边框全屏");
            return true;
        }
        if (k.Keycode==Key.F8)
        {
            Temporal=!Temporal;
            ApplyScreen();SavePreferences();
            Message(Temporal ? "时域抗锯齿   ·   F8 返回清晰模式" : "清晰模式   ·   4× MSAA + SMAA");
            return true;
        }
        if (k.Keycode!=Key.F2) return false;
        CancelPointer();
        CursorDrive=!CursorDrive;
        request=Skill.None;
        waitRelease=Input.IsMouseButtonPressed(MouseButton.Left);
        SavePreferences();
        Message(CursorDrive ? "左键移动与追击    ·    Q / W / R    ·    右键格挡" :
            "WASD 移动    ·    Q / F / R    ·    右键格挡");
        return true;
    }

    private void LeftPress(Vector2 pixel)
    {
        if (!CursorDrive)
        {
            if (request==Skill.None) request=Skill.Cut;
            return;
        }
        if (mouseBrace) return;
        float best=1.0f;
        pursuit=null;
        foreach (var foe in Duel.Targets)
        {
            if (foe.Health<=0) continue;
            // Test a projected body capsule, including the airborne wings.
            var feet=Screen(foe.Position,.13f);
            var head=Screen(foe.Position,foe.Boss ? 2.24f : 1.73f);
            var width=Screen(foe.Position+V.UnitX*(foe.Boss ? .92f : .62f),.7f).DistanceTo(Screen(foe.Position,.7f));
            float dist=pixel.DistanceTo(Geometry2D.GetClosestPointToSegment(pixel,feet,head))/Mathf.Max(32,width);
            if (dist>=best) continue;
            best=dist;
            pursuit=foe;
        }
        pointerDown=true;
        pressPixel=pixel;
        clickTick=Duel.Frame;
        clickToWalk=pursuit==null;
        if (clickToWalk) GroundClick(pixel);
    }

    private void GroundClick(Vector2 pixel)
    {
        var p=new Plane(Vector3.Up,0).IntersectsRay(camera.ProjectRayOrigin(pixel),camera.ProjectRayNormal(pixel));
        if (!p.HasValue) { clickToWalk=false;return; }
        destination=new(p.Value.X,p.Value.Z);
        if (destination.LengthSquared()>Duel.Limit*Duel.Limit)
            destination=V.Normalize(destination)*Duel.Limit;
    }

    private void DrivePointer(ref V move,ref V aim,bool auto)
    {
        if (Duel.Passing || move.LengthSquared()>.01f || mouseBrace)
        {
            clickToWalk=false;
            pursuit=null;
            return;
        }
        if (pursuit is {Health:0})
        {
            pursuit=pointerDown ? Duel.Closest(Duel.Position) : null;
        }
        if (clickToWalk)
        {
            Vector2 pixel=GetViewport().GetMousePosition();
            if (pointerDown && pixel.DistanceSquaredTo(pressPixel)>49)
                GroundClick(pixel);
            var offset=destination-Duel.Position;
            if (offset.LengthSquared()<.009f) clickToWalk=false;
            else move=V.Normalize(offset);
        }
        if (pursuit==null || auto) return;
        var to=pursuit.Position-Duel.Position;
        if (to.LengthSquared()<.0001f) return;
        aim=to;
        float reach=Duel.CutReach*.89f;
        if (to.LengthSquared()>reach*reach) move=V.Normalize(to);
        else if (request==Skill.None) request=Skill.Cut;
    }
}
