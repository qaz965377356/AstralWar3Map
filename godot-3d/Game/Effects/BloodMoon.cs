using Astral.Core;
using Godot;

namespace Astral;

internal partial class CombatVfx
{
    private Batch bats=null!;
    private readonly MeshInstance3D[] marks=new MeshInstance3D[4];
    private readonly ShaderMaterial[] seals=new ShaderMaterial[4];
    private readonly int[] opened=[-1000,-1000,-1000,-1000], span=[1,1,1,1];
    private readonly Color ichor=new("b2042c"), plum=new("310622");

    private void BloodSetup()
    {
        var bat=new SurfaceTool();
        bat.Begin(Mesh.PrimitiveType.Triangles);
        Vector3[] points=[new(.03f,.04f,-.16f),new(.47f,.14f,-.44f),new(.71f,.21f,-.42f),new(1,.26f,-.13f),
            new(1.19f,.19f,.25f),new(.92f,.12f,.14f),new(.71f,.08f,.27f),new(.58f,.03f,.46f),
            new(.41f,.01f,.26f),new(.22f,-.01f,.27f),new(.06f,-.03f,.46f)];
        for (int j=1;j<points.Length;j++)
        {
            bat.AddVertex(Vector3.Zero);bat.AddVertex(points[j-1]);bat.AddVertex(points[j]);
        }
        bat.GenerateNormals();
        bats=new(this,bat.Commit(),224,"Crystal");
        for (int i=0;i<marks.Length;i++)
        {
            seals[i]=new ShaderMaterial { Shader=GD.Load<Shader>("res://Effects/Rupture.gdshader"), RenderPriority=-8 };
            seals[i].SetShaderParameter("mode",i);
            marks[i]=new MeshInstance3D
            {
                Mesh=new QuadMesh { Size=new(2,2) }, MaterialOverride=seals[i],Visible=false,
                CastShadow=GeometryInstance3D.ShadowCastingSetting.Off
            };
            AddChild(marks[i]);
        }
    }
    private void Bleed(Effect e,int frame)
    {
        if (e.Kind is Cue.Victory or Cue.Awake or Cue.Death) ResetBlood();
        if (e.Kind is Cue.Lance or Cue.Cataclysm)
        {
            Vector3 a=At(e.From), dir=At(e.To-e.From);
            marks[1].Position=a+.5f*dir+Vector3.Up*.016f;
            marks[1].Rotation=new(-Mathf.Pi/2,Mathf.Atan2(dir.X,dir.Z),0);
            marks[1].Scale=new(e.Radius*1.55f,dir.Length()*.5f,1);
            opened[1]=frame; span[1]=e.Kind==Cue.Lance ? 74 : 128;
        }
        if (e.Kind==Cue.Dive)
        {
            marks[2].Position=At(e.To,.024f);
            marks[2].Rotation=new(-Mathf.Pi/2,0,0);
            marks[2].Scale=Vector3.One*e.Radius*1.16f;
            opened[2]=frame; span[2]=100;
        }
    }

    private void ResetBlood()
    {
        bats.Flush();
        for(int j=0;j<4;j++) { marks[j].Visible=false; opened[j]=-1000; }
    }

    private void Bat(Vector3 p,float yaw,float size,float phase,bool dark)
    {
        float wing=Mathf.Sin(phase)*1.1f;
        for(int j=-1;j<=1;j+=2)
        {
            var basis=Basis.FromEuler(new(.12f,yaw,wing*j))*Basis.FromScale(new(j*size,size,size));
            bats.Put(p,basis,dark ? plum : ichor);
        }
        Needle(p,Dir(yaw),size*.94f,size*.17f,plum);
        Glow(p,.36f,Wine,.57f);
    }

    private void BloodTick(Duel d)
    {
        for(int i=1;i<=2;i++)
        {
            float age=Mathf.Max(0,clock-opened[i])/span[i];
            marks[i].Visible=age<1;
            if (age<1) seals[i].SetShaderParameter("age",age);
        }
        marks[0].Visible=d.BloodRing && !d.Won && d.Health>0;
        if (marks[0].Visible)
        {
            float r=d.BloodRadius;
            var p=At(d.Origin,.057f);
            marks[0].Position=p;
            marks[0].Rotation=new(-Mathf.Pi/2,0,0);
            marks[0].Scale=Vector3.One*(r+Duel.RingHalfWidth);
            seals[0].SetShaderParameter("band",Duel.RingHalfWidth/(r+Duel.RingHalfWidth));
            seals[0].SetShaderParameter("age",d.MoveTick/137f);
            Ribbon(p+Vector3.Up*.095f,r+.1f,.28f,clock*.017f,Mathf.Tau,0,Wine,.82f,.02f,.18f);
            for(int j=0;j<15;j++)
            {
                float a=j*Mathf.Tau/15+clock*.031f;
                var at=p+Dir(a)*r+Vector3.Up*(.52f+.41f*Mathf.Sin(j*1.9f+clock*.106f));
                Bat(at,a-Mathf.Pi*.5f,.29f+.071f*Mathf.Sin(j*4.1f),clock*.39f+j,true);
            }
        }
        marks[3].Visible=d.Move==Pattern.Spear && d.Warning && d.Health>0;
        if (!marks[3].Visible) return;
        float power=d.MoveTick/(float)d.Windup;
        var pos=At(d.Origin,.038f);
        marks[3].Position=pos;
        marks[3].Rotation=new(-Mathf.Pi/2,clock*.023f,0);
        marks[3].Scale=Vector3.One*(2.85f+power*1.37f);
        seals[3].SetShaderParameter("age",power);
        var h=Vector3.Up;
        Gungnir(pos+h*2.22f,At(d.BossFacing),power);
        for(int i=0;i<3;i++)
        {
            float a=power*11+i*Mathf.Tau/3;
            Ribbon(pos+h*(.7f+i*.56f),2.48f-.47f*power,.62f,a,3.73f,1.32f,Wine,.72f,.17f,.28f);
        }
        for(int i=0;i<41;i++)
        {
            float u=Mathf.PosMod(.019f*clock+.618f*i,1);
            var v=Dir(i*2.4f+power*4f);
            var to=pos+h*1.74f;
            var at=to+(v*4.2f+h*(1.52f*Mathf.Cos(i*1.7f)))*(1-u);
            Needle(at,to-at,.65f*u,.037f,i%5==0 ? Snow : Wine);
            Glow(at,.26f,Wine,.79f);
        }
    }

    private void Thorns(Vector3 p,float t,float r)
    {
        float open=Mathf.SmoothStep(0,.24f,t)*(1-Mathf.SmoothStep(.42f,.98f,t));
        for (int i=0;i<52;i++)
        {
            float a=i*2.39996f;
            var radial=Dir(a);
            float spread=.38f+.49f*Mathf.PosMod(i*.617f,1);
            var start=p+radial*r*spread*.54f;
            var shaft=radial*(r*(spread-.24f))+Vector3.Up*(1.75f+1.12f*Mathf.Sin(i*3.362f));
            shaft*=open;
            Needle(start+shaft*.46f,shaft,shaft.Length(),(.085f+.081f*spread)*open,i%3==0 ? Wine : ichor);
            if (i%3==0) Glow(start+shaft*.87f,.37f*open,Wine,.62f);
        }
        for (int j=0;j<4;j++) Ribbon(p+Vector3.Up*t*2.3f,r*(1-.19f*j),.49f,j*1.57f+8*t,
            2.6f,1.05f,Wine,1-t,.2f,.38f);
    }

    private void Ruin(Vector3 a,Vector3 b,float t,float r,bool great)
    {
        var axis=(b-a).Normalized();
        var side=axis.Cross(Vector3.Up);
        var h=Vector3.Up;
        float fade=1-t;
        if (great)
        {
            for (int i=0;i<5;i++)
            {
                float angle=i*Mathf.Tau/5f+t*3.1f;
                Vector3 u=a, v=a;
                for (int k=1;k<=28;k++)
                {
                    float s=k/28f;
                    float q=angle+s*12.4f;
                    var p=a.Lerp(b,s)+h*1.08f;
                    var normal=side*Mathf.Cos(q)+h*Mathf.Sin(q)*.69f;
                    var tip=p+normal*r*(.46f+t*.87f)*Mathf.Sin(s*Mathf.Pi);
                    var low=tip-normal*r*(.22f+.13f*Mathf.Sin(s*24))*fade;
                    Quad(u,v,tip,low,(k-1)/28f,s,new Color(i%2==0 ? Wine : Hot,fade));
                    u=low;v=tip;
                }
            }
            for (int i=0;i<32;i++)
            {
                float s=(i+.4f)/32;
                var p=a.Lerp(b,s)+side*((i%2==0 ? -1 : 1)*r*(.6f+.25f*Mathf.Cos(i)));
                var dir=h+side*Mathf.Sin(i*.82f)+axis*.75f;
                Needle(p+dir*.55f,dir,2.41f*fade,.158f*fade,ichor);
                Glow(p+h*.53f,.85f,Wine,fade);
            }
        }
        var head=a.Lerp(b,Mathf.Min(1,t*(great ? 5.3f : 3.1f)))+h*.93f;
        Glow(head,1.65f*fade,Wine,.67f);
        for(int j=-1;j<=1;j++)
            Bolt(a+h*(1.28f+j*.33f),b+h*.31f,(great ? .68f : .297f)*fade,j==0 ? Gold : Wine,fade*.74f, j*r*.83f);
        for (int j=0;j<4;j++)
            Ribbon(head,r*(1.21f+.31f*j),.53f,j*1.57f+t*4.45f,2.48f,1.32f,Wine,fade,.2f,.28f);
    }
}
