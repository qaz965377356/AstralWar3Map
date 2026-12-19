using Godot;
using Astral.Core;
using V = System.Numerics.Vector2;

namespace Astral;

// The imported action player supplies the articulated body, cloth and wings.
// The parent tracks the simulation on the floor; ascent is presentation only.
internal partial class ScarletStage : Node3D
{
    private Node3D model = null!;
    private AnimationPlayer player = null!;
    private MeshInstance3D dial = null!, shadow = null!, warning = null!;
    private ShaderMaterial dialFx = null!, shadowFx = null!, tell = null!;
    private readonly OmniLight3D light = new()
    {
        LightColor = new("ff3b65"), OmniRange = 4.2f, LightEnergy = .6f,
        LightSpecular = .14f, ShadowEnabled = false
    };
    private readonly System.Collections.Generic.List<ShaderMaterial> cloth = new();
    private float yaw, flash;
    private readonly ShaderMaterial brocade = new();
    private Recoil recoil;
    private string clip = "";
    private int previewTick;
    private Pattern previous;
    internal string Clip => clip;
    private static Vector3 Pt(V p, float h = 0) => new(p.X, h, p.Y);

    private MeshInstance3D Panel(int mode, out ShaderMaterial material)
    {
        material = new ShaderMaterial { Shader = GD.Load<Shader>("res://Effects/Sigil.gdshader") };
        material.SetShaderParameter("mode", mode);
        var n = new MeshInstance3D
        {
            Mesh = new QuadMesh { Size = Vector2.One * 2 },
            MaterialOverride = material,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
        };
        AddChild(n);
        return n;
    }

    public override void _Ready()
    {
        var painter=new Illustrator(null);
        brocade.NextPass=painter.Pen(.81f);
        brocade.Shader=GD.Load<Shader>("res://Effects/Brocade.gdshader");
        model = GD.Load<PackedScene>("res://Assets/ScarletVesper.glb").Instantiate<Node3D>();
        AddChild(model);
        player = (AnimationPlayer)model.FindChildren("*", "AnimationPlayer", true, false)[0];
        foreach (var name in new[] { "Hover", "Glide" })
            player.GetAnimation(name).LoopMode = Animation.LoopModeEnum.Linear;
        foreach (var item in model.FindChildren("*", "MeshInstance3D", true, false))
        {
            var glaze=new ShaderMaterial {Shader=GD.Load<Shader>("res://Effects/ContactLight.gdshader")};
            glaze.SetShaderParameter("edge",new Color("ff9d89"));
            ((MeshInstance3D)item).MaterialOverlay=glaze;
            var mesh = ((MeshInstance3D)item).Mesh;
            for (int j = 0; j < mesh.GetSurfaceCount(); j++)
            {
                if (mesh.SurfaceGetMaterial(j) is not StandardMaterial3D m) continue;
                if (m.ResourceName.StartsWith("Brocade") || (j==2 && mesh.GetSurfaceCount()==5))
                {
                    ((MeshInstance3D)item).SetSurfaceOverrideMaterial(j,brocade);
                    continue;
                }
                m.CullMode = BaseMaterial3D.CullModeEnum.Disabled;
                m.DisableReceiveShadows = true;
                m.MetallicSpecular = m.Metallic > .2f ? .58f : .16f;
                m.VertexColorUseAsAlbedo=m.AlbedoTexture==null;
                var layer=painter.Coat(m,j==1);
                ((MeshInstance3D)item).SetSurfaceOverrideMaterial(j,layer);
                cloth.Add(layer);
            }
        }
        shadow = Panel(0, out shadowFx);
        dial = Panel(1, out dialFx);
        warning = Panel(2, out tell);
        AddChild(light);
    }

    public void Reset(bool active)
    {
        Visible = active;
        flash = yaw = previewTick = 0;
        brocade.SetShaderParameter("flash",0f);
        brocade.SetShaderParameter("blood",0f);
        recoil=default;
        model.Visible = true;
        model.Rotation = Vector3.Zero;
        light.Visible = shadow.Visible = dial.Visible = active;
        warning.Visible = false;
        previous = Pattern.Arrival;
        player.SpeedScale = 1;
        player.Stop();
        clip = "";
        if (active) Play("Hover");
        foreach (var m in cloth) m.SetShaderParameter("impact",0f);
    }

    private void Play(string next, float speed = 1f, bool restart = false)
    {
        if (!restart && clip == next) return;
        player.Play(next, clip.Length == 0 ? 0 : .11f, speed);
        clip = next;
    }

    public void Preview()
    {
        model.Scale=Vector3.One;
        previewTick++;
        var pos = new Vector3(0, 0, -2.45f);
        model.Position = pos;
        model.Rotation = new(0, -.21f + .057f * Mathf.Sin(previewTick * .018f), 0);
        Trim(pos, 0, previewTick, 2, false);
        dialFx.SetShaderParameter("power", .77f);
        dial.Position = pos + new Vector3(.06f, 1.53f, -.73f);
        dial.Rotation = Vector3.Zero;
        dial.Scale = Vector3.One * 1.48f;
        light.LightEnergy = .56f;
    }

    public void Pause(bool pause) => player.SpeedScale = pause ? 0f : 1f;
    public void Hit(Effect hit,int frame)
    {
        bool hard=hit.Radius>.6f;
        flash=hard ? .97f : .48f;
        recoil.Strike(frame,hit.To-hit.From,hard ? 1f : .58f,hard ? 17 : 11);
    }

    private void Trim(Vector3 p, float lift, int tick, int phase, bool casting)
    {
        brocade.SetShaderParameter("flight",tick*.024f);
        brocade.SetShaderParameter("blood",phase==2 ? .91f : casting ? .34f : .08f);
        brocade.SetShaderParameter("flash",flash);
        shadow.Position = p + Vector3.Up * .028f;
        shadow.Rotation = new(-Mathf.Pi / 2, 0, 0);
        shadow.Scale = Vector3.One * (1.06f - lift * .11f);
        shadowFx.SetShaderParameter("spin", tick * .017f);
        dial.Position = p + new Vector3(0, 1.53f + lift, -.35f);
        dial.Rotation = new(-.67f, 0, 0);
        dial.Scale = Vector3.One * ((phase == 2 ? 1.45f : 1.19f) + (casting ? .19f : 0));
        dialFx.SetShaderParameter("spin", tick * .009f);
        dialFx.SetShaderParameter("power", casting ? .73f : phase == 2 ? .48f : .28f);
        light.Position = p + new Vector3(0, 1.25f, -.85f);
        light.LightEnergy = casting ? 1.28f : phase == 2 ? .86f : .45f;
    }

    public void Sync(Duel fight)
    {
        var p = Pt(fight.Targets[0].Position);
        int t = fight.MoveTick;
        bool first = previous != fight.Move;
        previous = fight.Move;
        float lift = 0;
        float roll = 0;
        float desired = Mathf.Atan2(fight.BossFacing.X, fight.BossFacing.Y);
        yaw = Mathf.LerpAngle(yaw, desired, .22f);
        warning.Visible = fight.Warning;
        bool casting = fight.Warning || fight.Move == Pattern.Spiral;
        var at = Pt(fight.AimPoint, .052f);
        if (warning.Visible)
        {
            bool line = fight.Move is Pattern.Lance or Pattern.Spear;
            bool target = fight.Move == Pattern.Dive;
            var from = Pt(fight.Origin, .052f);
            tell.SetShaderParameter("mode", line ? 2 : target ? 3 : 4);
            tell.SetShaderParameter("power", t / (float)fight.Windup);
            tell.SetShaderParameter("spin", fight.Frame * .023f);
            warning.Rotation = new(-Mathf.Pi / 2, line ? desired : 0, 0);
            warning.Position = line ? (from + at) * .5f : target ? at : from;
            warning.Scale = line ? new(fight.Width, from.DistanceTo(at) * .5f, 1)
                                 : Vector3.One * (target ? fight.Width : 1.56f);
        }
        switch (fight.Move)
        {
            case Pattern.Spear:
                if (first) Play("Dive",.61f,true);
                if (t==fight.Windup-28) Play("Lance",1.16f,true);
                if (t>fight.Windup+38) Play("Hover");
                lift=.72f*Mathf.SmoothStep(0,48,t)*Mathf.SmoothStep(0,18,fight.Windup+9-t);
                break;
            case Pattern.Glide:
                Play("Glide", 1.23f);
                roll = Mathf.Clamp(Mathf.AngleDifference(yaw, desired) * .32f, -.22f, .22f);
                break;
            case Pattern.Dive:
                lift = 1.45f * Mathf.SmoothStep(0, 1, t / 33f) * Mathf.SmoothStep(0, 1, (fight.Windup - t) / 13f);
                if (first) Play("Dive", 44f / fight.Windup, true);
                if (t == fight.Windup - 10) Play("Lance", 1.95f);
                if (t > fight.Windup + 22) Play("Hover");
                break;
            case Pattern.Lance:
                if (first) Play("Cast", .98f, true);
                if (t == fight.Windup - 23) Play("Lance", 1.35f);
                if (t > fight.Windup + 29) Play("Hover");
                break;
            case Pattern.Spiral:
            case Pattern.Rosette:
                if (first) Play("Rose", 1f, true);
                if (t == fight.Windup + 17) Play("Cast", 1.14f);
                if (t == fight.Windup + 67 && fight.Move == Pattern.Spiral) Play("Rose", 1.12f);
                if (t > fight.MoveLength - 26) Play("Hover");
                lift = .27f * Mathf.Sin(Mathf.Pi * t / fight.MoveLength);
                break;
            case Pattern.Fallen:
                if (first) Play("Fall", 1f, true);
                break;
            case Pattern.Broken:
                Play("Hover", .66f);
                roll = -.24f;
                lift = -.12f;
                break;
            default:
                Play("Hover");
                break;
        }
        model.Scale=Vector3.One*(fight.Phase==2 ? 1.31f : 1.21f);
        model.Position = p + Vector3.Up * lift;
        model.Rotation = new(fight.Move == Pattern.Broken ? .36f : 0, yaw, roll);
        recoil.Apply(model,fight.Frame,casting ? .117f : .19f,casting ? .08f : .129f,.88f);
        foreach (var m in cloth) m.SetShaderParameter("impact",.54f*flash);
        dial.Visible = fight.Move is not (Pattern.Broken or Pattern.Dive);
        Trim(p, lift, fight.Frame, fight.Phase, casting);
        flash *= .63f;
    }

    public void Finish(Duel fight, int tick)
    {
        warning.Visible = false;
        if (!fight.Won) return;
        dial.Visible = shadow.Visible = light.Visible = tick < 24;
        model.Visible = tick < 48;
        dial.Scale = Vector3.One * (1.5f + tick * .045f);
        dialFx.SetShaderParameter("power", 1f - Mathf.Clamp(tick / 24f, 0, 1));
    }
}
