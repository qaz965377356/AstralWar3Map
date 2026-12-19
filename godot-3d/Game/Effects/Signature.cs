using Godot;
using Astral.Core;

namespace Astral;

internal partial class CombatVfx
{
    private sealed class Mandala(Node3D root)
    {
        private ShaderMaterial material = null!;
        private MeshInstance3D ring = null!;
        private int start=-500, duration=1;
        private bool follow;
        public void Create()
        {
            material=new ShaderMaterial { Shader=GD.Load<Shader>("res://Effects/Rite.gdshader") };
            ring=new MeshInstance3D
            {
                Visible=false,Mesh=new QuadMesh { Size=new(2,2) },
                Rotation=new(-Mathf.Pi/2,0,0),MaterialOverride=material,
                CastShadow=GeometryInstance3D.ShadowCastingSetting.Off
            };
            root.AddChild(ring);
        }
        public void Stop() { ring.Visible=false; start=-500; }
        public void Open(Hero school,Vector3 p,float r,int frame,int span,bool track)
        {
            material.SetShaderParameter("school",(int)school);
            material.SetShaderParameter("intensity",school==Hero.Redwing ? .24f : school==Hero.CenJi ? .17f : .33f);
            follow=track;
            ring.Position=p+Vector3.Up*.044f;
            ring.Scale=Vector3.One*r;
            start=frame;
            duration=span;
        }
        public void Update(Vector3 p,float frame)
        {
            if (follow) ring.Position=p+Vector3.Up*.044f;
            float u=(frame-start)/(float)duration;
            ring.Visible=u>=0 && u<1;
            if (ring.Visible) material.SetShaderParameter("age",u);
        }
    }

    private Mandala large=null!, small=null!;
    private int nineStart=-500, frostStart=-500;
    private float spiritYaw;
    private Vector3 frostPlace;

    private void SetupRites()
    {
        Weave();
        BuildSpirits();
        large=new(this); large.Create();
        small=new(this); small.Create();
    }

    private void CancelRites()
    {
        large.Stop();
        small.Stop();
        nineStart=frostStart=butterflyAt=lotusAt=-500;
        egret.Hide();butterfly.Hide();lotus.Hide();
        tails.Visible=bulwark.Visible=false;shieldOpen=0;shieldTick=-1000;
    }

    private void Ritual(Effect fx,Duel d)
    {
        if (fx.Kind is Cue.Death or Cue.Victory or Cue.Awake) CancelRites();
        if (fx.Kind==Cue.Ring && fx.Value==0)
        {
            bool fox=d.Character==Hero.NineTail;
            if (d.Character==Hero.Redwing)
            {
                butterflyAt=d.Frame;
                spiritYaw=Mathf.Atan2(d.Facing.X,d.Facing.Y);
            }
            large.Open(d.Character,At(fx.From),fox ? 2.8f : fx.Radius,d.Frame,
                d.Character==Hero.CenJi ? 68 : 56,d.Character!=Hero.CenJi);
            if (fox)
            {
                nineStart=d.Frame;
                spiritYaw=Mathf.Atan2(d.Facing.X,d.Facing.Y);
            }
            else if (d.Character==Hero.CenJi)
            {
                frostPlace=At(fx.From);
                frostStart=d.Frame;
            }
        }
        if (fx.Kind==Cue.Seal && fx.Value==3)
        {
            lotusAt=d.Frame;
            flowerBase=At(fx.From);
            small.Open(Hero.NineTail,flowerBase,fx.Radius,d.Frame,96,false);
        }
    }

    private void RiteTick(Duel d)
    {
        Vector3 pos=renderHero;
        large.Update(pos,clock);
        small.Update(pos,clock);
        if (clock-nineStart is >=0 and <56) NineTails(pos,(clock-nineStart)/56f);
        else tails.Visible=false;
        if (clock-frostStart is >=0 and <82) Winter(frostPlace,(clock-frostStart)/82f);
        else egret.Hide();
        if (clock-butterflyAt is >=0 and <61) PetalFlight(pos,(clock-butterflyAt)/61f);
        else butterfly.Hide();
        if (clock-lotusAt is >=0 and <96) PlumBloom((clock-lotusAt)/96f);
        else lotus.Hide();
    }

    private void Winter(Vector3 centre,float t)
    {
        var up=Vector3.Up;
        float lift=Mathf.Sin(t*Mathf.Pi);
        float alpha=Mathf.SmoothStep(0,.13f,t)*(1-Mathf.SmoothStep(.79f,1,t));
        float rotation=-1.24f-4.68f*t;
        var radial=Dir(rotation);
        var forward=Dir(rotation-Mathf.Pi*.5f);
        float radius=3.10f+.43f*lift;
        var flight=centre+radial*radius+up*(.9f+lift*.87f+Mathf.Sin(t*Mathf.Tau*2)*.19f);
        var tangent=forward+radial*.031f+up*(.078f*Mathf.Cos(t*6.28f));
        egret.Pose(flight,tangent,.32f+.11f*Mathf.Cos(rotation),.66f+alpha*.41f,t*12.566f-.47f,alpha);
        Glow(flight,.96f,Azure,.36f*alpha);
        SnowWake(centre,radius,t,rotation,alpha,flight);
    }

    private void Gungnir(Vector3 p, Vector3 forward, float u)
    {
        var side=forward.Cross(Vector3.Up);
        var centre=p+forward*(.59f+.39f*u);
        var h=Vector3.Up;
        var axis=(forward-h*.17f).Normalized();
        Glow(centre,1.16f+u*.37f,Wine,.68f);
        Needle(centre-axis*.53f,axis,3.61f,.073f,Wine);
        Needle(centre+axis*.91f,axis,1.86f,.19f,Wine);
        Needle(centre+axis*1.15f,axis,1.44f,.052f,Snow);
        Needle(centre,side,.78f,.074f,Gold);
        for (int i=-1; i<=1; i+=2)
        {
            var q=centre+side*i*.32f;
            Needle(q-axis*.32f,side*i-axis,1.07f,.094f,Wine);
            Needle(q+axis*.19f,side*i+axis,.61f,.068f,Gold);
            Glow(q,.26f,Wine);
        }
        for (int i=0; i<8; i++)
        {
            float a=i*Mathf.Tau/8f+clock*.067f;
            var q=centre+(side*Mathf.Sin(a)+h*Mathf.Cos(a))*(.73f-.29f*u);
            Needle(q,axis,.32f,.037f,i%2==0 ? Wine : Gold);
        }
    }
}
