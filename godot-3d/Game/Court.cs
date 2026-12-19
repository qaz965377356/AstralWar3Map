using Godot;
using Env = Godot.Environment;

namespace Astral;

public partial class Court : Node3D
{
    private StandardMaterial3D floor = null!;
    private ShaderMaterial sky = null!;
    private ShaderMaterial astrolabe = null!;
    private readonly RoseHall hall=new();
    private Node3D outside=null!;
    private MeshInstance3D courtFloor=null!;
    private ShaderMaterial marble=null!;
    private Env world = null!;

    public void SetAct(int phase)
    {
        hall.SetAct(phase);
        world.FogDensity=phase==0 ? .94f : .27f;
        world.FogDepthBegin=phase==0 ? 16 : 21;
        world.AmbientLightEnergy=phase==0 ? .53f : .297f;
        outside.Visible=phase==0;
        courtFloor.MaterialOverride=phase==0 ? floor : marble;
        marble.SetShaderParameter("act",phase);
        sky.SetShaderParameter("scarlet",phase==3 ? .31f : phase>0 ? .94f : 0);
        astrolabe.SetShaderParameter("chapter",phase);
        floor.AlbedoColor = phase switch { 1 => new("c9bdd8"), 2 => new("d4a2bd"), 3=>new("aecbe1"), _ => Colors.White };
        world.FogLightColor = phase switch { 1 => new("896691"), 2 => new("a3466c"), 3=>new("60649d"), _ => new("6c97b6") };
    }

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
        AddChild(new WorldEnvironment { Environment=world=new Env
        {
            BackgroundMode=Env.BGMode.Color, BackgroundColor=new("264360"),
            AmbientLightSource=Env.AmbientSource.Color, AmbientLightColor=new("dae7ff"),
            AmbientLightEnergy=.59f, TonemapMode=Env.ToneMapper.Filmic, TonemapExposure=.91f, TonemapWhite=4.8f,
            GlowEnabled=true, GlowIntensity=.62f, GlowStrength=1.14f,
            GlowBlendMode=Env.GlowBlendModeEnum.Additive, GlowHdrThreshold=1.08f,
            FogEnabled=true, FogMode=Env.FogModeEnum.Depth, FogDepthBegin=16,
            FogDepthEnd=52, FogDensity=.94f, FogLightColor=new("6c97b6"), FogLightEnergy=.72f
        }});
        AddChild(new DirectionalLight3D { RotationDegrees=new(-48,-32,0), LightColor=new("ffe2d0"),
            LightEnergy=1.33f, ShadowEnabled=true, DirectionalShadowMaxDistance=32, ShadowBlur=1.23f, DirectionalShadowBlendSplits=true, ShadowBias=.063f, ShadowNormalBias=1.65f });
        AddChild(new DirectionalLight3D { RotationDegrees=new(-24,148,0), LightColor=new("a3ccff"), LightEnergy=.78f });
        AddChild(new DirectionalLight3D { RotationDegrees=new(-17,211,0),LightColor=new("ffad78"),
            LightEnergy=.44f,LightSpecular=.29f,ShadowEnabled=false });
        Put(this,new QuadMesh { Size=new(182,90) },new(0,12,-64),sky=ShaderFor("Dusk"));
        Put(this,new PlaneMesh { Size=new(160,160) },new(0,-.77f,0),ShaderFor("Water"));
        const float courtScale=Astral.Core.Duel.Limit/9f;
        Put(this,new CylinderMesh { TopRadius=10*courtScale, BottomRadius=10.08f*courtScale, Height=1, RadialSegments=160 },
            new(0,-.505f,0),Arena.Paint(new("293848")));
        floor=new StandardMaterial3D { AlbedoTexture=GD.Load<Texture2D>("res://Assets/Court.png"),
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
        courtFloor=Put(this,disk.Commit(),Vector3.Zero,floor);
        courtFloor.Scale=new(courtScale,1,courtScale);
        marble=ShaderFor("Nocturne");
        AddChild(hall);
        astrolabe=ShaderFor("Astrolabe");
        var dial=Put(this,new PlaneMesh {Size=Vector2.One*(20*courtScale)},new(0,.009f,0),astrolabe);
        dial.CastShadow=GeometryInstance3D.ShadowCastingSetting.Off;
        var garden=GD.Load<PackedScene>("res://Assets/Garden.glb").Instantiate<Node3D>();
        AddChild(garden);
        outside=garden;
        garden.Scale=new(courtScale,1.08f,courtScale);
        foreach(var item in garden.FindChildren("*","MeshInstance3D",true,false))
        {
            var mesh=(MeshInstance3D)item;
            bool lamps=mesh.Name.ToString().Contains("Lanterns");
            bool blossom=mesh.Name.ToString().Contains("Sakura");
            if (blossom)
            {
                mesh.MaterialOverride=ShaderFor("Sakura");
                continue;
            }
            mesh.MaterialOverride=new StandardMaterial3D
            {
                VertexColorUseAsAlbedo=true, CullMode=BaseMaterial3D.CullModeEnum.Disabled,
                Roughness=.8f, ShadingMode=lamps ? BaseMaterial3D.ShadingModeEnum.Unshaded :
                    BaseMaterial3D.ShadingModeEnum.PerPixel,
                AlbedoColor=lamps ? new Color(2.28f,1.72f,1.42f) : Colors.White
            };
        }
        var petals=new MultiMesh
        {
            TransformFormat=MultiMesh.TransformFormatEnum.Transform3D,
            Mesh=new QuadMesh { Size=new(.067f,.05f), Material=ShaderFor("Petals") },
            InstanceCount=670
        };
        var rng=new RandomNumberGenerator { Seed=522 };
        for(int i=0;i<petals.InstanceCount;i++)
        {
            var p=new Vector3(rng.RandfRange(-16,16),rng.RandfRange(.3f,5.8f),rng.RandfRange(-16,14));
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
