using Godot;

namespace Astral;

// The grip and ferrule are the bind landmarks used by choreography.py.
// Read the final blended bone after spring simulation, including during a parry.
internal sealed class Parasol
{
    private readonly Skeleton3D rig;
    private readonly MeshInstance3D canopy;
    private readonly int joint;
    private readonly Vector3 grip, ferrule;
    private float open;
    private int spin;

    public Parasol(Skeleton3D skeleton)
    {
        rig = skeleton;
        joint = rig.FindBone("Parasol");
        var inverse = rig.GetBoneGlobalRest(joint).AffineInverse();
        grip = inverse * new Vector3(-.362f,.98f,.158f);
        ferrule = inverse * new Vector3(-.454608f,.004f,.29044f);
        var mesh = new SurfaceTool();
        mesh.Begin(Mesh.PrimitiveType.Triangles);
        const int ribs = 16, segments = ribs*6, rings = 8;
        void Point(int i, int j)
        {
            float u = i/(float)segments, r = j/(float)rings, a = u*Mathf.Tau;
            float pleat = 1-Mathf.Cos(a*ribs);
            float distance = r*(.883f-.014f*pleat);
            var p = new Vector3(Mathf.Cos(a)*distance,-(.073f*r+.217f*r*r+.019f*r*pleat),Mathf.Sin(a)*distance);
            mesh.SetUV(new(u,r));
            mesh.AddVertex(p);
        }
        for (int i=0; i<segments; i++)
        for (int j=0; j<rings; j++)
        {
            Point(i,j); Point(i,j+1); Point(i+1,j+1);
            if (j==0) continue;
            Point(i,j); Point(i+1,j+1); Point(i+1,j);
        }
        mesh.GenerateNormals();
        canopy = new MeshInstance3D
        {
            Name="LacquerParasol", Mesh=mesh.Commit(), Visible=false,
            MaterialOverride=new ShaderMaterial { Shader=GD.Load<Shader>("res://Effects/Parasol.gdshader") },
            CastShadow=GeometryInstance3D.ShadowCastingSetting.DoubleSided
        };
        rig.AddChild(canopy);
        rig.SkeletonUpdated += Pose;
    }

    public void Tick(bool guard)
    {
        open=Mathf.MoveToward(open,guard ? 1 : 0,guard ? .157f : .21f);
        spin=guard ? spin+1 : 0;
        canopy.Visible=open>0;
    }

    public void Reset() { open=0; spin=0; canopy.Visible=false; }

    private void Pose()
    {
        if (!canopy.Visible) return;
        var m=rig.GetBoneGlobalPose(joint);
        var a=m*grip;
        var shaft=m*ferrule-a;
        var axis=shaft.Normalized();
        var x=axis.Cross(Mathf.Abs(axis.Z)>.95f ? Vector3.Right : Vector3.Back).Normalized();
        var frame=new Basis(x,axis,x.Cross(axis));
        float u=Mathf.SmoothStep(0,1,open);
        var size=new Vector3(.06f+.94f*u,2.5f-1.5f*u,.06f+.94f*u);
        canopy.Transform=new(frame*new Basis(Vector3.Up,spin*.012f)*Basis.FromScale(size),a+shaft*.95f);
    }
}
