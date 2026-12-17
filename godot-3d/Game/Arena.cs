using Godot;
using Astral.Core;
using V = System.Numerics.Vector2;
using System.Collections.Generic;

namespace Astral;

public partial class Arena : Node3D
{
    private Duel duel = new(true);
    private readonly Camera3D camera = new() { Fov = 38, Current = true };
    private readonly Label status = new();
    private readonly List<MeshInstance3D> targets = [];
    private readonly Effects fx = new();
    private readonly List<MeshInstance3D> markers = [];
    private Node3D hero = null!;
    private AnimationPlayer? motion;
    private Skill request;
    private int attackUntil;
    private bool paused;

    public static StandardMaterial3D Paint(Color c, float glow=0) => new()
    {
        AlbedoColor=c, Roughness=.52f, EmissionEnabled=glow>0, Emission=c, EmissionEnergyMultiplier=glow
    };

    private MeshInstance3D Prop(Mesh mesh, Vector3 p, string tint, float glow=0)
    {
        var n = new MeshInstance3D { Mesh=mesh, Position=p, MaterialOverride=Paint(new Color(tint),glow) };
        AddChild(n);
        return n;
    }

    public override void _Ready()
    {
        AddChild(new WorldEnvironment { Environment=new Godot.Environment
        {
            BackgroundMode=Godot.Environment.BGMode.Color, BackgroundColor=new("101b33"),
            AmbientLightSource=Godot.Environment.AmbientSource.Color, AmbientLightColor=new("dbeaff"),
            AmbientLightEnergy=.63f
        }});
        AddChild(new DirectionalLight3D { RotationDegrees=new(-52,-35,0), LightColor=new("ffefdc"),
            LightEnergy=1.35f, ShadowEnabled=true });
        AddChild(new DirectionalLight3D { RotationDegrees=new(-32,158,0), LightColor=new("9ad8ff"), LightEnergy=.52f });
        AddChild(camera);
        AddChild(fx);
        BuildCourt();
        hero=GD.Load<PackedScene>("res://Assets/CenJi.glb").Instantiate<Node3D>();
        AddChild(hero);
        foreach (var n in hero.FindChildren("*","AnimationPlayer",true,false))
            if (n is AnimationPlayer player) { motion=player; break; }
        var hud = new CanvasLayer();
        hud.AddChild(status);
        status.Position=new(25,18);
        status.AddThemeFontSizeOverride("font_size",20);
        status.AddThemeConstantOverride("outline_size",6);
        status.AddThemeColorOverride("font_outline_color",Colors.Black);
        AddChild(hud);
        Reset();
    }

    private void BuildCourt()
    {
        Prop(new CylinderMesh { TopRadius=10, BottomRadius=10, Height=.6f, RadialSegments=96 },
            new(0,-.3f,0),"34465e");
        foreach (var r in new[]{1.45f,1.53f,5.95f,6.04f,9f,9.55f})
            Prop(new TorusMesh{InnerRadius=r-.018f,OuterRadius=r+.018f,Rings=128,RingSegments=6},
                Vector3.Zero,r>8 ? "e2b879" : "668194");
        for (int i=0;i<24;i++)
        {
            float a=i*Mathf.Tau/24;
            var dir=new Vector3(Mathf.Sin(a),0,Mathf.Cos(a));
            Prop(new BoxMesh { Size=new(.03f,.018f,4.4f) },dir*3.74f,"536982").Rotation=new(0,a,0);
            Prop(new BoxMesh { Size=new(.26f,.025f,.26f) },dir*9.25f,"dfbd81").Rotation=new(0,a+.785f,0);
            if (i%2 != 0) continue;
            var foot=dir*9.75f;
            Prop(new CylinderMesh { TopRadius=.25f, BottomRadius=.32f, Height=.95f, RadialSegments=8 },
                foot+Vector3.Up*.475f,"18263b");
            Prop(new SphereMesh { Radius=.225f,Height=.58f },foot+Vector3.Up*1.14f,"71e6ea",1.4f);
        }
    }

    private void Reset()
    {
        duel.Emitted-=OnCue;
        duel=new Duel(true);
        duel.Emitted+=OnCue;
        fx.Clear();
        request=Skill.None;
        attackUntil=0;
        paused=false;
        if (motion!=null) { motion.Stop(); motion.SpeedScale=1; }
        foreach (var t in targets) t.QueueFree();
        foreach (var m in markers) m.QueueFree();
        targets.Clear();
        markers.Clear();
        foreach (var t in duel.Targets)
        {
            var actor=Prop(new CylinderMesh { TopRadius=.27f, BottomRadius=.38f, Height=1.35f, RadialSegments=6 },
                Vector3.Zero,t.Boss ? "fa865d" : "6b4277");
            if (t.Boss) actor.Scale=new(2,1.6f,2);
            targets.Add(actor);
            markers.Add(Prop(new BoxMesh {Size=new(1,.05f,.08f)},Vector3.Zero,"ff6472",1));
        }
        Sync(false);
    }

    public override void _Notification(int what)
    {
        if (what == NotificationApplicationFocusOut && IsNodeReady()) SetPaused(true);
    }

    private void SetPaused(bool value)
    {
        paused=value;
        request=Skill.None;
        if (motion!=null) motion.SpeedScale=paused ? 0 : 1;
        Sync(false);
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (e is InputEventKey { Pressed:true, Echo:false } k)
        {
            if (k.Keycode==Key.Enter) { Reset(); return; }
            if (k.Keycode==Key.Escape) { SetPaused(!paused); return; }
            if (paused) return;
            request=k.Keycode switch
            {
                Key.Q=>Skill.Dash, Key.E=>Skill.Guard, Key.F=>Skill.Frost,
                Key.R=>Skill.Egret, Key.Space=>Skill.Dodge, _=>request
            };
        }
        if (!paused && e is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed:true })
            request=Skill.Cut;
    }

    public override void _PhysicsProcess(double delta)
    {
        if (paused || duel.Health<=0 || duel.Won) return;
        var mouse=GetViewport().GetMousePosition();
        var p=new Plane(Vector3.Up,0).IntersectsRay(camera.ProjectRayOrigin(mouse),camera.ProjectRayNormal(mouse));
        var aim=p.HasValue ? new V(p.Value.X,p.Value.Z)-duel.Position : duel.Facing;
        int Down(Key key)=>Input.IsPhysicalKeyPressed(key)?1:0;
        V move=new(Down(Key.D)-Down(Key.A),Down(Key.S)-Down(Key.W));
        if(request==Skill.None && Input.IsMouseButtonPressed(MouseButton.Left)) request=Skill.Cut;
        fx.Tick(duel.Frame+1);
        duel.Step(new(move,aim,request));
        request=Skill.None;
        Sync(move!=V.Zero);
    }

    private void OnCue(Effect cue)
    {
        fx.Play(cue);
        if (cue.Kind is Cue.Cut or Cue.Frost or Cue.Ring or Cue.Dash)
        {
            attackUntil=duel.Frame+16;
            Animate("Slash",true);
        }
    }

    private void Animate(string name,bool restart=false)
    {
        if (motion==null || !motion.HasAnimation(name)) return;
        if (!restart && motion.CurrentAnimation==name && motion.IsPlaying()) return;
        if (restart) motion.Stop();
        motion.Play(name, .045);
    }

    private void Sync(bool move)
    {
        var pos=duel.Position;
        hero.Position=new(pos.X,0,pos.Y);
        hero.Rotation=new(0,Mathf.Atan2(duel.Facing.X,duel.Facing.Y),0);
        if (duel.Guarding) Animate("Guard");
        else if(duel.Frame>=attackUntil) Animate(move?"Walk":"Idle");
        camera.Position=hero.Position*.64f+new Vector3(0,14,10);
        camera.LookAt(hero.Position*.64f);
        for (int i=0;i<targets.Count;i++)
        {
            var t=duel.Targets[i];
            var n=targets[i];
            var m=markers[i];
            n.Position=new(t.Position.X,t.Boss?1.08f:.675f,t.Position.Y);
            n.Visible=m.Visible=t.Health>0;
            m.Scale=new(Mathf.Max(.001f,t.Health/(t.Boss?900f:180f)),1,1);
            m.Position=n.Position+Vector3.Up*(n.Position.Y+.18f);
            n.Rotation=new(0,duel.Frame*.008f,0);
        }
        if(duel.Health==0 || duel.Won) fx.Clear();
        string state = paused ? "PAUSED" : duel.Won ? "CLEAR" : duel.Health==0 ? "DOWN" :
            duel.Frame%360<180 ? "Next: bolt (guard)" : "Next: ground (move)";
        string Cd(Skill key)=>duel.Cooldown(key)==0 ? "ready" : $"{duel.Cooldown(key)/60f:F1}";
        status.Text=$"CEN JI     HP {duel.Health}     Snow {duel.Snow}/3     {state}\n"+
            $"LMB Cut    Q {Cd(Skill.Dash)}    E {Cd(Skill.Guard)}    F {Cd(Skill.Frost)}    R {Cd(Skill.Egret)}\n"+
            "WASD Move   Space Dodge   Esc Pause   Enter Reset";
    }
}
