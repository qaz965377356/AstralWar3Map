using Godot;
using Astral.Core;
using V = System.Numerics.Vector2;

namespace Astral;

// Gameplay supplies both endpoints, footprint and lifetime. Recycling a visual
// never cancels or repeats damage. Times use the same fixed ticks as the duel.
public partial class Effects : Node3D
{
    public Color Accent { get; set; } = new("69e3ff");
    private sealed record Slot(MeshInstance3D Node, ShaderMaterial Material)
    {
        public int Start, End;
        public bool Circle;
    }

    private readonly Slot[] pool = new Slot[48];
    private readonly QuadMesh circle = new() { Size = new(2,2) };
    private readonly BoxMesh streak = new();
    private int cursor, now;

    public override void _Ready()
    {
        var shader = GD.Load<Shader>("res://Effects/Rings.gdshader");
        for (int i=0; i<pool.Length; i++)
        {
            var node = new MeshInstance3D { Visible = false, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
            AddChild(node);
            pool[i] = new(node, new ShaderMaterial { Shader = shader });
        }
    }

    public void Tick(int tick)
    {
        now = tick;
        foreach (var s in pool)
        {
            if (!s.Node.Visible) continue;
            if (tick >= s.End) { s.Node.Visible=false; continue; }
            if (s.Circle) s.Material.SetShaderParameter("age",(float)(tick-s.Start)/(s.End-s.Start));
        }
    }

    public void Clear()
    {
        foreach (var s in pool) s.Node.Visible = false;
        cursor = now = 0;
    }

    private Slot Take(bool disk, int frames)
    {
        var s = pool[cursor++ % pool.Length];
        s.Start=now;
        s.End=now+frames;
        s.Circle=disk;
        s.Node.Visible=true;
        s.Node.Transform=Transform3D.Identity;
        return s;
    }

    private static Vector3 At(V v,float y) => new(v.X,y,v.Y);

    public void Play(Effect fx)
    {
        if (fx.Kind == Cue.Death) { Clear(); return; }
        bool warning = fx.Kind == Cue.Warning;
        bool impact = fx.Kind == Cue.Strike;
        bool fan = fx.Kind is Cue.Frost or Cue.Cut;
        Color c = (warning || impact) ? new("ff3047") : fx.Kind == Cue.Guard ? new("ffd175") : Accent;
        if (fx.Kind is Cue.Dash or Cue.Return or Cue.Dodge or Cue.Counter)
        {
            int count = fx.Kind == Cue.Counter ? 3 : 1;
            for (int i=0;i<count;i++)
            {
                var beam = Take(false,fx.Frames).Node;
                beam.Mesh=streak;
                beam.MaterialOverride=Arena.Paint(c,1.7f);
                var a=At(fx.From,.72f+i*.2f);
                var b=At(fx.To,.95f+i*.14f);
                beam.Position=(a+b)/2;
                if (a.DistanceSquaredTo(b) > .0001f) beam.LookAt(b);
                beam.Scale=new(fx.Kind == Cue.Counter ? .045f : fx.Radius*2, .045f, a.DistanceTo(b));
            }
            return;
        }
        var s=Take(true,fx.Frames);
        s.Node.Mesh=circle;
        s.Node.MaterialOverride=s.Material;
        s.Material.SetShaderParameter("tint",c);
        s.Material.SetShaderParameter("age",0f);
        s.Material.SetShaderParameter("warning",warning);
        s.Material.SetShaderParameter("half_arc",fan ? Mathf.Acos(Duel.Sweep) : Mathf.Pi);
        s.Node.Position=At(warning || impact ? fx.To : fx.From,.04f);
        var dir=fx.To-fx.From;
        s.Node.Rotation=new(-Mathf.Pi/2,fan ? Mathf.Atan2(dir.X,dir.Y) : 0,0);
        s.Node.Scale=Vector3.One*fx.Radius;
    }
}
