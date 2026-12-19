using Astral.Core;
using Godot;
using V = System.Numerics.Vector2;

namespace Astral;

// Recoil is evaluated on the combat clock. It affects one articulated model
// around its own centre of mass and never advances or pauses the simulation.
internal struct Recoil
{
    private Vector3 impulse;
    private int at, duration;
    private float amount;
    public void Strike(int frame,V delta,float force,int ticks)
    {
        var dir=new Vector3(delta.X,0,delta.Y).Normalized();
        if (dir.LengthSquared()<.1f) dir=Vector3.Back;
        if (frame==at && force<amount) return;
        impulse=dir;
        amount=force;
        duration=ticks;
        at=frame;
    }

    public readonly float Flash(int frame) => duration<=0 ? 0 :
        Mathf.Min(1,amount*1.35f)*Mathf.Pow(Mathf.Clamp(1-(frame-at)/6f,0,1),1.7f);
    public readonly float Impulse(int frame)
    {
        if (duration==0 || frame<at || frame>=at+duration) return 0;
        float t=(frame-at+1f)/duration;
        // Fast compression, overshoot and release. The small reverse swing
        // avoids the snap when a rig returns to the underlying animation.
        return amount*Mathf.Sin(t*4.85f)*(1-t)*(1-t)*1.74f;
    }
    public readonly void Apply(Node3D node,int frame,float lean,float distance,float pivot)
    {
        var swing=Impulse(frame);
        if (Mathf.Abs(swing)<.0001f) return;
        var axis=Vector3.Up.Cross(impulse);
        Basis tilt=new(axis,lean*swing);
        var up=Vector3.Up*pivot;
        node.Transform=new(tilt*node.Basis,node.Position+up-tilt*up+impulse*(distance*swing)-Vector3.Up*(Mathf.Abs(swing)*.043f));
    }
}

internal partial class WatchStage : Node3D
{
    // The two groups reuse the same three wing rigs and two bell rigs.
    private sealed class Puppet
    {
        public readonly Node3D Root;
        private readonly Node3D left,right;
        private readonly Node3D? sword,shield,halo,tail;
        private readonly MeshInstance3D blot,signal;
        private readonly ShaderMaterial pigment,rune;
        private float yaw, brace, dive;
        public Recoil Reaction;

        public Puppet(Node3D stage,Foe kind,PackedScene asset,Shader lit,Shader mark)
        {
            Root=asset.Instantiate<Node3D>();
            stage.AddChild(Root);
            Node3D? Part(string name)=>Root.FindChild(name,true,false) as Node3D;
            left=Part("PlumeL")!;
            right=Part("PlumeR")!;
            tail=Part("Tail");
            halo=Part("Halo");
            sword=Part("Sword");
            shield=Part("Shield");
            pigment=new ShaderMaterial {Shader=lit};
            if (kind==Foe.Bell) pigment.SetShaderParameter("rune",new Color("58eaff"));
            foreach (var n in Root.FindChildren("*","MeshInstance3D",true,false))
            {
                var mesh=(MeshInstance3D)n;
                mesh.MaterialOverride=pigment;
                mesh.CastShadow=GeometryInstance3D.ShadowCastingSetting.Off;
            }
            MeshInstance3D Panel(int mode)
            {
                var mat=new ShaderMaterial {Shader=mark};
                mat.SetShaderParameter("mode",mode);
                var disc=new MeshInstance3D {
                    Mesh=new QuadMesh {Size=Vector2.One*2},
                    MaterialOverride=mat, Rotation=new(-Mathf.Pi/2,0,0),
                    CastShadow=GeometryInstance3D.ShadowCastingSetting.Off
                };
                stage.AddChild(disc);
                return disc;
            }
            blot=Panel(0);
            signal=Panel(2);
            rune=(ShaderMaterial)signal.MaterialOverride;
            Hide();
        }
        public void Hide()
        {
            Root.Visible=blot.Visible=signal.Visible=false;
            yaw=brace=dive=0;
            Reaction=default;
        }

        private void Tell(Target f,int tick,float load)
        {
            signal.Visible=f.Winding;
            if (!signal.Visible) return;
            bool line=f.Intent is Intent.Cleave or Intent.Charge;
            bool slam=f.Intent==Intent.Slam;
            var a=new Vector3(f.From.X,.047f,f.From.Y);
            var b=new Vector3(f.To.X,.047f,f.To.Y);
            rune.SetShaderParameter("mode",line ? 2 : slam ? 3 : 4);
            rune.SetShaderParameter("spin",tick*.024f);
            rune.SetShaderParameter("power",load);
            signal.Position=line ? (a+b)*.5f : slam ? b : a;
            signal.Rotation=new(-Mathf.Pi/2,line ? Mathf.Atan2(f.Heading.X,f.Heading.Y) : 0,0);
            signal.Scale=line ? new(f.Width,(b-a).Length()*.5f,1) : Vector3.One*(slam ? f.Width : .82f);
        }

        public void Sync(Target f,int frame,int enter)
        {
            bool dead=f.Health<=0;
            if (dead && frame-f.DefeatedAt>=23) { if (Root.Visible) Hide(); return; }
            int dt=frame-f.Started;
            var fall=dead ? Mathf.Clamp((frame-f.DefeatedAt)/23f,0,1) : 0;
            var phase=f.Slot*1.72f+frame*.092f;
            float arrive=Mathf.SmoothStep(0,16,enter+3);
            float load=f.Winding ? Mathf.Clamp(dt/(float)(f.Until-f.Started),0,1) : 0;
            float stun=f.Intent==Intent.Stunned ? Mathf.SmoothStep(0,6,dt+1)*Mathf.SmoothStep(0,10,f.Until-frame) : 0;
            bool elite=f.Species==Foe.Marshal, bird=f.Species==Foe.Wing;
            float slam=f.Intent==Intent.Recover ? Mathf.SmoothStep(0,5,dt+2)*Mathf.SmoothStep(0,24,26-dt) : 0;
            brace=Mathf.Lerp(brace,load,.27f);
            dive=Mathf.Lerp(dive,slam,.49f);
            float face=Mathf.Atan2(f.Heading.X,f.Heading.Y);
            yaw=enter<=1 ? face : Mathf.LerpAngle(yaw,face,f.Winding ? .38f : .18f);
            float bob=Mathf.Sin(phase)*(bird ? .089f : .052f)+Mathf.Sin(phase*2.1f)*.018f;
            float lift=.039f+bob+brace*(elite ? .31f : .17f)-stun*(elite ? .148f : .32f);
            var floor=new Vector3(f.Position.X,0,f.Position.Y);
            Root.Visible=true;
            Root.Position=floor+Vector3.Up*(lift+(1-arrive)*.81f-fall*fall*.58f);
            Root.Rotation=new((bird?.078f:0)+dive*(bird?.45f:.18f)-brace*.18f+stun*.32f+fall*.46f,
                yaw+fall*2.4f+(elite ? .35f*(dive-brace) : 0),
                Mathf.Sin(phase*.8f)*.04f-stun*.27f+fall*1.11f);
            Root.Scale=Vector3.One*((elite ? .89f : bird ? .83f : .82f)*(1-.34f*fall));
            Reaction.Apply(Root,frame,elite?.18f:.32f,elite?.12f:.18f,.83f);
            float flutter=Mathf.Sin(phase*(bird?2.36f:1.19f))*(bird?.32f:.085f);
            float flare=(flutter+.10f+brace*.53f-dive*.67f-stun*.62f)*(elite?.34f:1);
            float flex=Reaction.Impulse(frame);
            left.Rotation=new(.08f*flex,.13f*dive,-flare+.33f*flex);
            right.Rotation=new(.12f*flex,-.13f*dive,flare-.18f*flex);
            if (tail!=null) tail.Rotation=new(.14f*Mathf.Sin(phase-.53f)+dive*.56f,.05f,-.11f*Mathf.Cos(phase));
            if (halo!=null) halo.Rotation=new(.11f*Mathf.Sin(phase),.34f*Mathf.Sin(phase*.39f),frame*.027f+load*1.3f);
            if (sword!=null)
                sword.Rotation=new(-.20f-brace*1.55f+dive*1.68f+stun*.87f-flex*.36f,.18f*brace,
                                    -.20f-brace*.55f+dive*.84f-stun*.44f);
            if (shield!=null) shield.Rotation=new(-.23f*brace+.29f*flex,.32f*(dive-brace),.18f*stun);
            pigment.SetShaderParameter("impact",Reaction.Flash(frame));
            pigment.SetShaderParameter("gather",brace);
            pigment.SetShaderParameter("dissolve",Mathf.Max(1-arrive,fall));
            blot.Visible=!dead;
            blot.Position=floor+Vector3.Up*.022f;
            blot.Scale=Vector3.One*(f.BodyRadius+.18f-brace*.073f);
            Tell(f,frame,load);
        }
    }

    private readonly Puppet[] pool=new Puppet[6];
    private readonly Puppet[] active=new Puppet[5];
    private int wave;
    public override void _Ready()
    {
        var shader=GD.Load<Shader>("res://Effects/Enamel.gdshader");
        var mark=GD.Load<Shader>("res://Effects/Sigil.gdshader");
        for (int i=0;i<pool.Length;i++)
        {
            var spec=i<3 ? Foe.Wing : i<5 ? Foe.Bell : Foe.Marshal;
            var asset=GD.Load<PackedScene>($"res://Assets/{spec}.glb");
            pool[i]=new(this,spec,asset,shader,mark);
        }
        Visible=false;
    }
    public void Reset()
    {
        wave=0;
        foreach (var p in pool) p.Hide();
        Visible=false;
    }
    public void Hit(Effect e,int frame)
    {
        if (e.Actor<0 || e.Actor>=active.Length || active[e.Actor]==null) return;
        bool heavy=e.Radius>.6f;
        active[e.Actor].Reaction.Strike(frame,e.To-e.From,heavy?1.13f:.62f,heavy?20:12);
    }
    public void Sync(Duel d)
    {
        if (d.Wave!=wave)
        {
            Reset();
            Visible=true;
            wave=d.Wave;
            int w=0,b=3;
            foreach (var f in d.Targets)
                active[f.Slot]=pool[f.Species switch { Foe.Wing=>w++, Foe.Bell=>b++, _=>5 }];
        }
        foreach (var f in d.Targets) active[f.Slot].Sync(f,d.Frame,d.RoomTick);
    }
}
