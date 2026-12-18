using Godot;

// Short, depth-tested afterimage on Redwing's live blade. The existing floor
// fan still represents the damage area. These vertices have no gameplay role.
internal sealed class RedwingTrail
{
    private readonly Skeleton3D skeleton;
    private readonly int blade;
    private readonly ImmediateMesh mesh = new();
    private readonly MeshInstance3D display;
    private readonly Vector3 inner, rim, point;
    private readonly record struct SamplePoints(Vector3 Inside, Vector3 Edge, Vector3 Tip);
    private readonly SamplePoints[] history = new SamplePoints[4];
    private int tick = -1, previous = -1, count;

    public RedwingTrail(Skeleton3D skeleton)
    {
        this.skeleton = skeleton;
        blade = skeleton.FindBone("Blade");
        if (blade < 0) throw new System.InvalidOperationException("Redwing is missing the Blade joint");
        // Bind-space points on the curved blade, in glTF X,Y,Z metres.
        var inverse = skeleton.GetBoneGlobalRest(blade).AffineInverse();
        inner = inverse * new Vector3(-.558f, .480f, .194f);
        rim = inverse * new Vector3(-.665f, .235f, .248f);
        point = inverse * new Vector3(-.677f, .204f, .255f);
        display = new MeshInstance3D
        {
            Name = "RedwingTrail",
            Mesh = mesh,
            Visible = false,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            MaterialOverride = new StandardMaterial3D
            {
                VertexColorUseAsAlbedo = true,
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                CullMode = BaseMaterial3D.CullModeEnum.Disabled
            }
        };
        skeleton.AddChild(display);
        skeleton.SkeletonUpdated += Sample;
    }

    public void SetTick(int elapsed, int stage)
    {
        // Never bridge two cuts, the draw, a dodge, or the return to the saya.
        int start = stage == 1 ? 3 : 2;
        int end = stage <= 2 ? 8 : 7;
        if (elapsed < start || elapsed > end)
        {
            tick = previous = -1;
            count = 0;
            display.Visible = false;
            return;
        }
        tick = elapsed;
    }

    private void Sample()
    {
        if (tick < 0 || tick == previous) return;
        // Rendering may sample every other physics tick on a 30 Hz display.
        if (tick < previous || tick - previous > 3) count = 0;
        previous = tick;
        // Stay in skeleton space so the player's translation cannot lengthen a cut.
        var pose = skeleton.GetBoneGlobalPose(blade);
        for (int i = history.Length - 1; i > 0; i--) history[i] = history[i - 1];
        history[0] = new(pose * inner, pose * rim, pose * point);
        count = Mathf.Min(history.Length, count + 1);
        display.Visible = count > 1;
        if (!display.Visible) return;
        mesh.ClearSurfaces();
        mesh.SurfaceBegin(Mesh.PrimitiveType.Triangles);
        for (int i = 0; i < count - 1; i++)
        {
            var prev = history[Mathf.Max(0, i - 1)];
            var a = history[i];
            var b = history[i + 1];
            var next = history[Mathf.Min(count - 1, i + 2)];
            var from = a;
            const int steps = 4;
            for (int part = 1; part <= steps; part++)
            {
                float u = part / (float)steps;
                var to = new SamplePoints(
                    a.Inside.CubicInterpolate(b.Inside, prev.Inside, next.Inside, u),
                    a.Edge.CubicInterpolate(b.Edge, prev.Edge, next.Edge, u),
                    a.Tip.CubicInterpolate(b.Tip, prev.Tip, next.Tip, u));
                float fade = 1f - (i + u - 1f / steps) / (count - 1);
                float tail = 1f - (i + u) / (count - 1);
                Band(from.Inside, from.Edge, to.Inside, to.Edge, 0f, .26f, fade, tail);
                Band(from.Edge, from.Tip, to.Edge, to.Tip, .62f, .94f, fade, tail);
                from = to;
            }
        }
        mesh.SurfaceEnd();
    }

    private void Band(Vector3 a, Vector3 b, Vector3 c, Vector3 d, float low, float high, float fade, float tail)
    {
        void Add(Vector3 p, float alpha)
        {
            mesh.SurfaceSetColor(new Color(1f, high > .5f ? .74f : .24f, .51f, alpha));
            mesh.SurfaceAddVertex(p);
        }
        Add(a, low * fade); Add(b, high * fade); Add(c, low * tail);
        Add(c, low * tail); Add(b, high * fade); Add(d, high * tail);
    }
}
