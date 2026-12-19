using Godot;
using Astral.Core;

namespace Astral;

// Pose snapshots share immutable battle geometry and bind data. Copying only
// the joint transforms avoids a synchronous GPU readback on every dodge.
internal sealed class EchoRig
{
    private readonly Skeleton3D source;
    private readonly MeshInstance3D field;
    private readonly Skeleton3D[] echoes = new Skeleton3D[3];
    private readonly ShaderMaterial[] ink = new ShaderMaterial[3];
    private readonly int[] starts = [-100, -100, -100];
    private readonly ShaderMaterial outline;
    private readonly Color tint;
    private int cursor;
    private static ShaderMaterial Material(Color c, bool occluded)
    {
        var fx=new ShaderMaterial
        {
            Shader=GD.Load<Shader>(occluded ? "res://Effects/Sight.gdshader" : "res://Effects/Echo.gdshader"),
            RenderPriority=occluded ? 45 : -2
        };
        fx.SetShaderParameter("tint", c);
        return fx;
    }

    public EchoRig(Node3D root, Skeleton3D skeleton, MeshInstance3D mesh, Color color)
    {
        source=skeleton;
        field=mesh;
        tint=color;
        outline=Material(new Color("8ffbff"),true);
        for (int i=0; i<echoes.Length; i++)
        {
            var rig=echoes[i]=new Skeleton3D { Visible=false,PhysicsInterpolationMode=Node.PhysicsInterpolationModeEnum.Off };
            for (int j=0; j<source.GetBoneCount(); j++) rig.AddBone(source.GetBoneName(j));
            for (int j=0; j<source.GetBoneCount(); j++)
            {
                rig.SetBoneParent(j,source.GetBoneParent(j));
                rig.SetBoneRest(j,source.GetBoneRest(j));
            }
            ink[i]=Material(tint,false);
            var ghost=new MeshInstance3D
            {
                Mesh=mesh.Mesh, Skin=mesh.Skin ?? mesh.GetSkinReference().GetSkin(),
                Skeleton=new NodePath(".."), MaterialOverride=ink[i],
                CastShadow=GeometryInstance3D.ShadowCastingSetting.Off
            };
            root.AddChild(rig);
            rig.AddChild(ghost);
        }
    }
    public void Clear()
    {
        field.MaterialOverlay=null;
        for (int i=0; i<starts.Length; i++) { starts[i]=-100; echoes[i].Visible=false; }
    }
    public void Update(Duel game, bool hidden)
    {
        if (field.MaterialOverlay!= (hidden ? outline : null)) field.MaterialOverlay=hidden ? outline : null;
        if (game.Travelling && game.StrideTick is 0 or 2 or 4)
        {
            int slot=cursor++ % starts.Length;
            var rig=echoes[slot];
            rig.GlobalTransform=source.GlobalTransform;
            for (int j=0; j<source.GetBoneCount(); j++) rig.SetBonePose(j,source.GetBonePose(j));
            starts[slot]=game.Frame;
        }
        for (int i=0; i<starts.Length; i++)
        {
            float u=(game.Frame-starts[i])/16f;
            echoes[i].Visible=u<1f;
            if (u<1f) ink[i].SetShaderParameter("age",u);
        }
    }
}
