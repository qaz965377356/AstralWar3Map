using Astral.Core;
using Godot;
using System;

namespace Astral;

// Draw the animal shapes once, in local space. The flight shader articulates the
// span of each wing independently from its root, with a lag at the primaries.
internal partial class CombatVfx
{
    private sealed class Plumes : IDisposable
    {
        private readonly SurfaceTool draw=new();
        private readonly Color porcelain=new("ecfbff"), frost=new("b7dbff"), cerulean=new("579cf7"),
            white=new("fffafa"), gilt=new("ffcc66"), rose=new("ff748d"), ruby=new("d51942"),
            claret=new("4c0c36"), sun=new("ffe6a4"), orchid=new("d481ff");
        public Plumes()=>draw.Begin(Mesh.PrimitiveType.Triangles);
        private void Put(Vector3 p,Vector3 n,Vector2 uv,float kind,float seed,Color c)
        {
            draw.SetNormal(n.Normalized());
            draw.SetColor(c);
            draw.SetUV(uv);
            draw.SetUV2(new(kind,seed));
            draw.AddVertex(p);
        }
        private void Patch(Vector3 a,Vector3 b,Vector3 c,Vector3 d,Vector3 n,Vector2 uv,Vector2 uv1,
            float kind,float seed,Color tint)
        {
            var rb=new Vector2(uv1.X,uv.Y);
            var lt=new Vector2(uv.X,uv1.Y);
            Put(a,n,uv,kind,seed,tint);Put(b,n,rb,kind,seed,tint);Put(c,n,uv1,kind,seed,tint);
            Put(a,n,uv,kind,seed,tint);Put(c,n,uv1,kind,seed,tint);Put(d,n,lt,kind,seed,tint);
        }
        private void Tube(Vector3[] path,float[] radii,Color colour,int n=10,float depth=.91f,float kind=0)
        {
            // Parallel-transport the side vector around the S curve of the neck.
            var lateral=Vector3.Back;
            var last=new Vector3[n];var lastNormals=new Vector3[n];
            for(int k=0;k<path.Length;k++)
            {
                var tangent=(path[Math.Min(k+1,path.Length-1)]-path[Math.Max(k-1,0)]).Normalized();
                var vertical=tangent.Cross(lateral).Normalized();
                lateral=vertical.Cross(tangent).Normalized();
                var row=new Vector3[n];var normals=new Vector3[n];
                for(int i=0;i<n;i++)
                {
                    float a=i*Mathf.Tau/n;
                    var normal=vertical*Mathf.Sin(a)+lateral*(Mathf.Cos(a)*depth);
                    row[i]=path[k]+normal*radii[k];
                    normals[i]=normal;
                }
                if(k>0)
                {
                    for(int j=0;j<n;j++)
                    {
                        int b=(j+1)%n;
                        float t=k/(float)(path.Length-1),s=(k-1)/(float)(path.Length-1);
                        void P(int x,bool prior)
                        {
                            Put(prior?last[x]:row[x],prior?lastNormals[x]:normals[x],
                                new(x/(float)n,prior?s:t),kind,0,colour);
                        }
                        P(j,true);P(b,true);P(b,false);P(j,true);P(b,false);P(j,false);
                    }
                }
                last=row;lastNormals=normals;
            }
        }
        private static Vector3 Curve(Vector3 a,Vector3 mid,Vector3 b,float u)
        {
            float v=1-u;
            return a*(v*v)+mid*(2*v*u)+b*(u*u);
        }

        private void Feather(Vector3 a,Vector3 m,Vector3 b,float w,Vector3 across,Color dye,
            int kind=1,float seed=0,int n=12)
        {
            Vector3 l=a,r=a,shaft=a;
            for(int i=1;i<=n;i++)
            {
                float t=i/(float)n;
                float shape=Mathf.Pow(Mathf.Max(.00004f,Mathf.Sin(Mathf.Pi*(t*.83f+.17f*t*t))),.71f);
                shape*=1.19f-.41f*t;
                var p=Curve(a,m,b,t);
                var forward=(b-m)*t+(m-a)*(1-t);
                var up=forward.Cross(across).Normalized();
                if(up.Y<0)up=-up;
                var side=up.Cross(forward).Normalized();
                if (side.Dot(across)<0) side=-side;
                float dimension=shape*w;
                var nextLeft=p-side*dimension;
                var nextRight=p+side*dimension*.83f;
                var spine=p+up*dimension*.24f;
                float start=(i-1)/(float)n;
                Patch(l,shaft,spine,nextLeft,up-side*.21f,new(0,start),new(.5f,t),kind,seed,dye);
                Patch(shaft,r,nextRight,spine,up+side*.22f,new(.5f,start),new(1,t),kind,seed,dye);
                l=nextLeft;r=nextRight;shaft=spine;
            }
        }

        private void Egret()
        {
            // The local X axis follows the path. Four overlapped rows of
            // feathers form a swept wing with separate wrist and outer fingers.
            foreach(int s in new[]{-1,1})
            {
                Vector3 Wing(float x,float y,float z)=>new(x,y,z*s);
                for(int j=0;j<13;j++)
                {
                    float t=j/12f;
                    var start=Wing(.01f+.36f*t,.022f+.29f*t,.19f+.81f*t);
                    var elbow=Wing(-.64f+1.31f*t,.13f+.51f*t,.63f+1.19f*t);
                    var tip=Wing(-1.17f+.57f*t+.83f*t*t,-.08f+.98f*t*t,.6f+1.37f*t+.35f*t*t);
                    Feather(start,elbow,tip,.151f+.022f*t,new(1,0,-s*.77f),
                        j%3==1 ? frost : cerulean,1,t*.8f);
                }
                for (int row=0;row<3;row++)
                for (int j=0;j<11;j++)
                {
                    float t=j/10f;
                    float scale=1-row*.213f;
                    var root=Wing(.14f+.29f*t,.14f+.23f*t+.035f*row,.077f+t*.78f);
                    var end=Wing(-.77f*scale+1.13f*t,.15f+.48f*t*t+.064f*row,.34f+.99f*t*scale+.35f*t);
                    var elbow=root.Lerp(end,.58f)+new Vector3(.13f,.111f,.097f*s);
                    Feather(root,elbow,end,.124f-row*.016f,new(1,0,-s*.66f),
                        row==2 ? porcelain : j%2==1 ? frost : white,1,t*.7f+row*.09f);
                }
                for(int k=0;k<5;k++)
                {
                    float f=k/4f;
                    Feather(Wing(-.35f,.06f,.048f),Wing(-1.23f,.122f+f*.34f,.21f+f*.27f),
                        Wing(-2.54f+f*.92f,.06f+f*.48f,.19f+f*.57f),.078f,
                        Vector3.Back,k%2==0 ? white : frost,2,f,20);
                }
            }
            Tube([new(-.93f,.135f,0),new(-.58f,.084f,0),new(-.32f,.037f,0),new(.01f,0,0),
                new(.26f,.02f,0),new(.46f,.118f,0),new(.53f,.195f,0)],
                [.012f,.122f,.188f,.243f,.221f,.137f,.087f],porcelain,18);
            Tube([new(.32f,.06f,0),new(.509f,.128f,0),new(.614f,.26f,0),new(.623f,.368f,0),
                new(.62f,.43f,0),new(.715f,.54f,0),new(.88f,.607f,0),new(1.02f,.647f,0),
                new(1.16f,.606f,0),new(1.24f,.56f,0)],
                [.164f,.142f,.111f,.084f,.077f,.071f,.082f,.112f,.084f,.03f],white,14);
            Tube([new(1.112f,.593f,0),new(1.255f,.563f,0),new(1.76f,.416f,0)],
                [.05f,.045f,.002f],gilt,8,.93f,4);
            for(int s=-1;s<=1;s+=2)
            {
                Tube([new(1.059f,.647f,.087f*s),new(1.093f,.645f,.093f*s),new(1.137f,.641f,.076f*s)],
                    [.003f,.027f,.004f],new("232149"),8,.8f,4);
                for(int j=0;j<3;j++)
                    Feather(new(1.07f,.73f,.013f*s),new(.81f,.83f+.04f*j,.029f*s),
                        new(.38f+.064f*j,.665f+.126f*j,s*.115f),.029f,Vector3.Up,j%2==0?white:frost,2,.26f*j);
            }
        }

        private void Swallowtail()
        {
            foreach(int s in new[]{-1,1})
            {
                // Two different lobes with scalloped hems and long tails.
                for(int half=0;half<2;half++)
                {
                    bool upper=half==0;
                    Vector3 Fan(float u,float v)
                    {
                        float theta=upper ? -.41f+1.36f*u : .95f+1.31f*u;
                        float spoke=upper ? 1.04f+.56f*Mathf.Sin(2.79f*u)+.053f*Mathf.Sin(37.7f*u)
                            : .93f+.21f*Mathf.Sin(4.1f*u)+.07f*Mathf.Sin(31.416f*u);
                        if (!upper) spoke+=.612f*Mathf.Exp(-Mathf.Pow((u-.754f)*17,2));
                        float span=v*spoke;
                        return new(.12f+(Mathf.Cos(theta)-.22f)*span,.066f+.165f*v+.093f*Mathf.Sin(theta*3)*v,
                            s*(.025f+(.46f+Mathf.Sin(theta)*.71f)*span));
                    }
                    for(int i=0;i<64;i++)
                    for(int j=0;j<11;j++)
                    {
                        float u=i/64f,v=j/11f,u1=(i+1)/64f,v1=(j+1)/11f;
                        var a=Fan(u,v);var b=Fan(u1,v);var c=Fan(u1,v1);var d=Fan(u,v1);
                        Patch(a,b,c,d,Vector3.Up,new(u,v),new(u1,v1),3,half,upper ? ruby : rose);
                    }
                }
                Tube([new(.21f,.14f,0),new(.398f,.22f,s*.082f),new(.61f,.3f,s*.228f)],
                    [.017f,.012f,.002f],sun,6,.67f,4);
            }
            Tube([new(-.68f,.038f,0),new(-.22f,.09f,0),new(.086f,.09f,0),new(.31f,.13f,0)],
                [.006f,.062f,.082f,.017f],claret,10,.74f,4);
        }

        private void Lotus()
        {
            for(int tier=0;tier<3;tier++)
            for(int j=0;j<9;j++)
            {
                float a=(j+.5f*tier)*Mathf.Tau/9;
                var dir=Dir(a);
                var cross=dir.Cross(Vector3.Up);
                var root=dir*.065f+Vector3.Up*.037f;
                var heart=dir*(.48f-.105f*tier)+Vector3.Up*(.082f+.135f*tier);
                var tip=dir*(1.18f-.326f*tier)+Vector3.Up*(.249f+.384f*tier);
                Feather(root,heart,tip,.263f-.051f*tier,cross,tier==0?orchid:tier==1?rose:porcelain,5,tier*.33f,18);
            }
            for(int i=0;i<14;i++)
            {
                var k=Dir(i*Mathf.Tau/14);
                var tip=k*.226f+Vector3.Up*(.63f+.13f*Mathf.Cos(i*1.65f));
                Feather(Vector3.Zero,tip*.54f,tip,.015f,k.Cross(Vector3.Up),sun,4,i/14f);
            }
        }
        public ArrayMesh Finish(Hero hero)
        {
            switch(hero)
            {
                case Hero.CenJi: Egret();break;
                case Hero.Redwing: Swallowtail();break;
                case Hero.NineTail: Lotus();break;
            }
            return draw.Commit();
        }
        public void Dispose()=>draw.Dispose();
    }

    private sealed class Spirit
    {
        private readonly ShaderMaterial material;
        private readonly MeshInstance3D model;
        public Spirit(CombatVfx parent,Hero hero)
        {
            material=new ShaderMaterial {Shader=GD.Load<Shader>("res://Effects/Spectral.gdshader"),RenderPriority=3};
            using var shape=new Plumes();
            var mesh=shape.Finish(hero);
            mesh.CustomAabb=new(new(-3,-3,-3),new(6,6,6));
            model=new MeshInstance3D {Mesh=mesh,MaterialOverride=material,Visible=false,
                CastShadow=GeometryInstance3D.ShadowCastingSetting.Off};
            parent.AddChild(model);
        }
        public void Pose(Vector3 pos,Vector3 tangent,float roll,float scale,float phase,float opacity)
        {
            if (opacity<.01f || scale<.01f){ Hide();return; }
            var x=tangent.Normalized();
            var z=x.Cross(Vector3.Up).Normalized();
            var y=z.Cross(x).Normalized();
            var basis=new Basis(x,y,z)*new Basis(Vector3.Right,roll);
            model.Transform=new(basis.Scaled(Vector3.One*scale),pos);
            model.Visible=true;
            material.SetShaderParameter("cycle",phase);
            material.SetShaderParameter("weight",opacity);
        }
        public void Hide()=>model.Visible=false;
    }
    private Spirit egret=null!,butterfly=null!,lotus=null!;
    private int butterflyAt=-300,lotusAt=-300;
    private Vector3 flowerBase;
    private void BuildSpirits()
    {
        egret=new(this,Hero.CenJi);
        butterfly=new(this,Hero.Redwing);
        lotus=new(this,Hero.NineTail);
    }

    private void PetalFlight(Vector3 anchor,float t)
    {
        float grow=Mathf.SmoothStep(0,.19f,t)*(1-Mathf.SmoothStep(.76f,1,t));
        float angle=spiritYaw+Mathf.Tau*t-.41f;
        var outwards=Dir(angle);
        var tangent=Dir(angle+Mathf.Pi*.5f);
        var pos=anchor+outwards*(.94f+1.09f*grow)+Vector3.Up*(1.26f+.48f*Mathf.Sin(t*Mathf.Pi));
        butterfly.Pose(pos,tangent,.21f*Mathf.Sin(angle*1.6f),.51f+.31f*grow,t*15.1f,grow);
        for(int side=-1;side<=1;side+=2)
        {
            var tip=pos+outwards*.64f*side;
            Bolt(tip-tangent*(1.11f*grow)-Vector3.Up*.58f,tip,.077f,side>0?Hot:Gold,.69f*grow,.19f*side);
            Glow(tip,.42f,Hot,.59f*grow);
        }
        Glow(pos,.77f,Hot,.42f*grow);
    }

    private void PlumBloom(float t)
    {
        float age=Mathf.PosMod(t*4,1);
        float gate=Mathf.SmoothStep(0,.092f,t)*(1-Mathf.SmoothStep(.81f,1,t));
        float pulse=Mathf.Sin(age*Mathf.Pi);
        var p=flowerBase+Vector3.Up*.15f;
        lotus.Pose(p,Dir(t*2.22f),0,(1.07f+.37f*pulse)*gate,t*11,gate*.84f);
        for(int i=0;i<9;i++)
        {
            float a=i*Mathf.Tau/9+t*2.22f;
            var dir=Dir(a);
            var tip=p+dir*(1.06f+.56f*pulse)+Vector3.Up*(.61f+age*.58f);
            Needle(tip,dir*.24f+Vector3.Up,.39f*gate,.061f*gate,Gold);
            Glow(tip,.39f*gate,Lilac,.86f*gate);
        }
    }
}
