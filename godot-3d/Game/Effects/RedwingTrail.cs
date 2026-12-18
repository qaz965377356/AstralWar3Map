using Astral.Core;
using Godot;

// Sample the animated blade in skeleton space. Translation while running
// must not widen a stroke or change the combat fan.
internal sealed class RedwingTrail
{
    private const int TailTicks = 5;
    private const int Subdivisions = 4;
    private readonly Skeleton3D skeleton;
    private readonly int blade;
    private readonly ImmediateMesh mesh = new();
    private readonly MeshInstance3D display;
    private readonly ShaderMaterial light = new() { Shader = GD.Load<Shader>("res://Effects/RedwingBlade.gdshader") };
    private readonly Vector3 basePoint, middle, point;
    private readonly record struct Stroke(Vector3 Base, Vector3 Mid, Vector3 Tip, int Time);
    private readonly Stroke[] history = new Stroke[TailTicks + 1];
    private int tick = -1, previous = -1, count;

    public RedwingTrail(Skeleton3D skeleton)
    {
        this.skeleton = skeleton;
        blade = skeleton.FindBone("Blade");
        if (blade < 0) throw new System.InvalidOperationException("Redwing is missing the Blade joint");
        // Three points on the actual curve in the GLB's bind coordinates.
        var inverse = skeleton.GetBoneGlobalRest(blade).AffineInverse();
        basePoint = inverse * new Vector3(-.350f, .855f, .111f);
        middle = inverse * new Vector3(-.525f, .553f, .179f);
        point = inverse * new Vector3(-.677f, .204f, .255f);
        display = new MeshInstance3D
        {
            Name = "RedwingTrail",
            Mesh = mesh,
            Visible = false,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            MaterialOverride = light
        };
        skeleton.AddChild(display);
        skeleton.SkeletonUpdated += Sample;
    }

    public bool Visible => display.IsVisibleInTree() && mesh.GetSurfaceCount() > 0;

    public void SetTick(int elapsed, int stage)
    {
        // Start after the draw. End the finisher's light before sheathing.
        float phase = elapsed / (float)Duel.RedwingCutFrames;
        float start = stage == 1 ? .25f : .125f;
        float end = stage == 4 ? .6875f : .8125f;
        if (stage is < 1 or > 4 || phase < start || phase >= end)
        {
            tick = previous = -1;
            count = 0;
            display.Visible = false;
            return;
        }
        tick = elapsed;
        float attack = Mathf.SmoothStep(start - .07f, start + .07f, phase);
        float decay = 1f - Mathf.SmoothStep(end - .2f, end, phase);
        light.SetShaderParameter("strength", attack * decay);
    }

    private void Sample()
    {
        if (tick < 0 || tick == previous) return;
        if (tick < previous || tick - previous > TailTicks) count = 0;
        previous = tick;
        // Age by simulation ticks, not render frequency. Drop expired samples
        // before inserting the new one so a slow frame never leaves a long fan.
        while (count > 0 && tick - history[count - 1].Time > TailTicks) count--;
        count = Mathf.Min(count, history.Length - 1);
        var pose = skeleton.GetBoneGlobalPose(blade);
        for (int i = count; i > 0; i--) history[i] = history[i - 1];
        history[0] = new(pose * basePoint, pose * middle, pose * point, tick);
        count++;
        mesh.ClearSurfaces();
        mesh.SurfaceBegin(Mesh.PrimitiveType.Triangles);
        for (int i = 0; i < count - 1; i++)
        {
            var prev = history[Mathf.Max(0, i - 1)];
            var a = history[i];
            var b = history[i + 1];
            var next = history[Mathf.Min(count - 1, i + 2)];
            var from = a;
            float age = (tick - a.Time) / (float)TailTicks;
            for (int part = 1; part <= Subdivisions; part++)
            {
                float u = part / (float)Subdivisions;
                var to = new Stroke(
                    a.Base.CubicInterpolate(b.Base, prev.Base, next.Base, u),
                    a.Mid.CubicInterpolate(b.Mid, prev.Mid, next.Mid, u),
                    a.Tip.CubicInterpolate(b.Tip, prev.Tip, next.Tip, u), b.Time);
                float nextAge = (tick - Mathf.Lerp(a.Time, b.Time, u)) / TailTicks;
                Band(from.Base, from.Mid, to.Base, to.Mid, 0f, .47f, age, nextAge);
                Band(from.Mid, from.Tip, to.Mid, to.Tip, .47f, 1f, age, nextAge);
                from = to;
                age = nextAge;
            }
        }
        // A narrow luminous line stays on the steel even on the very first
        // sample, or if the downward stroke projects to almost zero area.
        var h = history[0];
        var camera = skeleton.GetViewport().GetCamera3D();
        Vector3 view = camera == null ? Vector3.Back : skeleton.ToLocal(camera.GlobalPosition) - h.Mid;
        var side = (h.Tip - h.Base).Cross(view).Normalized() * .145f;
        // Lift just over the steel, keeping depth tests against other geometry.
        var offset = view.Normalized() * .022f;
        var a0 = h.Base + offset;
        var a1 = h.Mid + offset;
        var a2 = h.Tip + offset;
        Band(a0 - side, a0 + side, a1 - side, a1 + side, 2f, 4f, 0f, .47f);
        Band(a1 - side, a1 + side, a2 - side, a2 + side, 2f, 4f, .47f, 1f);
        mesh.SurfaceEnd();
        display.Visible = true;
    }

    private void Band(Vector3 a, Vector3 b, Vector3 c, Vector3 d, float left, float right, float y0, float y1)
    {
        void Add(Vector3 p, float x, float y)
        {
            mesh.SurfaceSetUV(new Vector2(x, y));
            mesh.SurfaceAddVertex(p);
        }
        Add(a, left, y0); Add(b, right, y0); Add(c, left, y1);
        Add(c, left, y1); Add(b, right, y0); Add(d, right, y1);
    }
}
