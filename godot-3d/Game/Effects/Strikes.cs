using Astral.Core;
using Godot;

namespace Astral;

internal partial class CombatVfx
{
    private static readonly Color Garnet=new("e21653"), Amethyst=new("ab65f5"), Azure=new("51acff");
    private void Approach(Duel duel)
    {
        foreach (var f in duel.Flanks)
        {
            var p=At(f.At);
            float age=(duel.Frame-f.Born)/(float)(f.Strike-f.Born);
            var face=At(f.Heading);
            var h=p+Vector3.Up*(.75f+.27f*Mathf.Sin(age*Mathf.Pi));
            Bat(h,Mathf.Atan2(face.X,face.Z)+Mathf.Pi,.56f+.18f*age,clock*.38f,true);
            Glow(h,.86f,Wine,.48f+age*.39f);
            Ribbon(p+Vector3.Up*.054f,1-.63f*age,.15f,age*5,Mathf.Tau,.03f,Wine,.95f);
            FanGuides(p,face,f.Count,Duel.FanStep,age,Wine);
        }
        if (!duel.InWaves)
        {
            if (!duel.Frenzy || duel.Won || duel.AwaitingBoon || duel.Move==Pattern.Broken) return;
            var origin=At(duel.Targets[0].Position,1.3f);
            for(int k=0;k<4;k++)
            {
                float a=k*Mathf.Pi*.5f+clock*.061f;
                var pos=origin+Dir(a)*1.44f+Vector3.Up*(.23f+.4f*Mathf.Sin(a*2+clock*.054f));
                Bat(pos,a+.78f,.21f,clock*.44f+k,true);
                Glow(pos,.3f,Wine,.68f);
            }
            return;
        }
        foreach(var g in duel.Targets)
        {
            var p=At(g.Position,.054f);
            if (g.Intent==Intent.Stunned)
            {
                float t=(g.Until-duel.Frame)/(float)(g.Until-g.Started);
                for(int j=0;j<3;j++)
                {
                    var v=Dir(j*Mathf.Tau/3+clock*.13f);
                    var c=p+v*.45f+Vector3.Up*(g.Species==Foe.Marshal ? 1.71f : 1.32f);
                    Needle(c,Vector3.Up,.21f,.051f,Gold);
                    Needle(c,Vector3.Right,.15f,.037f,Snow);
                    Glow(c,.31f,Gold,t);
                }
            }
            if (!g.Winding) continue;
            float charge=(duel.Frame-g.Started)/(float)(g.Until-g.Started);
            var heading=At(g.Heading);
            if (g.Intent==Intent.Shoot) FanGuides(p,heading,3,.242f,charge,Jade);
            var focus=p+Vector3.Up*(g.Species==Foe.Marshal ? 1.77f : .9f)+heading*.35f;
            Glow(focus,.42f+charge*.28f,g.Species==Foe.Bell ? Jade : Wine,charge);
            if (g.Intent==Intent.Slam)
            {
                var sink=At(g.To,.062f);
                for(int i=0;i<8;i++)
                {
                    var v=Dir(Mathf.Tau*i/8);
                    var pos=sink+v*g.Width*.91f;
                    Needle(pos+Vector3.Up*.28f,Vector3.Down,.56f*charge,.059f,Wine);
                }
            }
        }
    }

    private void FanGuides(Vector3 p,Vector3 dir,int count,float step,float charge,Color color)
    {
        var centre=p+Vector3.Up*.066f;
        for(int i=-count/2;i<=count/2;i++)
        {
            var n=dir.Rotated(Vector3.Up,step*i);
            float len=6.05f;
            var q=centre+n*len*.5f;
            Needle(q,n,len,.015f+charge*.013f,color);
            Needle(centre+n*(.5f+4.94f*charge),n,.34f,.045f,Gold);
        }
    }

    // Bevelled contact strokes have a hot, short leading edge and a long
    // coloured falloff. Their tangent follows the swing, not the camera.
    private void Scar(Vector3 contact,Vector3 axis,Vector3 normal,float length,float radius,float t,Color c)
    {
        axis=axis.Normalized();
        Vector3 left=contact-axis*length*.47f,right=left;
        for(int j=1;j<=9;j++)
        {
            float s=j/9f;
            float w=Mathf.Sin(Mathf.Pi*s);
            var p=contact+axis*length*(s-.47f)+normal*(w*.105f);
            var edge=normal*(radius*w*(1-t)*(.83f+.17f*Mathf.Sin(s*26)));
            Quad(left,right,p+edge,p-edge,(j-1)/9f,s,new(c,1-t*t));
            left=p-edge;right=p+edge;
        }
        Needle(contact,axis,length*.73f*(1-t),.029f*(1-t),Snow);
    }

    private void Touch(Act act,Vector3 a,Vector3 b,float t)
    {
        var e=act.Cue;
        bool large=e.Radius>.6f;
        float v=1-t;
        var up=Vector3.Up;
        var dir=(b-a).Normalized();
        if (dir.LengthSquared()<.01f) dir=Vector3.Forward;
        var tangent=dir.Cross(up);
        int sign=(act.Start+e.Actor)%2==0 ? 1 : -1;
        var contact=b-dir*.235f+up*(.99f+.084f*Mathf.Sin(act.Start*1.55f));
        var edge=(tangent*sign+up*(.42f+.31f*Mathf.Sin(e.Value))+dir*.28f).Normalized();
        float length=large ? 2.28f : 1.45f;
        Color c=act.Hero switch {Hero.Redwing=>Garnet,Hero.CenJi=>Jade,_=>Lilac};
        var colour=e.Source==Skill.Guard ? Gold : c;
        if (act.Hero==Hero.NineTail)
        {
            Ribbon(contact,.17f+.62f*(1-v*v),.14f,t*4,Mathf.Tau,.3f,Lilac,v,.069f,.067f);
            for(int i=0;i<5;i++)
            {
                var ray=Dir(i*Mathf.Tau/5+t*1.4f);
                var point=contact+ray*(.15f+.56f*t)+up*(t*.57f);
                Needle(point,ray+up*.79f,.44f*v,.084f*v,i%2==0 ? Amethyst : Gold);
            }
        }
        else if (act.Hero==Hero.CenJi)
        {
            for(int j=0;j<6;j++)
            {
                var ray=Dir(j*Mathf.Tau/6+act.Start);
                var r=ray+up*(.21f+.28f*(j%2));
                var p=contact+r*(.61f+.32f*t)*(1-v*v);
                Needle(p,r,.52f*v,.071f*v,j%2==0 ? Jade : Snow);
            }
        }
        if (t<.68f)
        {
            float w=t/.68f;
            Scar(contact,edge,dir+up*.36f,length*(1+.21f*w),large?.13f:.081f,w,colour);
            if (large) Scar(contact,-edge+up*1.4f,dir-up*.32f,length*.81f,.092f,w,Gold);
        }
        float travel=1-v*v;
        int count=large ? 20 : 11;
        for(int i=0;i<count;i++)
        {
            float u=i*2.4f+act.Start*.069f;
            float speed=.65f+.35f*Mathf.Cos(i*3.73f);
            var ray=(dir*(.25f+.5f*Mathf.Sin(u))+tangent*Mathf.Cos(u)*1.21f+up*(.15f+.76f*Mathf.Sin(i*7.78f))).Normalized();
            var p=contact+ray*speed*travel*(large ? 1.73f : 1.16f)-up*.49f*t*t;
            Needle(p,ray-up*(.38f*t),(.108f+.34f*speed)*v,.022f*v,i%3==0 ? colour : i%2==0 ? Gold : Snow);
            if (i%4==1) Glow(p,.22f*v,colour,v*.8f);
        }
        Glow(contact,large ? .84f : .55f,colour,v*v*.83f);
        Glow(contact,.38f,Snow,v*v);
    }

    private void WatchEffect(Effect e,Vector3 a,Vector3 b,float t)
    {
        float v=1-t, ease=1-v*v;
        var up=Vector3.Up;
        Vector3 axis=(b-a).Normalized();
        var cross=axis.Cross(up);
        float yaw=Mathf.Atan2(axis.X,axis.Z);
        switch(e.Kind)
        {
            case Cue.Vanish:
                var c=e.Value==(int)Foe.Bell ? Jade : Wine;
                float span=1.07f+e.Radius*.61f;
                Burst(a+up*.86f,t,span,17,c);
                for(int k=0;k<12;k++)
                {
                    var n=Dir(k*2.4f+t*.4f);
                    var pos=a+n*span*ease*(.51f+.27f*Mathf.Sin(k*1.7f))+up*(.9f+t*(.48f+.73f*Mathf.Sin(k*6.93f))-t*t*1.42f);
                    Needle(pos,up*Mathf.Cos(t*7+k)+n,.39f*v,.084f*v,k%3==0 ? Gold : c);
                }
                Ribbon(a+up*.09f,span*ease,.15f,yaw+t*4,Mathf.Tau,.06f,Gold,v);
                break;
            case Cue.Swoop:
                if (e.Value==(int)Intent.Cleave)
                {
                    var tip=b+up*.54f;
                    Scar(a.Lerp(b,.51f)+up*.56f,axis+cross*.21f-up*.19f,cross,(a-b).Length()*1.16f,.46f,t,Wine);
                    Burst(tip,t,1.22f,13,Gold);
                }
                else for(int k=-1;k<=1;k++)
                    Bolt(a+up*.89f,b+up*.89f,.11f,k==0 ? Wine : Gold,v,k*.48f);
                break;
            case Cue.Crush:
                var dest=b+up*.12f;
                Bolt(dest+up*3.83f,dest,.31f,Gold,v);
                Burst(dest,t,1.76f,27,Wine,1.29f);
                Ribbon(dest,e.Radius*ease,.34f,t*3,Mathf.Tau,.08f,Wine,v,.052f,.26f);
                for(int i=0;i<12;i++)
                {
                    var v1=Dir(i*.5236f);
                    var ray=v1*.51f+up;
                    var pos=dest+v1*e.Radius*.73f;
                    Needle(pos+up*.46f*v,ray,1.65f*v,.147f*v,i%2==1 ? Gold : Wine);
                }
                break;
            case Cue.Barrage:
                Ribbon(a+up*.7f,.27f+ease*.53f,.13f,t*4,Mathf.Tau,.47f,e.Value==3 ? Jade : Wine,v);
                break;
            case Cue.Block:
                var point=a+up*.89f+axis*.71f;
                Burst(point,t,.89f,14,Gold);
                Ribbon(a+up*.92f,.95f,.15f,yaw,2.14f,.06f,Gold,v,0,1.07f);
                break;
        }
    }
}
