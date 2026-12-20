using System.Collections.Generic;
using Astral.Core;
using Godot;
using V = System.Numerics.Vector2;

namespace Astral;

// GPU instancing keeps a dense spell card to a handful of draw calls. Projectiles
// use the simulation list directly. Cosmetic sparks have no collision or timers.
internal partial class CombatVfx : Node3D
{
    private readonly record struct Act(Effect Cue, int Start, Hero Hero);
    private readonly List<Act> acts = new(96);
    private readonly ImmediateMesh silk = new();
    private ShaderMaterial cloth = null!;
    private bool writing;
    private Batch orbs = null!, glows = null!, points = null!, wings = null!;
    private Color accent;
    private float clock;
    private Duel? encounter;
    private int tailTick;
    private float lastClock=-1;
    private Vector3 previousHero,currentHero;
    private int sampledHero=-1;
    private Vector3 renderHero;
    private static readonly Color Wine = new("ff1747"), Gold = new("ffce73"), Snow = new("fff8d9");
    private static readonly Color Lilac = new("a770ff"), Hot = new("ff4384"), Jade = new("39f4ff");
    private static Vector3 At(V p, float y = 0) => new(p.X, y, p.Y);
    private static Vector3 Dir(float yaw) => new(Mathf.Sin(yaw), 0, Mathf.Cos(yaw));
    private static Basis Orient(Vector3 y)
    {
        y = y.Normalized();
        var x = (Mathf.Abs(y.Z) < .92f ? Vector3.Back : Vector3.Right).Cross(y).Normalized();
        return new(x, y, x.Cross(y));
    }

    private static Mesh Shard()
    {
        var model = new SurfaceTool();
        model.Begin(Mesh.PrimitiveType.Triangles);
        for (int j=0; j<6; j++)
        {
            var a = Dir(j*Mathf.Tau/6) + Vector3.Down*.33f;
            var b = Dir((j+1)*Mathf.Tau/6) + Vector3.Down*.33f;
            model.AddVertex(a); model.AddVertex(Vector3.Up); model.AddVertex(b);
            model.AddVertex(b); model.AddVertex(Vector3.Down); model.AddVertex(a);
        }
        model.GenerateNormals();
        return model.Commit();
    }

    private static Mesh ButterflyWing()
    {
        var model = new SurfaceTool();
        model.Begin(Mesh.PrimitiveType.Triangles);
        Vector3[] rim = [new(.15f,.04f,-.48f),new(.65f,.09f,-.92f),new(1,.23f,-1),
            new(.89f,.18f,-.37f),new(.58f,.09f,-.02f),new(.73f,.11f,.34f),
            new(.51f,.03f,.79f),new(.36f,.02f,.36f),new(.07f,0,.22f)];
        for(int i=1;i<rim.Length;i++)
        {
            model.AddVertex(Vector3.Zero); model.AddVertex(rim[i-1]); model.AddVertex(rim[i]);
        }
        model.GenerateNormals();
        return model.Commit();
    }

    private sealed class Batch
    {
        private readonly MultiMesh pool;
        private readonly float[] vertices;
        private readonly int capacity;
        private int count;
        public Batch(Node parent, Mesh mesh, int capacity, string shader, bool bullet = false)
        {
            this.capacity=capacity;
            vertices=new float[capacity*16];
            pool = new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true,
                Mesh = mesh, InstanceCount = capacity, VisibleInstanceCount = 0,
                CustomAabb = new Aabb(new(-43,-7,-43),new(86,26,86))
            };
            var mat = new ShaderMaterial { Shader = GD.Load<Shader>($"res://Effects/{shader}.gdshader") };
            if (bullet) mat.SetShaderParameter("bullet", true);
            parent.AddChild(new MultiMeshInstance3D
            {
                Multimesh = pool, MaterialOverride = mat, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                PhysicsInterpolationMode=PhysicsInterpolationModeEnum.Off
            });
        }

        public void Put(Vector3 p, Basis basis, Color colour)
        {
            if (count>=capacity) return;
            // Transient slots are sorted by effect, not particle identity. Upload
            // one complete transform/colour buffer, never interpolate a retired
            // spark into a new projectile that happened to take the same slot.
            int i=count++*16;
            var x=basis.X;var y=basis.Y;var z=basis.Z;
            vertices[i]=x.X;vertices[i+1]=y.X;vertices[i+2]=z.X;vertices[i+3]=p.X;
            vertices[i+4]=x.Y;vertices[i+5]=y.Y;vertices[i+6]=z.Y;vertices[i+7]=p.Y;
            vertices[i+8]=x.Z;vertices[i+9]=y.Z;vertices[i+10]=z.Z;vertices[i+11]=p.Z;
            vertices[i+12]=colour.R;vertices[i+13]=colour.G;vertices[i+14]=colour.B;vertices[i+15]=colour.A;
        }

        public void Flush()
        {
            if (count>0) pool.Buffer=vertices;
            pool.VisibleInstanceCount = count;
            count = 0;
        }
    }

    public override void _Ready()
    {
        PhysicsInterpolationMode=PhysicsInterpolationModeEnum.Off;
        ProcessPriority=35;
        Forge();
        SetupRites();
        BloodSetup();
        glows = new(this, new QuadMesh { Size = new(2, 2) }, 480, "Gleam");
        crystals = new(this, Quartz(), 336, "IceBloom");
        flares = new(this,new QuadMesh { Size=new(2,2) },216,"Flare");
        orbs = new(this, new SphereMesh { Radius = 1, Height = 2, RadialSegments = 16, Rings = 8 }, 160, "Crystal", true);
        points = new(this, Shard(), 1024, "Crystal");
        wings = new(this, ButterflyWing(), 320, "Crystal");
        cloth = new ShaderMaterial { Shader = GD.Load<Shader>("res://Effects/Silk.gdshader") };
        AddChild(new MeshInstance3D
        {
            Name = "Ribbons", Mesh = silk, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
        });
    }

    public void Reset(bool active)
    {
        encounter=null;
        Frozen=false;
        sampledHero=-1;
        lastClock=-1;
        Extinguish();
        CancelRites();
        ResetBlood();
        Visible = active;
        acts.Clear();
        silk.ClearSurfaces();
        points.Flush();
        orbs.Flush();
        glows.Flush();
        crystals.Flush();
        flares.Flush();
        wings.Flush();
    }

    public void Add(Effect cue, Duel d)
    {
        Ritual(cue, d);
        Debris(cue,d);
        Bleed(cue, d.Frame);
        if (cue.Kind is Cue.Death or Cue.Victory or Cue.Awake) acts.Clear();
        if (cue.Kind is Cue.Windup or Cue.Guard or Cue.Death or Cue.Signal || cue.Frames <= 0) return;
        if (acts.Count >= 96) acts.RemoveAt(0);
        acts.Add(new(cue, d.Frame, d.Character));
    }

    private void Glow(Vector3 p, float size, Color c, float weight = 1) =>
        glows.Put(p, Basis.Identity.Scaled(Vector3.One * size), new Color(c, Mathf.Clamp(weight,0,1)));

    private void Needle(Vector3 p, Vector3 axis, float length, float thickness, Color c)
    {
        if (length <= .001f || axis.LengthSquared() < .00001f) return;
        points.Put(p, Orient(axis) * Basis.FromScale(new(thickness, length * .5f, thickness)), c);
    }

    private void Vertex(Vector3 p, float s, float t, Color c)
    {
        silk.SurfaceSetColor(c);
        silk.SurfaceSetUV(new(s,t));
        silk.SurfaceAddVertex(p);
    }

    private void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, float start, float end, Color tint)
    {
        if (!writing)
        {
            silk.SurfaceBegin(Mesh.PrimitiveType.Triangles, cloth);
            writing = true;
        }
        Vertex(a,start,0,tint); Vertex(b,start,1,tint); Vertex(c,end,1,tint);
        Vertex(a,start,0,tint); Vertex(c,end,1,tint); Vertex(d,end,0,tint);
    }

    private void Ribbon(Vector3 p, float r, float width, float mid, float arc, float slope, Color c, float strength,
                        float curl = 0, float height = 0)
    {
        if (strength < .015f) return;
        int n = arc > 4 ? (r>2.5f ? 88 : 52) : 26;
        var tint = new Color(c, Mathf.Clamp(strength, 0, 1));
        Vector3 a = default, b = default;
        for (int i = 0; i <= n; i++)
        {
            float u = i / (float)n;
            float angle = mid + arc * (u - .5f);
            var v = Dir(angle);
            float size = r + curl * Mathf.Sin(angle * 5 + mid * 2);
            var tip = p + size * v + Vector3.Up * (slope * (u - .5f) + height * .5f);
            var inner = tip - v * width - Vector3.Up * height;
            if (i > 0) Quad(a,b,tip,inner,(i-1)/(float)n,u,tint);
            a = inner; b = tip;
        }
    }

    private void Bolt(Vector3 a, Vector3 b, float w, Color tint, float fade, float bend = 0)
    {
        if ((b - a).LengthSquared() < .0001f) return;
        var axis = (b-a).Normalized();
        var side = (Mathf.Abs(axis.Y) > .9f ? Vector3.Right : axis.Cross(Vector3.Up)).Normalized();
        Vector3 low = a, high = a;
        for (int i = 1; i <= 12; i++)
        {
            float u = i / 12f;
            float weight = Mathf.Sin(Mathf.Pi*u);
            var p = a.Lerp(b,u) + (side * bend + Vector3.Up * .09f) * weight;
            var wing = side * (w * (.45f + weight*.55f));
            Quad(low,high,p+wing,p-wing,(i-1)/12f,u,new(tint,fade));
            low = p-wing; high = p+wing;
        }
    }

    private void Burst(Vector3 p, float t, float radius, int count, Color c, float lift = .72f)
    {
        float outwards = 1-(1-t)*(1-t);
        for (int i = 0; i < count; i++)
        {
            float yaw = i * 2.399963f + p.Z * .33f;
            float speed = .52f + .48f * Mathf.Sin(1.474f*i + 1);
            var axis = Dir(yaw) * (.4f+speed) + Vector3.Up * (lift * (1.25f-speed));
            var at = p + axis * (outwards * radius) - Vector3.Up * (t*t*.56f);
            var shade = i % 3 == 0 ? Snow : c;
            Needle(at, axis, (.13f + .36f * speed) * (1-t), (.012f+.024f*speed)*(1-t), shade);
            if (i%3 == 1) Glow(at,.23f*(1-t),c,.7f);
        }
    }

    private void Wings(Vector3 p, float t, int n, float radius)
    {
        for (int i=0; i<n; i++)
        {
            float angle = i * 2.4f + 1.6f*t;
            var at = p + Dir(angle) * (radius * (.2f+.77f*t)) + Vector3.Up * (.32f+t*1.1f+.23f*Mathf.Cos(i*1.62f));
            float open = .22f+.87f*Mathf.Abs(Mathf.Cos(i+t*14f));
            float span = (.14f+.082f*Mathf.Abs(Mathf.Sin(i*3.711f)))*(1-.72f*t);
            for (int s=-1; s<=1; s+=2)
            {
                var axes=Basis.FromEuler(new(.31f,angle+Mathf.Pi,open*s))*Basis.FromScale(new(span*s,span,span));
                wings.Put(at,axes, i%3==0 ? Gold : Hot);
            }
            Needle(at,Dir(angle),span*.9f,.012f,Snow);
            Glow(at,.39f,Hot,1-t);
        }
    }

    private void Bullets(Duel d)
    {
        foreach (var s in d.Shots)
        {
            float back=Mathf.Clamp(d.Frame-clock,0,1);
            float y = s.Friendly ? .97f + .16f*Mathf.Sin((s.Life+back)*.3f) : .34f;
            Vector3 p = At(s.Position-s.Velocity*(back/Duel.Hz),y);
            var v = At(s.Velocity).Normalized();
            Color col = s.RelicShot ? Gold : s.Friendly ? (d.Character == Hero.NineTail ? Lilac : Jade) :
                s.Hue switch { 0=>Wine,3=>Jade,4=>new("fe2170"),_=>new("ff6825") };
            float size = s.Friendly ? .137f : s.Radius;
            if(s.Hue==2 && !s.Friendly)
            {
                Bat(p,Mathf.Atan2(v.X,v.Z)+Mathf.Pi,.29f,(s.Life+back)*.43f,true);
                orbs.Put(p, Basis.Identity.Scaled(Vector3.One*.097f),Wine);
                continue;
            }
            if (!s.Friendly && !d.InWaves && s.Hue!=1)
            {
                // A red cut gemstone with a glinting spine and a short gold
                // barb on each side. Its waist is the collision diameter.
                Vector3 across=v.Cross(Vector3.Up);
                Needle(p,v,size*4.32f,size,new("bf0a36"));
                Needle(p+Vector3.Up*.065f,v,size*3.79f,size*.43f,new("ff2d54"));
                Needle(p+Vector3.Up*.116f,v,size*2.83f,.017f,Snow);
                for(int k=-1;k<=1;k+=2)
                {
                    var edge=p+across*(size*.69f*k)+Vector3.Up*.066f;
                    Needle(edge,v-across*(k*.51f),size*1.91f,.018f,new("ff8790"));
                }
            }
            else orbs.Put(p, Basis.Identity.Scaled(Vector3.One*size),col);
            Glow(p,size*3.25f,col,.85f);
            Glow(new Vector3(p.X,.035f,p.Z),size*1.6f,col,.48f);
            if (s.Friendly || d.InWaves || s.Hue==1)
                Needle(p-v*(s.Friendly ? .35f : .19f), -v, s.Friendly ? .76f : .42f, size*.6f, col);
            if (s.Friendly) Glow(p-v*.36f,.35f,accent,.91f);
            if (s.RelicShot)
            {
                Star(p,.24f,Snow,.89f);
                Bolt(p-v*.84f,p,.068f,Gold,.88f,.075f);
            }
            if (s.Hue==4 && !s.Friendly)
            {
                Needle(p,v,.64f,.085f,Gold);
                Needle(p-v*.32f,v,.47f,.045f,Garnet);
            }
            if (s.Friendly && d.Character==Hero.NineTail)
            {
                float bend=.26f*Mathf.Sin((s.Life+back)*.38f);
                Bolt(p-v*.89f+Vector3.Up*.15f,p,.071f,Amethyst,.89f,bend);
                Needle(p-v*.33f+v.Cross(Vector3.Up)*bend,v,.18f,.036f,Gold);
            }
        }
    }

    public void Present(Duel d, Color color, int extra = 0)
    {
        if (!Visible) return;
        encounter=d;
        accent = color;
        tailTick=extra;
        var next=At(d.Position);
        if (d.Frame!=sampledHero)
        {
            previousHero=sampledHero<0 || (next-currentHero).LengthSquared()>10 ? next : currentHero;
            currentHero=next;
            sampledHero=d.Frame;
        }
    }

    public override void _Process(double delta)
    {
        if (encounter==null || Frozen || !Visible) return;
        var d=encounter;
        int extra=tailTick;
        float f=Mathf.Clamp((float)Engine.GetPhysicsInterpolationFraction(),0,1);
        clock=Mathf.Max(0,d.Frame+extra-1+f);
        if (clock<=lastClock) return;
        lastClock=clock;
        renderHero=previousHero.Lerp(currentHero,f);
        silk.ClearSurfaces();
        writing = false;
        Decay();
        RiteTick(d);
        BloodTick(d);
        if(extra!=0) bulwark.Visible=false;
        if (extra == 0)
        {
            Bullets(d);
            Approach(d);
            var hero = renderHero+Vector3.Up*.06f;
            float face = Mathf.Atan2(d.Facing.X,d.Facing.Y);
            Ribbon(hero, .53f,.067f,face,3.27f,0,Gold,.62f);
            Needle(hero+Dir(face)*.67f,Dir(face),.19f,.048f,Gold);
            for (int i=0; i<d.Snow; i++)
            {
                float a = i*Mathf.Tau/3f+clock*.039f;
                var at = hero+Dir(a)*.7f+Vector3.Up*(.76f+.18f*Mathf.Sin(a*2f));
                Needle(at,Vector3.Up,.17f,.048f,Gold);
                Glow(at,.21f,Gold,.7f);
            }
            Barrier(d,hero,face,accent);
            // Hero-specific charges sit above the shoulders, separate from
            // the gold stars circling the waist that empower Q.
            for (int i=0;i<d.Stored;i++)
            {
                float a=face+Mathf.Pi+(i-1)*.96f;
                var at=hero+Dir(a)*.84f+Vector3.Up*(1.43f+.16f*(i%2)+.075f*Mathf.Sin(clock*.086f+i));
                if(d.Character==Hero.NineTail)
                {
                    Glow(at,.37f,Lilac,.92f);
                    Needle(at,Vector3.Up+Dir(a)*.32f,.27f,.087f,Snow);
                }
                else
                {
                    var axis=Vector3.Up+Dir(a)*(d.Character==Hero.Redwing ? 1.55f : .43f);
                    Facet(at,axis,.38f,.078f,accent,.97f,clock*.069f+i);
                    Glow(at,.29f,accent,.62f);
                }
                Star(at,.14f,Snow,.9f);
            }
            if (d.Veil) Ribbon(hero,1.65f,.31f,clock*.037f,Mathf.Tau,0,Lilac,.76f,.02f,.26f);
            if (d.Warning && d.Move == Pattern.Lance)
            {
                float u = d.MoveTick/(float)d.Windup;
                var tip = At(d.Origin,1.51f);
                var forward = At(d.BossFacing);
                Gungnir(tip,forward,u);
            }
            if (d.Move == Pattern.Broken)
                Ribbon(At(d.Targets[0].Position,.07f),1.38f,.23f,clock*.039f,Mathf.Tau,0,Gold,.9f,.05f);
        }

        for (int i=acts.Count-1; i>=0; i--)
        {
            Act a=acts[i];
            float age=Mathf.Max(0,clock-a.Start);
            if (age>=a.Cue.Frames) { acts.RemoveAt(i); continue; }
            Draw(a,age);
        }
        if (writing) silk.SurfaceEnd();
        bats.Flush();
        glows.Flush();
        crystals.Flush();
        flares.Flush();
        points.Flush();
        orbs.Flush();
        wings.Flush();
    }

    private void Draw(Act act, float age)
    {
        var e=act.Cue;
        float t=age/(float)e.Frames, fade=1-t, ease=1-fade*fade;
        Vector3 a=At(e.From), b=At(e.To);
        var rel=e.To-e.From;
        float yaw = Mathf.Atan2(rel.X,rel.Y);
        var up=Vector3.Up;
        float r=e.Radius;
        bool fox=act.Hero==Hero.NineTail, blade=act.Hero==Hero.Redwing;
        var c=accent;
        switch(e.Kind)
        {
            case Cue.Store:
                Star(a+up*1.71f,.52f*fade,c,fade);
                break;
            case Cue.Unseal:
                for(int i=0;i<e.Value;i++)
                {
                    var start=a+up*1.6f-Dir(yaw+(i-1)*.9f)*.8f;
                    var end=b+up*(.81f+i*.13f);
                    var sparkTip=start.Lerp(end,Mathf.Min(1,ease*1.55f));
                    Bolt(start.Lerp(sparkTip,t),sparkTip,.115f*fade,c,fade,(i-1)*.45f);
                    Star(sparkTip,.38f*fade,Snow,fade);
                }
                break;
            case Cue.Prime:
                // Both arcs use the very same centre/radius and fuse as the
                // detonation test. Cool colours keep them distinct from tells.
                Ribbon(a+up*.064f,r,.065f,0,Mathf.Tau,0,accent,.52f);
                Ribbon(a+up*.085f,r*(1-t),.12f,t*4,Mathf.Tau,0,Gold,.82f);
                for (int i=0;i<6;i++)
                {
                    var radial=Dir(i*Mathf.Tau/6+t*.79f);
                    Star(a+radial*r+up*(.1f+.24f*t),.19f,Gold,.94f);
                }
                break;
            case Cue.Burst:
                Ribbon(a+up*.12f,r*ease,.31f,t,Mathf.Tau,0,c,fade);
                Burst(a+up*.24f,t,r*.67f,20,c);
                Glow(a+up*.41f,1.41f,Gold,fade*fade);
                break;
            case Cue.Resonate:
                Ribbon(a+up*(1.2f+.54f*t),.57f,.09f,4*t,4.3f,.18f,Gold,fade);
                break;
            case Cue.Attune:
            case Cue.Ascend:
                for (int i=0;i<9;i++)
                {
                    var dir=Dir(Mathf.Tau*i/9+ease*1.25f);
                    var p=a+dir*(.44f+r*fade*fade)+up*(.24f+1.34f*ease);
                    Star(p,.32f,Gold,Mathf.Sin(t*Mathf.Pi));
                    Needle(p,up,.32f*fade,.045f*fade,c);
                }
                break;
            case Cue.Cut:
                if (fox)
                {
                    Ribbon(a+up*.81f,1.48f,.47f,yaw-.7f+ease*1.2f,1.64f,.63f,c,fade,.02f,.16f);
                    break;
                }
                if (age<2) break;
                int side=e.Value%2==1 ? 1 : -1;
                float sweep=Mathf.SmoothStep(.12f,.6f,t);
                float arc=.38f+1.71f*sweep;
                float mid=yaw+side*(arc*.5f-1.045f);
                float alpha=Mathf.Min(1,fade*1.69f);
                float slope=e.Value switch {1=>.79f,2=>-.44f,3=>1.41f,_=>-1.38f};
                ScatterStrokes(a,r,yaw,side,t,blade ? Hot : Jade);
                var pivot=a+up*(.96f-.18f*t);
                Ribbon(pivot,r*.96f,.43f,mid,arc,slope,blade ? Garnet : Azure,alpha,0,.21f);
                Ribbon(pivot+up*.053f,r*.979f,.093f,mid,arc,slope,blade ? Gold : Snow,alpha*.93f);
                Ribbon(a+up*.68f,r*.79f,.15f,mid+.09f,arc,-side*.32f,c,alpha*.72f);
                if (e.Value==4)
                {
                    Ribbon(a+up*.83f,r,.34f,yaw,2.09f,1.24f,Gold,alpha);
                    if (blade) Wings(a+Dir(yaw)*1.27f,t,6,1.03f);
                }
                break;
            case Cue.Hit:
                Touch(act,a,b,t);
                break;
            case Cue.Swoop: case Cue.Crush: case Cue.Block: case Cue.Barrage: case Cue.Vanish:
                WatchEffect(e,a,b,t); break;
            case Cue.Hurt:
                Burst(a+up*.85f,t,1.24f,14,Wine);
                Glow(a+up*.86f,.91f,Wine,fade);
                break;
            case Cue.Dodge:
            case Cue.Dash:
            case Cue.Return:
            case Cue.Counter:
                bool dodge=e.Kind==Cue.Dodge;
                bool prime=e.Kind is Cue.Counter or Cue.Return || e.Value>0;
                var tone=prime ? Gold : c;
                var tip=e.Kind is Cue.Dodge or Cue.Dash ? a.Lerp(b,Mathf.Min(1,ease*1.55f)) : b;
                for(int j=-1; j<=1; j++)
                    Bolt(a+up*(.72f+j*.18f),tip+up*(.88f-j*.16f),dodge ? .074f : prime ? .22f : .13f,
                        j==0 ? tone : c,fade,j*(dodge ? .29f : .64f));
                Glow(tip+up*.74f,dodge ? .39f : .86f,tone,fade);
                if (blade && !dodge) Wings(a.Lerp(tip,.5f),t,7,1.31f);
                break;
            case Cue.Frost:
                if (fox)
                {
                    Bolt(a+up,b+up*.12f,.16f,Lilac,fade);
                    Filament(a+up,b+up*.27f,t,.031f,Amethyst,1.75f);
                    break;
                }
                Ribbon(a+up*.19f,r,.36f,yaw,2.0944f,.08f,c,fade,0,.138f);
                Ribbon(a+up*.29f,r*(.2f+.78f*ease),.26f,yaw,2.0944f,0,Gold,fade*.76f);
                if (blade)
                {
                    var f=Dir(yaw);
                    var lateral=f.Cross(up);
                    for (int j=-1;j<=1;j+=2)
                    {
                        var bladeEdge=(lateral*j+f*.83f+up*.33f).Normalized();
                        var point=a+f*(r*.52f)+up*(.71f+ease*.16f);
                        Scar(point,bladeEdge,up+f*.44f,r*1.14f,.23f,t,j==1 ? Hot : Gold);
                        for (int k=0;k<4;k++)
                        {
                            var glint=a+Dir(yaw+j*(.2f+k*.235f))*(r*(.43f+.49f*ease));
                            Needle(glint+up*(.15f+.74f*ease),bladeEdge,.61f*fade,.069f*fade,Garnet);
                            Glow(glint+up*.68f,.23f,Hot,fade);
                        }
                    }
                    Wings(a+f*1.45f,t,17,2.1f);
                }
                else Glacier(a,yaw,r,t);
                break;
            case Cue.Ring:
            case Cue.Seal:
                if (fox && e.Kind==Cue.Ring)
                {
                    float ang=e.Value*Mathf.Tau/9f;
                    var at=a+Dir(ang)*(1.1f+.71f*ease)+up*(1.11f+.45f*t);
                    Glow(at,.68f,c,fade);
                    Needle(at,up+Dir(ang)*.65f,.76f*fade,.12f*fade,Lilac);
                    Ribbon(a+up*.28f,1.83f,.55f,ang+ease*1.96f,2.1f,.62f,c,fade);
                    break;
                }
                float radius=r*(.34f+.66f*ease);
                if (!blade && !fox)
                {
                    Shoal(a,r,t,e.Value);
                    break;
                }
                if (e.Value==0 || fox)
                    Ribbon(a+up*.11f,r,.134f,clock*.016f,Mathf.Tau,0,c,fade*.59f);
                if (blade)
                {
                    var edge=Dir(e.Value*2.4f);
                    for(int k=-1;k<=1;k+=2)
                    {
                        float angle=e.Value*2.4f+k*1.57f+ease*1.05f;
                        float swing=angle-1.32f;
                        Streamer(a,radius*.84f,swing,2.85f,.269f,.96f-k*.84f,k*1.67f,.19f,t*3.1f,Garnet.A*fade,Garnet);
                        Streamer(a,radius*.88f,swing,2.77f,.043f,1-k*.84f,k*1.68f,.193f,t*3.1f,.87f*fade,Gold);
                        Streamer(a,radius*.73f,swing+.23f,2.16f,.063f,.88f-k*.74f,k*1.47f,.23f,t*4.1f,.65f*fade,Hot);
                        Star(a+Dir(swing+2.74f)*radius*.84f+up*(.94f+k*.8f),.39f,Hot,fade);
                    }
                    if ((b-a).Length()<=r)
                        Scar(b+up,edge+up*.52f,edge.Cross(up),3.04f,.21f,t,e.Value%2==0 ? Hot : Gold);
                    Wings(a,t,8,radius);
                }
                else if (fox)
                {
                    float bloom=Mathf.Sin(Mathf.Pi*t);
                    for(int j=0;j<8;j++)
                    {
                        var radial=Dir(j*Mathf.Tau/8+clock*.026f);
                        var heart=a+radial*(radius*.55f)+up*(.18f+.63f*bloom);
                        var normal=radial.Cross(up);
                        var stalk=(radial*.82f+up*(.46f+.53f*bloom)).Normalized();
                        Needle(heart,stalk,bloom*.87f,bloom*.103f,j%2==0 ? Lilac : Hot);
                        Needle(heart+normal*.087f,stalk-normal*.22f,bloom*.67f,bloom*.046f,Gold);
                        Glow(heart,.44f,Lilac,bloom*.69f);
                    }
                    Glow(a+up*1.21f,.51f,Gold,bloom);
                }
                break;
            case Cue.Cataclysm:
            case Cue.Lance:
                Ruin(a,b,t,r,e.Kind==Cue.Cataclysm);
                Burst(a+up,t,1.8f,16,Wine);
                break;
            case Cue.Dive:
                Thorns(b,t,r);
                Burst(b+up*.11f,t,2.54f,38,Wine,1.17f);
                Ribbon(b+up*.18f,r,.41f,t*2,Mathf.Tau,0,Wine,fade,0,.35f);
                Ribbon(b+up*.12f,ease*r,.47f,-t,Mathf.Tau,0,Gold,fade);
                break;
            case Cue.Volley:
                Ribbon(a+up*.58f,r*ease,.26f,t*2,Mathf.Tau,0,Wine,fade,.07f);
                break;
            case Cue.Foxfire:
                Glow(a+up+Dir(yaw)*.56f,.69f,c,fade); break;
            case Cue.Shatter:
            case Cue.Perfect:
            case Cue.Awake:
            case Cue.Victory:
                if (e.Kind==Cue.Perfect) ParryPlume(a,b,t,act.Hero);
                var tint=e.Kind is Cue.Awake or Cue.Victory ? Wine : Gold;
                Burst(a+up,t,r*1.31f,42,tint,1.37f);
                Glow(a+up,1.97f,tint,fade);
                Ribbon(a+up*.18f,r*ease,.35f,t*4,Mathf.Tau,0,Gold,fade,.06f,.25f);
                break;
            case Cue.Graze:
            case Cue.Charge:
            case Cue.Heal:
            case Cue.Evade:
                var hue=e.Kind==Cue.Heal ? new Color("52ffb0") : Gold;
                Ribbon(a+up*(.26f+ease),.76f,.21f,3*t,5.84f,.3f,hue,fade);
                Burst(a+up*.75f,t,.72f,8,hue);
                break;
        }
    }
}
