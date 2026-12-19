using Godot;

namespace Astral;

internal partial class CombatVfx
{
    private Batch crystals=null!,flares=null!;

    private static Mesh Quartz()
    {
        // A tapered hexagonal prism with irregular facets, a tilted bevel
        // and a chisel point. Each facet carries its own lead and fracture UV.
        using var shell=new SurfaceTool();
        shell.Begin(Mesh.PrimitiveType.Triangles);
        void Vertex(Vector3 p,float u,float v,float cut)
        {
            shell.SetUV(new(u,v));
            shell.SetUV2(new(0,cut));
            shell.AddVertex(p);
        }
        Vector3 V(int j,int tier)
        {
            float angle=j*Mathf.Pi/3;
            var radial=Dir(angle);
            float k=.91f+.09f*Mathf.Cos(2*angle);
            return tier switch
            {
                0=>radial*(.37f*k),
                1=>radial*k+Vector3.Up*(.23f+.034f*radial.X),
                2=>radial*(.84f*k)+Vector3.Up*(.72f+.09f*radial.Z)+Vector3.Right*.14f,
                _=>new Vector3(.28f,1,-.12f)
            };
        }
        for(int j=0;j<6;j++)
        for(int level=0;level<3;level++)
        {
            var a=V(j,level);var b=V(j+1,level);
            var c=V(j+1,level+1);var d=V(j,level+1);
            float t=level==2 ? 1 : 0;
            Vertex(a,0,a.Y,t);Vertex(b,1,b.Y,t);Vertex(c,1,c.Y,t);
            if(level==2) continue;
            Vertex(a,0,a.Y,t);Vertex(c,1,c.Y,t);Vertex(d,0,d.Y,t);
        }
        shell.GenerateNormals();
        return shell.Commit();
    }
    private void Star(Vector3 p,float size,Color tint,float alpha)
    {
        if(alpha<.008f || size<.006f) return;
        flares.Put(p,Basis.FromScale(Vector3.One*size),new(tint,Mathf.Clamp(alpha,0,1)));
    }
    private void Facet(Vector3 p,Vector3 axis,float length,float width,Color tint,float alpha,float roll)
    {
        if(alpha<.008f || length<.006f || width<.001f) return;
        var basis=Orient(axis)*new Basis(Vector3.Up,roll)*Basis.FromScale(new(width,length,width));
        crystals.Put(p,basis,new(tint,Mathf.Clamp(alpha,0,1)));
    }
    private void Glacier(Vector3 p,float yaw,float reach,float t)
    {
        float release=1-Mathf.SmoothStep(.6f,1,t);
        var up=Vector3.Up;
        // Roots branch on either side of the true fan axis. The fans stop
        // short enough that even the leaning tips stay inside the skill.
        for(int i=-5;i<=5;i++)
        {
            float seed=i*9.4181f+i*i*.436f;
            float step=.184f*i+.032f*Mathf.Sin(seed);
            var axis=Dir(yaw+step);
            var side=axis.Cross(up);
            float wave=.5f+.5f*Mathf.Cos(i*4.923f);
            float start=.061f+.093f*(1-wave)+.013f*Mathf.Abs(i);
            float grow=Mathf.SmoothStep(start,start+.31f,t);
            float reachFactor=.57f+.181f*wave;
            float peak=.76f+.64f*wave+.47f*Mathf.Cos(step*1.41f);
            if (i%2==0) FrostBranches(p,axis,t,reach*.945f);
            if (grow<.006f) continue;
            var root=p+axis*reach*reachFactor+up*.035f;
            var main=(axis*(.48f+.24f*wave)+up+side*(.18f*Mathf.Cos(seed))).Normalized();
            float rise=peak*grow*(.73f+.27f*release);
            var colour=i%3==0 ? Jade : Azure;
            Facet(root,main,rise,.205f*grow,colour,release,seed);
            var tip=root+main*rise;
            if (i%3==0) Star(tip,.19f+.14f*wave,Snow,release*.73f);
            Glow(root+up*.22f,.86f,colour,.68f*release);
            for(int j=-2;j<=2;j++)
            {
                if (j==0) continue;
                float noise=.5f+.5f*Mathf.Sin(seed+3.92f*j);
                var at=root+axis*(noise*.62f-.52f)+side*(.086f*j);
                var dir=(up*(.31f+noise)+axis*.54f+side*(j*.37f)).Normalized();
                float height=rise*(.23f+noise*.51f);
                Facet(at,dir,height,(.083f+.046f*noise)*grow,j==1 ? Jade : Azure,release,noise*3.48f);
                if(j==1 && i%2==1) Star(at+dir*height,.15f,Azure,release*.56f);
                float age=Mathf.Clamp((t-start)*1.23f,0,1);
                var bit=at+up*(Mathf.Sin(age*Mathf.Pi)*(.83f+noise*1.18f))+axis*(age*.49f)+side*(age*j*.229f);
                var spin=(dir+axis*Mathf.Cos(7*age+seed)+up*Mathf.Sin(seed+age*8)).Normalized();
                Facet(bit,spin,(.11f+.174f*noise)*release,.052f*grow,colour,release,seed+t*6.3f);
            }
            Bolt(p+axis*.59f+up*.11f,root,.056f,Azure,release*.69f,.137f*Mathf.Sin(seed));
        }
        for(int j=0;j<41;j++)
        {
            float u=(j+.5f)/41;
            float age=Mathf.Clamp(t*1.43f-.17f*u,0,1);
            float a=yaw+(u-.5f)*1.98f;
            var d=Dir(a);
            float step=.56f+.44f*Mathf.Cos(j*4.33f);
            var q=p+d*reach*(.16f+.79f*age)+up*(.13f+Mathf.Sin(age*Mathf.Pi)*step);
            Needle(q,d+up*.49f,.39f*release,.012f*release,j%3==0 ? Gold : Snow);
            if(j%3==0) Star(q,.22f+.17f*step,Jade,release*step);
        }
    }

    // One strip bends along a moving gust; both edges narrow to a point.
    // Sideways and vertical motion are independent so it reads in 3D.
    private void Streamer(Vector3 centre,float radius,float angle,float sweep,float width,
        float lift,float drop,float curl,float phase,float opacity,Color color,int n=30)
    {
        if(opacity<.008f) return;
        var tint=new Color(color,Mathf.Clamp(opacity,0,1));
        Vector3 lo=default,hi=default;
        for(int i=0;i<=n;i++)
        {
            float t=i/(float)n;
            float a=angle+sweep*t;
            var r=Dir(a);
            float wave=Mathf.Sin(t*Mathf.Pi);
            float twist=phase+8.43f*t;
            float sway=Mathf.Sin(twist)*wave;
            var at=centre+r*(radius+curl*sway)+Vector3.Up*(lift+drop*t+.29f*curl*wave*Mathf.Cos(1.47f*twist));
            var edge=(r*(.87f+.34f*Mathf.Cos(twist))+Vector3.Up*(.54f*Mathf.Cos(phase+5*t)+.32f))*
                (width*(.09f+.91f*wave)*(.89f+.19f*sway));
            if(i>0) Quad(lo,hi,at+edge,at-edge,(i-1)/(float)n,t,tint);
            lo=at-edge;hi=at+edge;
        }
    }
    private void SnowWake(Vector3 origin,float r,float t,float angle,float alpha,Vector3 flight)
    {
        if(alpha<.012f) return;
        var up=Vector3.Up;
        for(int k=0;k<9;k++)
        {
            float f=k*.125f;
            float a=angle-.19f+.29f*Mathf.Cos(4.18f*k);
            float w=k%3==1 ? .25f : k==4 ? .12f : .052f;
            float end=.19f+.18f*Mathf.Sin(k*1.48f);
            float start=flight.Y-.49f+.56f*f;
            var ink=k==0 || k==7 ? Gold : k%3==1 ? Azure : Snow;
            Streamer(origin,r-.74f+1.42f*f,a,2.07f+.19f*k,w,start,end-start,
                .29f+.46f*f,k*1.71f-6.21f*t,alpha*(k%3==1 ? .81f : .64f),ink,38);
        }
        // Loose primaries peel away from the turning wing and bank down
        // towards the ground. The wake is continuous between damage pulses.
        for (int j=0;j<92;j++)
        {
            float travel=Mathf.PosMod(j*.618033f+t*.69f,1);
            float phase=j*2.41f;
            float side=Mathf.Sin(phase);
            float a=angle+.21f+travel*(4.09f+.31f*side);
            var radial=Dir(a);
            var tangent=Dir(a-1.571f);
            float bank=Mathf.Sin(travel*8.2f+phase);
            float height=.19f+(1-travel)*(.43f+.63f*bank)+.68f*(1-travel);
            var at=origin+radial*(r+.72f*side+.72f*travel)+up*height;
            float warm=Mathf.Sin(Mathf.Pi*travel)*alpha;
            if(j%3==0)
            {
                var axis=(tangent+up*bank*.61f+radial*side*.39f).Normalized();
                Facet(at,axis,(.35f+.24f*side)*warm,.072f*warm,Azure,warm,phase+t*5.2f);
                Needle(at+axis*.076f,axis,.53f*warm,.014f*warm,Snow);
            }
            if(j%8==0) Star(at,.19f+.21f*Mathf.Abs(side),j%5==0 ? Gold : Jade,warm*.97f);
            if(j%2==1) Glow(at,.18f+warm*.16f,Azure,warm*.55f);
        }
    }
    private void Shoal(Vector3 centre,float r,float t,int count)
    {
        float fade=Mathf.Sin(t*Mathf.Pi);
        float age=1-(1-t)*(1-t);
        for(int j=0;j<6;j++)
        {
            float a=j*1.0472f+count*.84f-age*.79f;
            float h=.37f+.32f*Mathf.Sin(j*3.71f);
            var v=Dir(a);
            var tangent=Dir(a-1.57f);
            var q=centre+v*r*(.49f+.41f*age)+Vector3.Up*(.16f+h*fade);
            Streamer(centre,r*(.49f+.41f*age),a,1.27f,.128f,.17f+h*fade,-.36f*h,
                .128f,j*.73f+age*3f,fade*.69f,j%3==0 ? Snow : Azure,17);
            Star(q,.42f,Azure,fade);
            for(int k=0;k<9;k++)
            {
                var blade=tangent+v*(.23f+.78f*Mathf.Sin(k*4.39f))+Vector3.Up*(.53f*Mathf.Cos(k*3.48f));
                var root=q+v*(.47f*Mathf.Cos(k*7.65f))-tangent*(k*.083f)+Vector3.Up*(.29f*Mathf.Sin(k*3.25f));
                float weight=.5f+.5f*Mathf.Sin(j*9.13f+k*2.55f);
                if(k%2==0)
                    Facet(root,blade,(.17f+.53f*weight)*fade,.071f*fade,Azure,.84f*fade,k+age*5.61f);
                else
                    Needle(root,blade,(.11f+.43f*weight)*fade,.015f*fade,k%3==1 ? Gold : Snow);
            }
        }
    }
}
