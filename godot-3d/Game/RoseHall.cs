using Godot;

namespace Astral;

// The rose court is a single baked architectural surface, a single pane mesh
// and a moving clock. Collision and telegraph positions remain in Duel.
internal partial class RoseHall : Node3D
{
    private readonly SurfaceTool stone=new(),glass=new();
    private readonly System.Collections.Generic.List<Vector3> wick=new();
    private readonly RandomNumberGenerator rng=new() {Seed=7154};
    private readonly Color wall=new("242039"),obsidian=new("16152b"),violet=new("403451"),
        gold=new("dba15a"),old=new("81502b"),shine=new("ffe4a1"),wine=new("831937"),
        bloom=new("df1943"),leaf=new("233447"),ivory=new("f9dbb4");
    private ShaderMaterial panes=null!,clock=null!;
    private static Vector3 Dir(float a)=>new(Mathf.Sin(a),0,-Mathf.Cos(a));
    private Vector3 axis,side;
    private static readonly Vector3 up=Vector3.Up;
    private Vector3 Point(float x,float y,float r)=>axis*r+side*x+up*y;
    private void Quad(Vector3 a,Vector3 b,Vector3 c,Vector3 d,Color ink)
    {
        stone.SetColor(ink);
        stone.AddVertex(a);stone.AddVertex(b);stone.AddVertex(c);
        stone.AddVertex(a);stone.AddVertex(c);stone.AddVertex(d);
    }
    private void Post(Vector3 p,float baseRadius,float topRadius,float height,Color ink,int n=10)
    {
        var top=p+up*height;
        for(int j=0;j<n;j++)
        {
            var v=Dir(j*Mathf.Tau/n);
            var w=Dir((j+1)*Mathf.Tau/n);
            var shade=ink.Darkened(.10f+.21f*Mathf.Abs(Mathf.Sin(j*Mathf.Tau/n)));
            Quad(p+v*baseRadius,p+w*baseRadius,top+w*topRadius,top+v*topRadius,shade);
            if(topRadius>.002f)
            {
                stone.SetColor(ink);
                stone.AddVertex(top);stone.AddVertex(top+v*topRadius);stone.AddVertex(top+w*topRadius);
            }
        }
    }
    private void Bar(Vector3 start,Vector3 end,float w,Color ink)
    {
        var v=(end-start).Normalized();
        var x=v.Cross(Mathf.Abs(v.Y)>.94f ? axis : up).Normalized()*w;
        var y=v.Cross(x);
        Quad(start+x,start+y,end+y,end+x,ink);
        Quad(start+y,start-x,end-x,end+y,ink.Lightened(.06f));
        Quad(start-x,start-y,end-y,end-x,ink.Darkened(.22f));
        Quad(start-y,start+x,end+x,end-y,ink.Darkened(.09f));
    }
    private void Arch(float x,float baseY,float r,float width,float rise)
    {
        for(int s=-1;s<=1;s+=2)
        {
            var last=Point(x+width*s,baseY,r);
            Bar(Point(x+width*s,.28f,r),last,.046f,gold);
            for(int j=1;j<=11;j++)
            {
                float t=j/11f;
                var next=Point(x+s*width*(1-t*t),baseY+rise*t,r);
                Bar(last,next,.049f,gold);
                Bar(last-axis*.026f,next-axis*.026f,.013f,shine);
                last=next;
            }
        }
    }
    private void Candle(Vector3 p,float height)
    {
        Post(p,.032f,.029f,height,ivory,6);
        Post(p+up*(height-.029f),.042f,.024f,.023f,shine,6);
        var f=p+up*height;
        wick.Add(f+up*.074f-axis*.03f);
        Post(f,.024f,.044f,.064f,new(4f,1.16f,.19f),6);
        Post(f+up*.064f,.044f,.001f,.117f,new(4.6f,2.73f,.77f),6);
    }
    private void Sconce(Vector3 p)
    {
        Post(p,.216f,.161f,.077f,old);
        Post(p+up*.069f,.186f,.119f,.074f,gold);
        Post(p+up*.139f,.078f,.043f,.77f,gold);
        Post(p+up*.277f,.102f,.10f,.044f,shine);
        Post(p+up*.659f,.12f,.044f,.149f,gold);
        for(int j=-2;j<=2;j++)
        {
            var arm=p+side*j*.18f+up*(1.012f-.11f*Mathf.Abs(j));
            var elbow=arm-up*.235f;
            Bar(p+up*.57f,elbow,.031f,gold);
            Bar(elbow,arm,.031f,gold);
            Post(arm,.052f,.096f,.05f,gold,7);
            Candle(arm+up*.05f,.177f+rng.RandfRange(.04f,.237f));
        }
    }
    private void Rose(Vector3 p,float size,int index)
    {
        var c=index%3==0 ? wine : bloom;
        var normal=(up*(.81f+.33f*Mathf.Cos(index))-axis*.85f+side*(.43f*Mathf.Sin(index))).Normalized();
        var local=p;
        var right=normal.Cross(side).Normalized();
        var tangent=right.Cross(normal);
        for(int layer=0;layer<3;layer++)
        {
            float r=size*(1-.305f*layer);
            for(int k=0;k<5;k++)
            {
                float theta=k*1.256637f+layer*.87f+index*.31f;
                var dir=right*Mathf.Sin(theta)+tangent*Mathf.Cos(theta);
                var wing=dir.Cross(normal);
                var basePoint=local+dir*r*.21f;
                var lip=local+dir*r+normal*r*(.36f+.21f*layer);
                var l=lip+wing*r*.46f-dir*r*.14f;
                var h=lip-wing*r*.48f-dir*r*.19f;
                var high=lip+normal*r*.22f;
                var shade=c.Darkened(k*.036f);
                Quad(basePoint,l,high,h,shade);
                Quad(l,lip-dir*r*.04f,high,high-wing*.01f,shade.Lightened(.11f));
            }
            local+=normal*size*.24f;
            c=c.Darkened(.32f);
        }
        for(int j=-1;j<=1;j+=2)
        {
            var d=dirSlope(index+j)*size;
            var root=p-normal*size*.55f;
            var end=root+side*(j*size*1.3f)+d*.44f;
            Quad(root,root.Lerp(end,.57f)+d*.67f,end,root.Lerp(end,.57f)-d*.42f,leaf);
        }
    }
    private void Ironwork(float x,float w)
    {
        var foot=Point(x,.505f,13.58f);
        var top=foot+up*.49f;
        Bar(foot,top,.019f,old);
        for(int k=-1;k<=1;k+=2)
        {
            var last=foot;
            for(int j=1;j<=9;j++)
            {
                float t=j/9f;
                var next=foot+up*.43f*t+side*(w*k*Mathf.Sin(t*Mathf.Pi)*(.72f+.24f*t));
                Bar(last,next,.016f,gold);
                last=next;
            }
        }
        Post(top,.065f,.027f,.087f,old,7);
        Post(top+up*.087f,.049f,.002f,.144f,shine,6);
    }
    private void Swag(float height,float sag,float radius)
    {
        Vector3 last=Point(-1.67f,height,radius);
        for(int j=1;j<=40;j++)
        {
            float t=j*.025f;
            float y=height-sag*Mathf.Sin(t*Mathf.Pi);
            var v=Point(-1.67f+3.34f*t,y,radius-.12f*Mathf.Sin(t*Mathf.Pi));
            Bar(last,v,.014f,gold);
            if(j%5==0)
            {
                float h=.119f+.15f*(1-Mathf.Abs(2*t-1));
                Bar(v,v-up*h,.011f,old);
                Post(v-up*(h+.079f),.004f,.047f,.093f,shine,5);
                Post(v-up*(h-.014f),.047f,.004f,.043f,gold,5);
            }
            last=v;
        }
    }
    private Vector3 dirSlope(int i)=>(axis*.62f+side*Mathf.Sin(i*2.74f)+up*.85f).Normalized();

    private void Section(int j,float angle)
    {
        axis=Dir(angle);
        side=Vector3.Right.Rotated(up,-angle);
        const float half=1.849f;
        bool back=axis.Z<.14f;
        float h=back ? 6.9f : .41f;
        Quad(Point(-half,-1,14.06f),Point(half,-1,14.06f),Point(half,h,14.06f),Point(-half,h,14.06f),wall);
        foreach(float y in new[]{.08f,.37f})
        {
            Bar(Point(-half,y,13.81f),Point(half,y,13.81f),.125f,obsidian);
            Bar(Point(-half,y+.094f,13.78f),Point(half,y+.094f,13.78f),.042f,gold);
        }
        if (back)
        {
            void Pane(float x,float y,float u,float v)
            {
                glass.SetUV(new(u,v));
                glass.AddVertex(Point(x,y,13.961f));
            }
            Pane(-1.65f,.43f,0,1);Pane(1.65f,.43f,1,1);Pane(1.65f,6.68f,1,0);
            Pane(-1.65f,.43f,0,1);Pane(1.65f,6.68f,1,0);Pane(-1.65f,6.68f,0,0);
            Arch(0,3.72f,13.87f,1.56f,2.66f);
            Arch(-.707f,2.89f,13.80f,.66f,1.49f);
            Arch(.707f,2.89f,13.80f,.66f,1.49f);
            for(int k=0;k<9;k++) Ironwork(-1.49f+k*.372f,.21f);
            Bar(Point(-half,.961f,13.62f),Point(half,.961f,13.62f),.071f,obsidian);
            Bar(Point(-half,1.012f,13.6f),Point(half,1.012f,13.6f),.026f,gold);
            Swag(3.69f,.62f,13.42f);
            Swag(3.46f,1.07f,13.39f);
            var column=Point(-half,0,13.87f);
            Post(column,.421f,.399f,.21f,violet,8);
            Post(column+up*.21f,.428f,.331f,.175f,gold,8);
            Post(column+up*.37f,.31f,.251f,6.25f,wall,12);
            for(int k=0;k<8;k++)
            {
                var ray=Dir(k*Mathf.Tau/8);
                Bar(column+up*.44f+ray*.31f,column+up*6.48f+ray*.261f,.023f,gold);
            }
            foreach(float y in new[]{.44f,.62f,1.36f,3.25f,5.97f,6.15f})
            {
                Post(column+up*y,.37f,.341f,.083f,old);
                Post(column+up*(y+.064f),.355f,.348f,.046f,shine);
            }
            if(j%3==1)
            {
                var a=Point(-1.52f,2.68f,13.53f);
                var b=Point(-.75f,3.21f,13.53f);
                Quad(a,b,b+up*3.35f,a+up*3.88f,wine);
                Bar(a,b,.037f,shine);Bar(a,a+up*3.88f,.032f,gold);Bar(b,b+up*3.35f,.032f,gold);
                Bar(a+up*.37f,b+up*.37f,.017f,gold);
            }
            Sconce(Point(-1.55f,.15f,13.26f));
        }
        for(int k=0;k<32;k++)
        {
            var p=Point(rng.RandfRange(-1.77f,1.77f),rng.RandfRange(.115f,.493f),rng.RandfRange(13.21f,13.61f));
            Rose(p,rng.RandfRange(.102f,.177f),j*41+k);
        }
        if (!back) for(int k=0;k<5;k++) Candle(Point(-1.56f+k*.133f,.08f,13.10f),.11f+.057f*(k%3));
    }
    public override void _Ready()
    {
        stone.Begin(Mesh.PrimitiveType.Triangles);
        glass.Begin(Mesh.PrimitiveType.Triangles);
        for(int j=0;j<24;j++) Section(j,j*Mathf.Tau/24);
        var candles=new MultiMesh
        {
            TransformFormat=MultiMesh.TransformFormatEnum.Transform3D,
            Mesh=new QuadMesh{Size=new(1.37f,1.37f)},
            InstanceCount=wick.Count
        };
        for(int i=0;i<wick.Count;i++)
            candles.SetInstanceTransform(i,new(Basis.Identity,wick[i]));
        AddChild(new MultiMeshInstance3D{ Multimesh=candles,
            MaterialOverride=new ShaderMaterial { Shader=GD.Load<Shader>("res://Effects/Candle.gdshader") },
            CastShadow=GeometryInstance3D.ShadowCastingSetting.Off });
        stone.GenerateNormals();
        var enamel=new ShaderMaterial {Shader=GD.Load<Shader>("res://Effects/Chancel.gdshader")};
        AddChild(new MeshInstance3D { Mesh=stone.Commit(),MaterialOverride=enamel,
            CastShadow=GeometryInstance3D.ShadowCastingSetting.Off });
        panes=new ShaderMaterial{Shader=GD.Load<Shader>("res://Effects/Vespers.gdshader")};
        AddChild(new MeshInstance3D {Mesh=glass.Commit(),MaterialOverride=panes,CastShadow=GeometryInstance3D.ShadowCastingSetting.Off});
        clock=new ShaderMaterial{Shader=GD.Load<Shader>("res://Effects/Vespers.gdshader")};
        clock.SetShaderParameter("dial",true);
        AddChild(new MeshInstance3D {Mesh=new QuadMesh {Size=new(6.6f,6.6f)},Position=new(2.58f,3.48f,-12.52f),
            MaterialOverride=clock,CastShadow=GeometryInstance3D.ShadowCastingSetting.Off});
        for(int j=-5;j<=5;j+=2)
        {
            var p=Dir(j*Mathf.Tau/24)*12.87f;
            AddChild(new OmniLight3D {Position=p+up*1.61f,OmniRange=3.65f,LightColor=new("ffa448"),LightEnergy=1.51f,
                LightSpecular=.84f,ShadowEnabled=false});
        }
        stone.Dispose();glass.Dispose();
    }
    public void SetAct(int act)
    {
        Visible=act>0;
        if (panes==null) return;
        panes.SetShaderParameter("act",act);clock.SetShaderParameter("act",act);
    }
}
