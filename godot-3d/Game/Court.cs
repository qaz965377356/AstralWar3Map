using Godot;
using Env = Godot.Environment;

namespace Astral;

public partial class Court : Node3D
{
    private static ShaderMaterial ShaderFor(string name) =>
        new() { Shader = GD.Load<Shader>($"res://Effects/{name}.gdshader") };

    private static MeshInstance3D Put(Node parent, Mesh mesh, Vector3 p, Material material)
    {
        var n = new MeshInstance3D { Mesh=mesh, Position=p, MaterialOverride=material };
        parent.AddChild(n);
        return n;
    }

    public override void _Ready()
    {
        AddChild(new WorldEnvironment { Environment=new Env
        {
            BackgroundMode=Env.BGMode.Color, BackgroundColor=new("264360"),
            AmbientLightSource=Env.AmbientSource.Color, AmbientLightColor=new("dae7ff"),
            AmbientLightEnergy=.59f, TonemapMode=Env.ToneMapper.Filmic, TonemapExposure=.94f, TonemapWhite=4.8f,
            GlowEnabled=true, GlowIntensity=.46f, GlowStrength=.96f,
            GlowBlendMode=Env.GlowBlendModeEnum.Additive, GlowHdrThreshold=1.15f,
            FogEnabled=true, FogMode=Env.FogModeEnum.Depth, FogDepthBegin=16,
            FogDepthEnd=52, FogDensity=.94f, FogLightColor=new("6c97b6"), FogLightEnergy=.72f
        }});
        AddChild(new DirectionalLight3D { RotationDegrees=new(-48,-32,0), LightColor=new("ffe2d0"),
            LightEnergy=1.33f, ShadowEnabled=true, DirectionalShadowMaxDistance=38, ShadowBlur=1.4f });
        AddChild(new DirectionalLight3D { RotationDegrees=new(-24,148,0), LightColor=new("a3ccff"), LightEnergy=.78f });
        Put(this,new QuadMesh { Size=new(182,90) },new(0,12,-64),ShaderFor("Dusk"));
        Put(this,new PlaneMesh { Size=new(160,160) },new(0,-.77f,0),ShaderFor("Water"));
        Put(this,new CylinderMesh { TopRadius=10, BottomRadius=10.08f, Height=1, RadialSegments=160 },
            new(0,-.505f,0),Arena.Paint(new("293848")));
        var floor=new StandardMaterial3D { AlbedoTexture=GD.Load<Texture2D>("res://Assets/Court.png"),
            Roughness=.88f, MetallicSpecular=.17f, TextureFilter=BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic };
        // Plane UVs are a full square. Clip only the four corners, keeping 1:1 lightmap scale.
        var disk=new SurfaceTool();
        disk.Begin(Mesh.PrimitiveType.Triangles);
        void Vertex(Vector3 p)
        {
            disk.SetNormal(Vector3.Up);
            disk.SetUV(new(.5f+p.X/20,.5f+p.Z/20));
            disk.AddVertex(p);
        }
        for(int i=0;i<160;i++)
        {
            Vertex(Vector3.Zero);
            Vertex(Vector3.Back.Rotated(Vector3.Up,(i+1)*Mathf.Tau/160)*10);
            Vertex(Vector3.Back.Rotated(Vector3.Up,i*Mathf.Tau/160)*10);
        }
        Put(this,disk.Commit(),Vector3.Zero,floor);
        var garden=GD.Load<PackedScene>("res://Assets/Garden.glb").Instantiate<Node3D>();
        AddChild(garden);
        foreach(var item in garden.FindChildren("*","MeshInstance3D",true,false))
        {
            var mesh=(MeshInstance3D)item;
            bool lamps=mesh.Name.ToString().Contains("Lanterns");
            bool blossom=mesh.Name.ToString().Contains("Sakura");
            mesh.MaterialOverride=new StandardMaterial3D
            {
                VertexColorUseAsAlbedo=true, CullMode=BaseMaterial3D.CullModeEnum.Disabled,
                Roughness=.8f, ShadingMode=lamps || blossom ? BaseMaterial3D.ShadingModeEnum.Unshaded :
                    BaseMaterial3D.ShadingModeEnum.PerPixel,
                AlbedoColor=lamps ? new Color(2.28f,1.72f,1.42f) : Colors.White
            };
        }
        var petals=new MultiMesh
        {
            TransformFormat=MultiMesh.TransformFormatEnum.Transform3D,
            Mesh=new QuadMesh { Size=new(.067f,.05f), Material=ShaderFor("Petals") },
            InstanceCount=440
        };
        var rng=new RandomNumberGenerator { Seed=522 };
        for(int i=0;i<petals.InstanceCount;i++)
        {
            var p=new Vector3(rng.RandfRange(-12,12),rng.RandfRange(.3f,5.8f),rng.RandfRange(-12,9));
            petals.SetInstanceTransform(i,new Transform3D(Basis.FromEuler(
                new(rng.RandfRange(-1.5f,1.5f),i*.65f,i*.77f)),p));
        }
        AddChild(new MultiMeshInstance3D { Multimesh=petals, CastShadow=GeometryInstance3D.ShadowCastingSetting.Off });
    }

    // Fixed crystal beacons have a base at the exact simulation position.
    public static Node3D Beacon(bool tower)
    {
        var root=new Node3D();
        var stone=Arena.Paint(new("253449"));
        var gilt=Arena.Paint(new("c8904b"));
        var core=Arena.Paint(new(tower ? "ff7944" : "f53764"),2.07f);
        void Cone(float y,float top,float bottom,float h,Material material) =>
            Put(root,new CylinderMesh{TopRadius=top,BottomRadius=bottom,Height=h,RadialSegments=8},new(0,y,0),material);
        Cone(.075f,.33f,.41f,.15f,stone);
        Cone(.17f,.28f,.33f,.05f,gilt);
        Cone(.29f,.19f,.28f,.19f,stone);
        Cone(.40f,.25f,.19f,.06f,gilt);
        Cone(.63f,.19f,0,.38f,core);
        Cone(.97f,0,.19f,.30f,core);
        for(int j=0;j<4;j++)
        {
            float a=j*Mathf.Pi/2;
            var dir=Vector3.Back.Rotated(Vector3.Up,a);
            var prong=Put(root,new BoxMesh{Size=new(.043f,.48f,.07f)},dir*.245f+Vector3.Up*.58f,gilt);
            prong.Rotation=new(.24f,a,0);
        }
        if(tower)
        {
            root.Scale=Vector3.One*1.96f;
            var halo=Put(root,new TorusMesh{InnerRadius=.389f,OuterRadius=.416f,Rings=48,RingSegments=6},
                Vector3.Up*.803f,gilt);
            halo.RotationDegrees=new(75,0,0);
        }
        return root;
    }
}
