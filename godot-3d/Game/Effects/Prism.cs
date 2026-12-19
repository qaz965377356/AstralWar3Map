using Astral.Core;
using Godot;

namespace Astral;

internal partial class CombatVfx
{
    // A stepped, splitting arc with a fine hot core, a colder sheath and
    // detached sparks. All control points are relative to the cast axis.
    private void Filament(Vector3 a,Vector3 b,float time,float width,Color col,float seed)
    {
        var axis=b-a;
        if (axis.LengthSquared()<.012f) return;
        var forward=axis.Normalized();
        var side=forward.Cross(Vector3.Up).Normalized();
        if(side.LengthSquared()<.01f) side=Vector3.Right;
        var across=side.Cross(forward).Normalized();
        var last=a;
        float alive=1-time;
        float heat=Mathf.SmoothStep(0,.11f,time+.05f)*(1-Mathf.SmoothStep(.57f,1,time));
        for(int k=1;k<=24;k++)
        {
            float u=k/24f;
            float swell=Mathf.Sin(Mathf.Pi*u);
            float wave=seed+time*9f+u*12f;
            float d=.62f*Mathf.Sin(wave)+.42f*Mathf.Sin(k*5.79f+seed+time*23f);
            var p=a+axis*u+(side*d+across*(.26f*Mathf.Cos(1.7f*wave)+.38f*Mathf.Cos(k*8.87f+seed)))*(.27f*swell);
            var tangent=p-last;
            var centre=(p+last)*.5f;
            var w=width*(.61f+.39f*swell)*heat;
            if(w>.0004f)
            {
                Needle(centre,tangent,tangent.Length()*1.73f,w,col);
                Needle(centre+Vector3.Up*.011f,tangent,tangent.Length()*1.51f,w*.38f,Snow);
                if(k%3==0) Glow(p,.34f*alive,col,.57f*heat);
                if(k%5==0)
                {
                    var ray=side*Mathf.Sin(k+seed)+across*Mathf.Cos(k*9.44f)+forward*.78f;
                    Needle(p+ray*.17f,ray,.46f*alive,.011f*heat,Snow);
                    Needle(p+ray*.36f+forward*.16f,ray+forward,.24f*alive,.008f*heat,col);
                }
            }
            last=p;
        }
    }

    private void ParryPlume(Vector3 a,Vector3 b,float t,Hero hero)
    {
        var up=Vector3.Up;
        var v=(b-a).Normalized();
        if (v.LengthSquared()<.01f) v=Vector3.Forward;
        var normal=v.Cross(up);
        var origin=a+up*1.01f+v*.71f;
        var tip=b+up*1.23f;
        float reach=origin.DistanceTo(tip);
        Color col=hero==Hero.CenJi ? Jade : hero==Hero.Redwing ? Hot : Lilac;
        for (int k=-1;k<=1;k++)
        {
            var offset=normal*k*.69f;
            var end=tip+offset+up*(.27f*k);
            Filament(origin,end,t,k==0 ? .047f : .021f,k==0 ? Lilac : col,k*8.949f);
            var pos=origin.Lerp(end,Mathf.Min(1,t*2.63f));
            if (hero==Hero.CenJi)
            {
                Needle(pos,v,.96f*(1-t),.076f*(1-t),Jade);
                for(int sign=-1;sign<=1;sign+=2)
                {
                    var edge=v*.36f+normal*sign*.132f;
                    Needle(pos-edge*.46f,edge,.46f*(1-t),.023f*(1-t),Snow);
                }
            }
        }
        Glow(origin,.79f,Gold,1-t);
        for(int k=0;k<27;k++)
        {
            float a1=k*Mathf.Tau/27;
            var outward=normal*Mathf.Cos(a1)+up*Mathf.Sin(a1);
            float life=1-t;
            float r=.13f+t*(.81f+.53f*Mathf.Sin(k*7.1f));
            var p=origin+outward*r+v*(t*.43f);
            Needle(p,outward+v*.31f,.36f*life,.014f*life,k%2==0 ? Snow : Gold);
        }
    }

    private void FrostBranches(Vector3 p,Vector3 dir,float t,float span)
    {
        var n=dir.Cross(Vector3.Up);
        float life=1-Mathf.SmoothStep(.49f,1,t);
        float length=span*Mathf.SmoothStep(0,.41f,t+.06f);
        if (life<.005f || length<.014f) return;
        var foot=p+Vector3.Up*.081f;

        var last=foot;
        for(int j=1;j<=10;j++)
        {
            float v=j*.1f;
            var q=foot+dir*(length*v)+n*(.121f*Mathf.Sin(j*9.73f+dir.X*49.87f)*Mathf.Sin(v*3.14f));
            Needle((last+q)*.5f,q-last,last.DistanceTo(q)*1.34f,.018f*life,Azure);
            last=q;
        }
        for(int j=1;j<=5;j++)
        {
            float distance=j*.153f+.054f*Mathf.Cos(j*9.076f+dir.Z*27.4f);
            var branch=foot+dir*length*distance;
            for(int k=-1;k<=1;k+=2)
            {
                var v=(dir*.76f+n*k*.61f+Vector3.Up*.12f)*(length*(.208f-.021f*j));
                Needle(branch+v*.5f,v,v.Length(),.011f*life,Snow);
                var joint=branch+v*.69f;
                Needle(joint+dir*.064f,dir,.134f*life,.011f*life,Azure);
                if(j%2==1) Glow(joint,.19f*life,Jade,.68f*life);
            }
        }
    }

    private void ScatterStrokes(Vector3 centre,float radius,float yaw,float sign,float t,Color c)
    {
        float age=Mathf.SmoothStep(0,.56f,t);
        float trail=1-Mathf.SmoothStep(.39f,.91f,t);
        if(trail<.019f) return;
        for(int i=0;i<23;i++)
        {
            float x=.5f+.5f*Mathf.Cos(i*21.922f);
            float arc=yaw+sign*((age*2-1)*.966f-.706f*x);
            var outwards=Dir(arc);
            var tangent=Dir(arc+Mathf.Pi/2)*sign;
            var p=centre+outwards*(radius*(.73f+.26f*x)+t*.31f)+Vector3.Up*
                (.42f+.66f*Mathf.Sin(i*8.38f)*t+.38f*age+.38f*x);
            Needle(p,tangent+outwards*.53f+Vector3.Up*.32f,(.077f+.24f*x)*trail,.009f*trail,i%3==0 ? Gold : c);
            if (i%4==0) Glow(p,.14f*trail,Gold,.69f);
        }
    }
}
