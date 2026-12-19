using Godot;
using Astral.Core;

namespace Astral;

internal partial class CombatVfx
{
    private MeshInstance3D tails=null!,bulwark=null!;
    private ShaderMaterial foxSilk=null!,ward=null!;
    private float shieldOpen;
    private int shieldTick=-1000;
    private Vector3 shieldDirection=Vector3.Back;

    private void Weave()
    {
        MeshInstance3D Create(string name,ArrayMesh surface,out ShaderMaterial material)
        {
            material=new ShaderMaterial {Shader=GD.Load<Shader>($"res://Effects/{name}.gdshader")};
            var result=new MeshInstance3D {Name=name,Mesh=surface,MaterialOverride=material,Visible=false,
                CastShadow=GeometryInstance3D.ShadowCastingSetting.Off};
            AddChild(result);
            return result;
        }
        using var st=new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        // Sweep a folded, tapered cross section for each tail. UV2 carries
        // fan slot and strand, all nine curves are evaluated in one GPU draw.
        for(int tail=-4;tail<=4;tail++)
        for(int strand=0;strand<4;strand++)
        {
            int sides=strand==0 ? 12 : 6;
            void V(int ring,int seg)
            {
                float a=seg*Mathf.Tau/sides;
                float t=ring/26f;
                st.SetUV(new((float)seg/sides,t));
                st.SetUV2(new(tail*.25f,strand));
                st.SetNormal(new(Mathf.Cos(a),Mathf.Sin(a),0));
                st.AddVertex(new(Mathf.Cos(a),Mathf.Sin(a),t));
            }
            for(int i=0;i<26;i++)
            for(int j=0;j<sides;j++)
            {
                V(i,j);V(i+1,j);V(i+1,j+1);
                V(i,j);V(i+1,j+1);V(i,j+1);
            }
        }
        var shape=st.Commit();
        shape.CustomAabb=new(new(-4,-1,-2),new(8,6,7));
        tails=Create("Regalia",shape,out foxSilk);
        st.Clear();
        st.Begin(Mesh.PrimitiveType.Triangles);
        // An open shield with a curved profile. It never suggests rear guard.
        void ShieldVertex(int i,int j)
        {
            float u=i/52f,v=j/24f;
            float yaw=(u-.5f)*2.636f;
            float elevation=(v-.5f)*1.97f;
            var normal=Dir(yaw)*Mathf.Cos(elevation)+Vector3.Up*Mathf.Sin(elevation);
            st.SetUV(new(u,v));
            st.SetNormal(normal);
            st.AddVertex(normal);
        }
        for(int i=0;i<52;i++)
        for(int j=0;j<24;j++)
        {
            ShieldVertex(i,j);ShieldVertex(i,j+1);ShieldVertex(i+1,j+1);
            ShieldVertex(i,j);ShieldVertex(i+1,j+1);ShieldVertex(i+1,j);
        }
        bulwark=Create("Guard",st.Commit(),out ward);
    }

    private void Barrier(Duel d,Vector3 foot,float facing,Color hue)
    {
        if(d.Guarding)
        {
            if(shieldTick<0) shieldTick=d.Frame;
            shieldDirection=Dir(facing);
            shieldOpen=Mathf.SmoothStep(0,5,clock-shieldTick+1);
        }
        else
        {
            if (shieldTick>=0) shieldTick=-d.Frame-1;
            shieldOpen=Mathf.Min(shieldOpen,1-Mathf.SmoothStep(0,7,clock+shieldTick+1));
        }
        if(shieldOpen<.01f) {bulwark.Visible=false;return;}
        bool fox=d.Character==Hero.NineTail;
        float width=fox ? 1.61f : 1.17f;
        var axis=shieldDirection;
        var side=Vector3.Up.Cross(axis);
        var centre=foot+Vector3.Up*.91f;
        bulwark.Transform=new(new Basis(side,Vector3.Up,axis)*Basis.FromScale(
            new(width*shieldOpen,1.04f*shieldOpen,width*(.66f+.34f*shieldOpen))),centre);
        bulwark.Visible=true;
        ward.SetShaderParameter("tint",hue);
        ward.SetShaderParameter("open",shieldOpen);
        ward.SetShaderParameter("timer",clock*.049f);
        ward.SetShaderParameter("counter",d.ParryReady ? 1f : 0f);
        if(!d.Guarding) return;
        for(int j=-3;j<=3;j++)
        {
            var v=Dir(facing+j*.397f);
            float arc=Mathf.Sin(j*3.4f+clock*.082f);
            var point=centre+v*width*shieldOpen+Vector3.Up*(.136f*arc);
            var upright=(Vector3.Up+v*.29f).Normalized();
            Facet(point-upright*.12f,upright,(j==0 ? .37f : .205f)*shieldOpen,.056f*shieldOpen,hue,.81f,clock*.067f);
            if(j%3==0) Star(point,.26f,Gold,shieldOpen*.62f);
        }
    }
    private void NineTails(Vector3 pos,float t)
    {
        var back=-Dir(spiritYaw);
        var side=Vector3.Up.Cross(back);
        var root=pos+back*.18f+Vector3.Up*.69f;
        tails.Transform=new(new Basis(side,Vector3.Up,back),root);
        tails.Visible=true;
        foxSilk.SetShaderParameter("age",t);
        float hold=Mathf.SmoothStep(0,.17f,t)*(1-Mathf.SmoothStep(.74f,1,t));
        for(int j=0;j<4;j++)
        {
            float theta=spiritYaw+t*4.14f+j*1.57f;
            Streamer(pos,1.17f+j*.237f,theta,1.93f,.077f,.34f,.48f,.26f,j*3+t*8,
                .68f*hold,j%2==0 ? Lilac : Gold);
        }
    }
}
