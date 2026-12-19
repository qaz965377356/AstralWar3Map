using Godot;
using Astral.Core;
using Flags=Godot.GpuParticles3D.EmitFlags;

namespace Astral;

internal partial class CombatVfx
{
    // One world-space emitter per mesh type. Projectiles and collision remain
    // in Duel. Detached petals, splinters and the tubular wakes are cosmetic.
    private GpuParticles3D spindrift=null!,comets=null!,silhouettes=null!;
    private const uint Spawn=(uint)(Flags.Position|Flags.RotationScale|Flags.Velocity|Flags.Color|Flags.Custom);
    private readonly OmniLight3D[] bounce=new OmniLight3D[5];
    private readonly float[] litAt=new float[5],lightSpan=new float[5],energy=new float[5];
    private int lightSlot;
    private bool frozen;
    public bool Frozen
    {
        get=>frozen;
        set
        {
            frozen=value;
            if(spindrift==null) return;
            spindrift.SpeedScale=comets.SpeedScale=silhouettes.SpeedScale=value ? 0 : 1;
        }
    }
    private static ArrayMesh LeafMesh()
    {
        // Central fold plus curled ends keep each petal legible as it tumbles.
        using var petals=new SurfaceTool();
        petals.Begin(Mesh.PrimitiveType.Triangles);
        for(int side=-1;side<=1;side+=2)
        {
            var last=Vector3.Down*.063f;
            var edge=last;
            for(int j=1;j<=6;j++)
            {
                float u=j/6f;
                float shape=Mathf.Sin(Mathf.Pi*u);
                var centre=new Vector3(0,-.063f+.147f*u,.018f*Mathf.Sin(u*3.12f));
                var flank=centre+new Vector3(.041f*side*shape,.009f*shape,.017f*shape+.01f*u);
                petals.AddVertex(last);petals.AddVertex(centre);petals.AddVertex(edge);
                petals.AddVertex(edge);petals.AddVertex(centre);petals.AddVertex(flank);
                edge=flank;last=centre;
            }
        }
        petals.GenerateNormals();
        return petals.Commit();
    }
    private void Forge()
    {
        var taper=new Curve();
        taper.AddPoint(new(0,.96f));
        taper.AddPoint(new(.26f,.68f));
        taper.AddPoint(new(.84f,.11f));
        taper.AddPoint(new(1,.01f));
        var tube=new TubeTrailMesh {Radius=.017f,RadialSteps=6,Sections=8,SectionRings=2,SectionLength=.085f,
            CapTop=true,CapBottom=false,Curve=taper};
        var program=GD.Load<Shader>("res://Effects/Drift.gdshader");
        GpuParticles3D Emitter(string name,Mesh mesh,int amount,bool trails,bool petal)
        {
            var motion=new ShaderMaterial { Shader=program };
            motion.SetShaderParameter("curl",trails);
            var surface=new StandardMaterial3D
            {
                ShadingMode=BaseMaterial3D.ShadingModeEnum.Unshaded,
                CullMode=BaseMaterial3D.CullModeEnum.Disabled,
                Transparency=BaseMaterial3D.TransparencyEnum.Alpha,
                BlendMode=petal ? BaseMaterial3D.BlendModeEnum.Mix : BaseMaterial3D.BlendModeEnum.Add,
                AlbedoColor=petal ? new Color(1.36f,1.13f,1.25f) : new Color(1.92f,1.88f,1.97f),
                VertexColorUseAsAlbedo=true,
                UseParticleTrails=trails,ProximityFadeEnabled=true,ProximityFadeDistance=.089f
            };
            var item=new GpuParticles3D
            {
                Name=name,Emitting=false,Amount=amount,Lifetime=1.23,FixedFps=90,Interpolate=true,FractDelta=true,
                TrailEnabled=trails,TrailLifetime=.154,ProcessMaterial=motion,LocalCoords=false,
                DrawPass1=mesh,MaterialOverride=surface,CastShadow=GeometryInstance3D.ShadowCastingSetting.Off,
                PhysicsInterpolationMode=PhysicsInterpolationModeEnum.Off,VisibilityAabb=new(new(-21,-1,-21),new(42,12,42))
            };
            AddChild(item);
            return item;
        }
        comets=Emitter("Wakes",tube,144,true,false);
        silhouettes=Emitter("FallingPetals",LeafMesh(),384,false,true);
        spindrift=Emitter("Cinders",new PrismMesh{Size=new(.042f,.127f,.045f),LeftToRight=.41f},512,false,false);
        for(int i=0;i<bounce.Length;i++)
        {
            bounce[i]=new OmniLight3D {Visible=false,ShadowEnabled=false,LightSpecular=.42f,
                OmniAttenuation=1.35f,LightEnergy=0,LightIndirectEnergy=0};
            AddChild(bounce[i]);
        }
    }
    private void Extinguish()
    {
        foreach(var light in bounce) light.Visible=false;
        foreach(var p in new[]{spindrift,silhouettes,comets})
        {
            p.Restart(true);
            p.Emitting=false;
        }
    }
    private void LightCast(Vector3 point,Color colour,float intensity,float radius,int time,int span)
    {
        int i=lightSlot++%bounce.Length;
        var lamp=bounce[i];
        lamp.Position=point;
        lamp.LightColor=colour;
        lamp.LightEnergy=0;
        lamp.OmniRange=radius;
        lamp.Visible=true;
        energy[i]=intensity;
        litAt[i]=time;
        lightSpan[i]=span;
    }
    private void Decay()
    {
        for(int i=0;i<bounce.Length;i++)
        {
            var lamp=bounce[i];
            if(!lamp.Visible) continue;
            float u=Mathf.Clamp((clock-litAt[i])/lightSpan[i],0,1);
            if(u>=1) lamp.Visible=false;
            else lamp.LightEnergy=energy[i]*Mathf.SmoothStep(0,.17f,u+.044f)*(1-Mathf.SmoothStep(.17f,1,u));
        }
    }
    private static void Flake(GpuParticles3D pool,Vector3 p,Vector3 v,Color tint,float g,float curl,float life)
    {
        pool.EmitParticle(new Transform3D(Basis.Identity,p),v,tint.SrgbToLinear(),new Color(0,g,curl,life),Spawn);
    }
    private void Debris(Effect e,Duel d)
    {
        var up=Vector3.Up;
        var a=At(e.From);
        var b=At(e.To);
        var dir=(b-a).Normalized();
        if(dir.LengthSquared()<.01f) dir=Dir(Mathf.Atan2(d.Facing.X,d.Facing.Y));
        var side=dir.Cross(up);
        int frame=d.Frame;
        float yaw=Mathf.Atan2(dir.X,dir.Z);
        var hue=d.Character switch {Hero.Redwing=>Hot,Hero.NineTail=>Lilac,_=>Azure};
        var material=d.Character==Hero.CenJi ? spindrift : silhouettes;
        switch(e.Kind)
        {
            case Cue.Hit: case Cue.Perfect: case Cue.Block: case Cue.Shatter:
            {
                bool strike=e.Kind==Cue.Hit;
                bool heavy=e.Radius>.6f || !strike;
                var source=(strike ? b-dir*.21f : a+dir*.28f)+up*(strike ? 1.06f : .96f);
                var colour=strike ? hue : Gold;
                if(heavy) LightCast(source,colour,1.37f,2.35f,frame,13);
                int count=heavy ? 22 : 9;
                for(int j=0;j<count;j++)
                {
                    float seed=frame*.97f+j*2.39996f;
                    float spread=Mathf.Sin(seed);
                    var kick=dir*(.54f+.71f*Mathf.Cos(1.79f*seed))+side*spread+up*(.26f+.67f*Mathf.Cos(seed));
                    var dye=j%4==0 ? Snow : j%3==0 ? Gold : colour;
                    Flake(j%4==0 ? comets : spindrift,source,kick*(2.4f+3.93f*Mathf.Abs(Mathf.Cos(2.3f*seed))),
                        dye,10.4f,spread*2.54f,.31f+.19f*spread*spread);
                }
                break;
            }
            case Cue.Cut: case Cue.Dash: case Cue.Return: case Cue.Evade:
            {
                bool cut=e.Kind==Cue.Cut;
                for(int j=0;j<(cut ? 7 : 17);j++)
                {
                    float u=j*.618034f%1;
                    var arc=Dir(yaw+(u-.5f)*1.54f);
                    var q=a+up*(.33f+u*.71f)+arc*(cut ? .79f : .16f);
                    var v=arc*(cut ? 2.37f : -1.11f)+side*(u-.5f)*4.1f+up*(1.62f*Mathf.Sin(j*3.19f)+.94f);
                    var c=j%3==0 ? Gold : hue;
                    Flake(j%5==0 ? comets : material,q,v,c,5.4f,(u-.5f)*7.4f,.39f+.31f*u);
                }
                break;
            }
            case Cue.Frost:
            {
                LightCast(a+dir*1.85f+up*.78f,hue,2.37f,4.4f,frame,22);
                if(d.Character==Hero.NineTail) break;
                for(int j=0;j<59;j++)
                {
                    float u=(j+.5f)/59;
                    float age=Mathf.Abs(Mathf.Sin(j*8.793f));
                    var ray=Dir(yaw+(u-.5f)*1.89f);
                    var q=a+ray*(.21f+.31f*age)*e.Radius+up*.21f;
                    var v=ray*(2+age*2.7f)+up*(1.23f+4.79f*age)+side*Mathf.Cos(j*9.4f);
                    Flake(j%5==0 ? comets : material,q,v,j%5==0 ? Snow : hue,10.76f,1.49f*Mathf.Cos(j*5.36f),.58f+.29f*u);
                }
                break;
            }
            case Cue.Ring: case Cue.Seal: case Cue.Dive: case Cue.Awake:
            {
                bool hostile=e.Kind is Cue.Dive or Cue.Awake;
                bool gentle=d.Character==Hero.NineTail && !hostile;
                int count=hostile ? 57 : gentle ? 15 : 42;
                var pivot=e.Kind==Cue.Dive ? b : a;
                var dye=hostile ? Wine : hue;
                var pool=hostile ? silhouettes : material;
                float radius=Mathf.Min(4.44f,e.Radius*.73f);
                if(gentle) radius=Mathf.Min(radius,1.61f);
                if (e.Value==0 || hostile || e.Kind==Cue.Seal) LightCast(pivot+up*.87f,dye,2.57f,4.67f,frame,28);
                for(int j=0;j<count;j++)
                {
                    float u=j/(float)count;
                    var ray=Dir(u*Mathf.Tau+frame*.07f);
                    var tangent=ray.Cross(up);
                    float weight=.54f+.44f*Mathf.Sin(j*7.172f+frame);
                    var q=pivot+ray*(radius*(.33f+.57f*weight))+up*(.13f+.57f*weight);
                    var v=tangent*(1.3f+4.71f*weight)+ray*(.52f+1.1f*weight)+up*(1.19f+3.71f*weight);
                    Flake(j%5==0 ? comets : pool,q,v,j%5==0 ? Gold : dye,
                        gentle ? 4.1f : 7.42f,-2.21f-weight*2.71f,.59f+.49f*weight);
                }
                break;
            }
        }
    }
}
