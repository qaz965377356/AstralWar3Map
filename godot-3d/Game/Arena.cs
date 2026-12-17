using Astral.Core;
using Godot;
using System.Collections.Generic;
using Map=Godot.BaseMaterial3D.TextureParam;
using V = System.Numerics.Vector2;

namespace Astral;

public partial class Arena : Node3D
{
    private sealed class Fighter
    {
        public readonly Node3D Model;
        public readonly AnimationPlayer Motion;
        public Fighter(Hero hero)
        {
            Model=GD.Load<PackedScene>($"res://Assets/{hero}Battle.glb").Instantiate<Node3D>();
            var filtered=new Dictionary<Texture2D,Texture2D>();
            foreach(var node in Model.FindChildren("*","MeshInstance3D",true,false))
            {
                var mesh=((MeshInstance3D)node).Mesh;
                for(int i=0;i<mesh.GetSurfaceCount();i++)
                {
                    if (mesh.SurfaceGetMaterial(i) is not StandardMaterial3D mat) continue;
                    // Keep the baked creases. The directional lights provide highlights.
                    mat.VertexColorUseAsAlbedo=true;
                    mat.MetallicSpecular=mat.Metallic>.25f ? .38f : .15f;
                    bool face=mat.ResourceName is "rose porcelain" or "face";
                    mat.DisableReceiveShadows=face;
                    mat.EmissionEnergyMultiplier=face ? .72f : .32f;
                    // Uncompressed embedded GLB images can lack mip levels. Build each
                    // chain once, sharing it between all cloth panels and hair strands.
                    foreach(var slot in new[]{Map.Albedo,Map.Emission,Map.Normal,Map.Roughness})
                    {
                        var tex=mat.GetTexture(slot);
                        if (tex==null) continue;
                        if (!filtered.TryGetValue(tex,out var result))
                        {
                            using var image=tex.GetImage();
                            result=tex;
                            if (!image.HasMipmaps() && image.GenerateMipmaps(slot==Map.Normal)==Error.Ok)
                                result=ImageTexture.CreateFromImage(image);
                            filtered.Add(tex,result);
                        }
                        mat.SetTexture(slot,result);
                    }
                }
            }
            Motion=(AnimationPlayer)Model.FindChildren("*","AnimationPlayer",true,false)[0];
            foreach(string name in new[]{"Idle","Walk","Run","Guard"})
                Motion.GetAnimation(name).LoopMode=Animation.LoopModeEnum.Linear;
        }

        public void Play(string name, bool restart=false, float speed=1)
        {
            if (!restart && Motion.CurrentAnimation==name && Motion.IsPlaying()) return;
            if (restart && Motion.CurrentAnimation==name) Motion.Stop();
            Motion.Play(name,.063,speed);
        }
    }

    public static StandardMaterial3D Paint(Color c, float glow=0) => new()
    {
        AlbedoColor=c, Roughness=.52f, EmissionEnabled=glow>0, Emission=c, EmissionEnergyMultiplier=glow
    };

    private readonly Camera3D camera=new() { Current=true, Far=110 };
    private readonly CameraAttributesPractical portraitLens=new()
    {
        DofBlurFarEnabled=true, DofBlurFarDistance=5.1f, DofBlurFarTransition=9, DofBlurAmount=.046f
    };
    private readonly OmniLight3D fill=new()
    {
        Position=new(.22f,1.78f,1.26f), LightColor=new("ffdfc9"),
        LightEnergy=1.18f, LightSpecular=.12f, OmniRange=2.15f
    };
    private readonly Effects fx=new();
    private readonly Node3D field=new();
    private readonly Hud hud=new();
    private readonly Fighter[] cast=new Fighter[2];
    private readonly Node3D[] beacons=new Node3D[6];
    private Fighter Actor => cast[(int)Duel.Character];
    private Skill request;
    private int actionUntil;
    private float zoom=1;
    private bool dragging, waitRelease;
    internal Duel Duel { get; private set; }=new(true);
    internal bool Choosing { get; private set; }=true;
    internal bool Paused { get; private set; }
    internal bool Finished => Duel.Health==0 || Duel.Won;
    internal string CurrentClip => Actor.Motion.CurrentAnimation;
    internal Vector2 TargetLabel(int i) => camera.UnprojectPosition(
        beacons[i].Position + Vector3.Up*(Duel.Targets[i].Boss?2.47f:1.33f));

    public override void _Ready()
    {
        AddChild(new Court());
        AddChild(camera);
        AddChild(fill);
        AddChild(fx);
        AddChild(field);
        for(int i=0;i<beacons.Length;i++)
        {
            beacons[i]=Court.Beacon(Duel.Targets[i].Boss);
            field.AddChild(beacons[i]);
        }
        foreach(Hero hero in System.Enum.GetValues<Hero>())
        {
            var fighter=cast[(int)hero]=new Fighter(hero);
            AddChild(fighter.Model);
        }
        var layer=new CanvasLayer();
        AddChild(layer);
        hud.Arena=this;
        layer.AddChild(hud);
        Choose(Hero.CenJi);
#if DEBUG
        if(System.Array.IndexOf(OS.GetCmdlineUserArgs(),"--verify-court")>=0)
            AddChild(new CourtCheck());
#endif
    }

    private void Choose(Hero hero)
    {
        Choosing=true;
        dragging=false;
        Reset(hero);
        camera.Attributes=portraitLens;
        camera.Fov=30;
        camera.Position=new(-.84f,.90f,4.74f);
        camera.LookAt(new(-.84f,.96f,0));
        Actor.Model.Rotation=new(0,-.19f,0);
        hud.QueueRedraw();
    }

    private void Begin()
    {
        Choosing=dragging=false;
        Reset(Duel.Character);
        camera.Attributes=null;
        camera.Fov=38;
        Sync(false,false);
    }

    private void Reset(Hero hero)
    {
        Duel.Emitted-=OnCue;
        Duel=new Duel(true,hero);
        Duel.Emitted+=OnCue;
        request=Skill.None;
        actionUntil=0;
        Paused=false;
        waitRelease=Input.IsMouseButtonPressed(MouseButton.Left);
        fill.Visible=Choosing;
        field.Visible=!Choosing;
        fx.Clear();
        fx.Accent=hero==Hero.CenJi ? new("69e3ff") : new("ff729e");
        foreach(var f in cast)
        {
            f.Motion.Stop();
            f.Model.Visible=f==Actor;
        }
        Actor.Motion.SpeedScale=1;
        Actor.Model.Position=Vector3.Zero;
        Actor.Play("Idle",true);
        hud.QueueRedraw();
    }

    public override void _Notification(int what)
    {
        if (what!=NotificationApplicationFocusOut || !IsNodeReady()) return;
        dragging=false;
        if (!Choosing && !Finished) Pause(true);
    }

    private void Pause(bool paused)
    {
        Paused=paused;
        request=Skill.None;
        Actor.Motion.SpeedScale=paused ? 0 : 1;
        hud.QueueRedraw();
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (Choosing)
        {
            if(e is InputEventKey {Pressed:true,Echo:false} key)
            {
                switch(key.Keycode)
                {
                    case Key.Key1: Choose(Hero.CenJi); break;
                    case Key.Key2: Choose(Hero.Redwing); break;
                    case Key.A: case Key.D: case Key.Left: case Key.Right: case Key.Up: case Key.Down:
                        Choose(Duel.Character==Hero.CenJi ? Hero.Redwing : Hero.CenJi); break;
                    case Key.Enter: case Key.Space: Begin(); break;
                }
            }
            if(e is InputEventMouseButton {ButtonIndex:MouseButton.Left} button)
            {
                dragging=false;
                if (!button.Pressed) return;
                switch(hud.Hit(button.Position))
                {
                    case 0: Choose(Hero.CenJi); break;
                    case 1: Choose(Hero.Redwing); break;
                    case 2: Begin(); break;
                    default: dragging=true; break;
                }
            }
            if(e is InputEventMouseMotion mouse)
            {
                if(dragging) Actor.Model.RotateY(mouse.Relative.X*.012f);
                hud.Hover(mouse.Position);
            }
            return;
        }
        if (e is InputEventKey { Pressed:true, Echo:false } k)
        {
            if (k.Keycode==Key.Tab) { Choose(Duel.Character); return; }
            if (k.Keycode==Key.Enter) { Begin(); return; }
            if (k.Keycode==Key.Escape && !Finished) { Pause(!Paused); return; }
            if (Paused || Finished) return;
            request=k.Keycode switch
            {
                Key.Q=>Skill.Dash, Key.E=>Skill.Guard, Key.F=>Skill.Frost,
                Key.R=>Skill.Egret, Key.Space=>Skill.Dodge, Key.J=>Skill.Cut, _=>request
            };
        }
        if (!Paused && !Finished && e is InputEventMouseButton { Pressed:true } wheel)
        {
            int step=wheel.ButtonIndex switch { MouseButton.WheelUp=>-1,MouseButton.WheelDown=>1,_=>0 };
            zoom=Mathf.Clamp(zoom+.1f*step,.65f,1.25f);
        }
        if (e is InputEventMouseButton { ButtonIndex:MouseButton.Left } b)
        {
            if(!b.Pressed) waitRelease=false;
            else if(!Paused && !Finished && !waitRelease) request=Skill.Cut;
        }
    }

    public override void _PhysicsProcess(double delta)
    {
        if (Choosing || Paused || Finished) return;
        int Down(Key key)=>Input.IsPhysicalKeyPressed(key)?1:0;
        V move=new(Down(Key.D)-Down(Key.A),Down(Key.S)-Down(Key.W));
        bool walk=Input.IsKeyPressed(Key.Shift);
        bool auto=Input.IsPhysicalKeyPressed(Key.J);
        if (!Input.IsMouseButtonPressed(MouseButton.Left)) waitRelease=false;
        if(request==Skill.None && (auto || (!waitRelease && Input.IsMouseButtonPressed(MouseButton.Left))))
            request=Skill.Cut;

        var mouse=GetViewport().GetMousePosition();
        var p=new Plane(Vector3.Up,0).IntersectsRay(camera.ProjectRayOrigin(mouse),camera.ProjectRayNormal(mouse));
        var aim=p.HasValue ? new V(p.Value.X,p.Value.Z)-Duel.Position : Duel.Facing;
        if (auto && request==Skill.Cut)
        {
            float best=float.MaxValue;
            foreach(var t in Duel.Targets)
            {
                var to=t.Position-Duel.Position;
                if(t.Health<=0 || to.LengthSquared()>=best) continue;
                best=to.LengthSquared();
                aim=to;
            }
        }
        else if (move!=V.Zero && request is Skill.None or Skill.Dodge) aim=move;
        fx.Tick(Duel.Frame+1);
        var previous=Duel.Position;
        Duel.Step(new(move,aim,request,walk));
        request=Skill.None;
        Sync(move!=V.Zero && V.DistanceSquared(previous,Duel.Position)>.000001f,walk);
    }

    private void OnCue(Effect cue)
    {
        fx.Play(cue);
        if (cue.Kind is Cue.Cut or Cue.Frost or Cue.Ring or Cue.Dash)
        {
            int frames=cue.Kind==Cue.Cut ? Duel.CutFrames : 20;
            actionUntil=Duel.Frame+frames;
            Actor.Play("Slash",true,20f/frames);
        }
        else if(cue.Kind==Cue.Dodge)
        {
            actionUntil=Duel.Frame+23;
            Actor.Play("Dodge",true,42f/23);
        }
        else if(cue.Kind==Cue.Guard) actionUntil=0;
    }

    private void Sync(bool moving,bool walk)
    {
        var pos=Duel.Position;
        Actor.Model.Position=new(pos.X,0,pos.Y);
        Actor.Model.Rotation=new(0,Mathf.Atan2(Duel.Facing.X,Duel.Facing.Y),0);
        if (Duel.Guarding) Actor.Play("Guard");
        else if(Duel.Frame>=actionUntil) Actor.Play(!moving ? "Idle" : walk ? "Walk" : "Run");
        var focus=Actor.Model.Position*.74f+Vector3.Up*.46f;
        camera.Position=focus+new Vector3(0,11.6f,8.9f)*zoom;
        camera.LookAt(focus);
        for(int i=0;i<beacons.Length;i++)
        {
            var t=Duel.Targets[i];
            var n=beacons[i];
            n.Position=new(t.Position.X,0,t.Position.Y);
            n.Visible=t.Health>0;
            n.Rotation=new(0,Duel.Frame*.009f,0);
        }
        if (Finished)
        {
            fx.Clear();
            Actor.Motion.SpeedScale=0;
        }
        hud.QueueRedraw();
    }
}
