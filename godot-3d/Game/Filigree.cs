using System;
using Astral.Core;
using Godot;

namespace Astral;

public partial class Hud
{
    private static readonly Color Paper=new("fff2d6"), Brass=new("c69958"), Navy=new("090f20f4"), Slate=new("1e2942"),
        Plum=new("411c36"), Tide=new("133653"), Orchid=new("38234c");
    private static readonly Color[] Beds=[Tide,Plum,Orchid];
    private readonly GradientTexture2D duskShade=new()
    {
        Width=1,Height=192,FillFrom=Vector2.Zero,FillTo=Vector2.Down,
        Gradient=new Gradient {Colors=[new("05081800"),new("05081892"),new("050818ef")],Offsets=[0,.46f,1]}
    };

    private void Thread(Vector2 a,Vector2 b,Color c,float width=1)=>DrawLine(a,b,c,width,true);
    private void Rim(Vector2 p,float r,Color c,float width=1)=>DrawArc(p,r,0,Mathf.Tau,68,c,width,true);

    // Compact facets and translucent enamel rather than scaling a corner sprite.
    private void Facet(float x,float y,float w,float h,float k,Color fill,Color border)
    {
        Vector2[] poly=[new(x+k,y),new(x+w-k,y),new(x+w,y+k),new(x+w,y+h-k),
            new(x+w-k,y+h),new(x+k,y+h),new(x,y+h-k),new(x,y+k)];
        DrawColoredPolygon(poly,fill);
        DrawPolyline(poly,border,1,true);
        Thread(poly[^1],poly[0],border);
    }

    private void Plume(Vector2 basePoint,Vector2 tip,float width,Color c,Color vein)
    {
        var d=tip-basePoint;
        var n=d.Orthogonal().Normalized()*width;
        var h=basePoint+d*.55f;
        DrawColoredPolygon([basePoint,h+n,tip,basePoint+d*.39f-n*.68f],c);
        Thread(basePoint+d*.18f,tip,vein,1);
    }

    private void FeatherPair(Vector2 root,int dir,float len,Color line)
    {
        var a=new Vector2(dir,0);
        for(int i=0;i<3;i++)
        {
            Vector2 b=root+a*(i*5);
            Plume(b,b+a*(len-i*7)+Vector2.Up*(8+i*7),2.8f-i*.34f,
                new Color(line,.29f+i*.12f),new Color(line,.84f));
        }
    }

    private void HeroSeal(int hero,Vector2 p)
    {
        const int n=52;
        Vector2[] points=new Vector2[n],uv=new Vector2[n];
        for(int k=0;k<n;k++)
        {
            var dir=Vector2.Up.Rotated(Mathf.Tau*k/n);
            points[k]=p+dir*39.4f;
            uv[k]=new Vector2(.5f,.48f)+dir*.466f;
        }
        DrawCircle(p,46,Navy);
        DrawPolygon(points,new Color[] {Colors.White},uv,icons[hero]);
        Rim(p,39.4f,new Color(Gold,.83f),1.35f);
        DrawArc(p,43.5f,.35f,Mathf.Tau-.22f,58,Brass,1.6f,true);
        DrawArc(p,46f,2.49f,4.34f,24,Tones[hero],1.2f,true);
        Gem(p+new Vector2(0,43),5.4f,Gold); Gem(p+new Vector2(0,43),2.9f,Beds[hero]);
    }

    private void HeroMeter(Duel d,int hero,int tick)
    {
        var accent=Tones[hero];
        DrawTextureRect(shade,new(0,7,455,122),false,new Color(1,1,1,.94f));
        Thread(new(79,21),new(323,21),new Color(Brass,.58f));
        Gem(new(329,21),3.4f,Gold);
        Text(Names[hero],126,48,24,White,title);
        Text(d.Health.ToString(),246,47,23,d.Health<=29 ? Rose : accent,latin,52);
        Text("/ 100",298,47,14,Muted,latin);
        Facet(103,56,237,13,6,Navy,new Color(Brass,.9f));
        float hp=d.Health/100f;
        if (hp>0)
        {
            float end=111+221*hp;
            var ink=d.Health<26 ? Rose : accent;
            DrawRect(new(111,59,end-111,7),ink.Darkened(.17f));
            DrawRect(new(111,59,end-111,2),ink.Lightened(.5f));
            Thread(new(end,58),new(end,67),Paper,2);
            for(int i=1;i<=3;i++) Thread(new(111+55*i,59),new(111+55*i,66),new Color(Navy,.6f));
        }
        for (int i=0;i<3;i++)
        {
            var p=new Vector2(137+25*i,87);
            Gem(p,8.3f,Brass);
            Gem(p,7,Navy);
            Gem(p,5.3f,i<d.Snow ? Gold : Slate);
            if (i<d.Snow) Gem(p,2,White);
        }
        Text(d.Snow==3 ? "Q 已强化" : "星辉",207,92,14,d.Snow==3 ? Gold : Muted);
        HeroSeal(hero,new(67,64));
        if (hero==1)
        {
            Text("蝶印",124,118,14,Muted);
            for(int i=0;i<6;i++)
            {
                var p=new Vector2(173+i*21,113);
                var ink=i<d.Marks ? Rose : new Color("7d647a");
                Plume(p,p+new Vector2(-7,-6),2.8f,ink,ink);
                Plume(p,p+new Vector2(7,-6),2.8f,ink,ink);
                Gem(p,2.5f,i<d.Marks ? Gold : Slate);
            }
        }
        Facet(1134,23,279,68,13,new("091125ce"),new("ac916881"));
        Text($"{d.Frame/3600:00}:{d.Frame/60%60:00}",1153,52,24,Paper,latin);
        Thread(new(1230,35),new(1230,56),Line);
        Text(Arena.FocusLock ? "L  锁定" : "L  自由",1246,50,15,Gold);
        Text(Arena.Muted ? "M  静音" : "M  音效",1321,50,15,Muted);
        Text("Esc   暂停与招式       Tab   换人",1154,77,15,Muted);
    }

    // All six crests are drawn at native viewport scale. School emblems change
    // silhouette as well as colour. Cooldown numbers never obscure a ready key.
    private void CrestArt(int hero,int i,Vector2 p,float r,Color ink)
    {
        var side=new Vector2(.68f,-.733f);
        var gold=new Color(Gold,ink.A);
        var baseInk=new Color(ink,.41f*ink.A);
        void LineAt(float x,float y,float a,float b,Color c,float w=1.6f)=>
            Thread(p+new Vector2(x,y)*r,p+new Vector2(a,b)*r,c,w);
        void Loop(float radius,float a,float b,Color c,float w=1.65f)=>
            DrawArc(p,r*radius,a,b,33,c,w,true);
        void Petal(Vector2 from,Vector2 to,float w,Color col)=>Plume(p+from*r,p+to*r,w*r,col,ink);
        if (i==0)
        {
            if(hero==2)
            {
                for(int k=-2;k<=2;k++)
                {
                    var n=Vector2.Up.Rotated(k*.50f);
                    Petal(Vector2.Down*.62f,n*.75f+Vector2.Right*.13f,.108f,ink);
                }
                Loop(.72f,.45f,2.89f,gold);
                return;
            }
            var a=side;
            Plume(p-a*r*.52f,p+a*r,.16f*r,ink,Paper);
            Plume(p-a*r*.95f,p-a*r*.40f,.07f*r,gold,Paper);
            var cross=a.Orthogonal()*r*.33f;
            Thread(p-a*r*.42f-cross,p-a*r*.42f+cross,gold,2.4f);
            Loop(.81f,2.83f,4.81f,baseInk);
            Loop(.81f,-.26f,1.56f,gold,1.1f);
            if(hero==0) Gem(p+Vector2.Left*r*.52f,3.1f,gold);
        }
        else if(i==1)
        {
            for(int k=-1;k<=1;k++)
            {
                var off=new Vector2(-.15f*Mathf.Abs(k),k*.31f);
                Petal(new Vector2(-.96f+Mathf.Abs(k)*.27f,0)+off,new Vector2(.98f,0)+off,.077f,k==0 ? gold : ink);
            }
            LineAt(.12f,-.69f,.94f,0,ink);LineAt(.94f,0,.12f,.69f,ink);
            LineAt(-.36f,-.68f,.32f,0,baseInk);LineAt(.32f,0,-.36f,.68f,baseInk);
        }
        else if(i==2)
        {
            if(hero==0)
            {
                Loop(.84f,-Mathf.Pi,0,ink,2.2f);
                for (int k=-2;k<3;k++) LineAt(0,-.76f,k*.39f,.05f,ink,1.25f);
                LineAt(-.86f,.05f,.86f,.05f,gold,2);
                LineAt(0,-.94f,0,.75f,gold,2);
                Loop(.16f,.3f,2.6f,gold);
            }
            else
            {
                Icon(p,2,r,ink);
                LineAt(-.34f,-.34f,0,-.52f,gold);LineAt(0,-.52f,.34f,-.34f,gold);
                Loop(.92f,.42f,1.30f,gold,1); Loop(.92f,1.84f,2.72f,gold,1);
            }
        }
        else if(i==4 && hero==0)
        {
            // Egret: split wing fans, curved neck, beak and trailing primaries.
            var body=p+new Vector2(-.09f,.16f)*r;
            for(int j=0;j<6;j++)
            {
                float t=j*.2f;
                var end=p+new Vector2(-.91f+.73f*t,-.23f-.67f*t)*r;
                Plume(body+new Vector2(-.13f*t,-.17f)*r,end,r*(.078f+.026f*t),ink,gold);
                var down=p+new Vector2(.014f+.74f*t,.83f-.43f*t)*r;
                Plume(body,down,.064f*r,ink,new Color(new Color("81cdff"),ink.A));
            }
            Petal(new(-.94f,.51f),new(.31f,-.02f),.112f,ink);
            LineAt(.13f,.13f,.38f,-.32f,ink,2.75f);
            LineAt(.38f,-.32f,.58f,-.41f,ink,2.58f);
            LineAt(.52f,-.42f,.94f,-.35f,gold,1.17f);
            Gem(p+new Vector2(.5f,-.391f)*r,2.05f,ink);
            Loop(.87f,1.81f,2.48f,gold,1.1f);
        }
        else if(i==3 && hero==1)
        {
            for(int j=-1;j<=1;j+=2)
            {
                var hilt=new Vector2(-j*.59f,.73f);
                var tip=new Vector2(j*.71f,-.8f);
                Petal(hilt,tip,.116f,ink);
                LineAt(-j*.56f,.69f,j*.61f,-.67f,gold,1.07f);
                LineAt(-j*.73f,.241f,-j*.14f,.73f,gold,1.8f);
            }
            Gem(p,4.03f,Paper);
            Loop(.78f,-2.41f,-.78f,ink);
        }
        else if(i==3 && hero==2)
        {
            for(int k=-2;k<=2;k++)
                Petal(new(0,.53f),new(.45f*k,-.68f+.29f*Mathf.Abs(k)),.17f,ink);
            Loop(.69f,.23f,2.91f,gold);
            Gem(p+Vector2.Down*.19f*r,3.68f,Paper);
        }
        else if(i==3 || i==4)
        {
            if (hero==1)
            {
                for(int s=-1;s<=1;s+=2)
                {
                    Petal(new(0,.17f),new(s*.93f,-.86f),.258f,ink);
                    Petal(new(0,.03f),new(s*.88f,-.13f),.133f,gold);
                    Petal(new(0,.07f),new(s*.56f,.76f),.199f,ink);
                    LineAt(0,-.06f,s*.19f,-.56f,gold,1.21f);
                    Gem(p+new Vector2(s*.51f,-.42f)*r,r*.082f,Paper);
                    if (i==4) Loop(.94f,s==1 ? -.36f : 1.78f,s==1 ? 1.33f : 3.52f,gold);
                }
                Plume(p+Vector2.Up*r*.36f,p+Vector2.Down*r*.59f,r*.083f,gold,Paper);
            }
            else if (hero==0)
            {
                for(int k=0;k<6;k++)
                {
                    var n=Vector2.Up.Rotated(k*Mathf.Tau/6);
                    Petal(n*.18f,n*.95f,.071f,ink);
                    for(int s=-1;s<=1;s+=2)
                        Thread(p+n*r*.45f,p+n.Rotated(.41f*s)*r*.72f,ink,1.31f);
                    if (i==4) Gem(p+n.Rotated(.52f)*r*.82f,2.21f,gold);
                }
                Gem(p,.235f*r,gold);Gem(p,.133f*r,White);
            }
            else
            {
                int count=i==3 ? 5 : 9;
                for(int k=0;k<count;k++)
                {
                    float a=(k-(count-1)*.5f)/(count-1)*2.88f;
                    var point=Vector2.Up.Rotated(a);
                    Petal(new(0,.49f),point*.91f,.57f/count+.045f,k%2==0 ? ink : gold);
                }
                Loop(.74f,.28f,2.86f,ink,1.6f);
                Gem(p,3,gold);
            }
        }
        else
        {
            Loop(.85f,-2.89f,.14f,gold,1.22f);
            Loop(.77f,.32f,2.72f,ink);
            Petal(new(-.91f,.53f),new(.89f,-.66f),.135f,ink);
            Petal(new(-.68f,.78f),new(.97f,-.19f),.079f,gold);
            Gem(p+new Vector2(-.45f,-.32f)*r,3.5f,ink);
        }
    }

    private void TechniqueBar(Duel d,int hero,int tick)
    {
        DrawTextureRect(duskShade,new(0,630,1440,180),false);
        var accent=Tones[hero];
        var bed=Beds[hero];
        string crest=Crests[(int)d.Inscription]+(d.Blessing==Boon.None ? "" : "   /   "+Gifts[(int)d.Blessing-1]);
        Thread(new(48,745),new(340,745),new Color(Brass,.73f));
        Gem(new(42,745),4,Gold);Gem(new(346,745),3,Gold);
        Star(new(57,718),11);
        Text(crest,84,728,21,Gold,title);
        Text(KeyText(Passive[hero]),45,774,16,Paper);
        Text(Arena.CursorDrive ? "左键  移动与追击" : "WASD  移动  ·  左键连击",1181,730,16,White);
        Rule(1178,1386,745,Brass);
        Text("右键  格挡     空格  闪避",1184,774,16,Gold);
        FeatherPair(new(412,727),-1,34,Gold);
        FeatherPair(new(1028,727),1,34,Gold);
        Thread(new(397,727),new(1043,727),new Color(Brass,.88f));
        for(int i=0;i<6;i++)
        {
            float x=445+i*110;
            var center=new Vector2(x,719);
            int cd=d.Cooldown(Codes[i]);
            float fill=Mathf.Clamp(1-cd/(float)d.CooldownLength(Codes[i]),0,1);
            bool on=cd==0 || i==0;
            bool hot=i==1 && d.Snow==3 || hero==1 && i==3 && d.Marks==6;
            float r=i==4 ? 38 : 33;
            Color ink=hot || i==4 ? Gold : on ? accent : Muted;
            if (i==4) center.Y-=3;
            if (hot && on)
            {
                float pulse=.5f+.5f*Mathf.Sin(tick*.12f);
                Rim(center,r+7+pulse*2,new Color(ink,.3f+.29f*pulse),1.48f);
                DrawCircle(center,r+5,new Color(ink,.16f));
            }
            DrawCircle(center,r+3,Navy);
            DrawCircle(center,r-2,on ? bed : Slate);
            DrawCircle(center,r-8,new Color(Navy,on?.48f:.83f));
            Rim(center,r+2,new Color(Brass,on?.93f:.64f),1.45f);
            Rim(center,r-3,new Color(ink,on?.54f:.23f));
            float offset=-Mathf.Pi/2;
            if(fill>.001f) DrawArc(center,r,offset,offset+Mathf.Tau*fill,54,on ? ink : accent,2.17f,true);
            for(int k=0;k<4;k++)
            {
                var n=Vector2.Up.Rotated(k*Mathf.Pi*.5f);
                Gem(center+n*(r+2),k==0 ? 3.9f : 2.6f,on ? Gold : Line);
            }
            CrestArt(hero,i,center,r*.71f,new Color(ink,on?1:.18f));
            if (!on)
            {
                DrawCircle(center,r*.76f,new Color(Navy,.76f));
                Center($"{cd/60f:F1}",x,center.Y+7,20,White,latin,65);
            }
            Facet(x-19,742,38,22,5,on ? Navy : new("192139"),hot ? Gold : Line);
            string key=i==0 ? "J" : Keys[i];
            Center(key,x,758,i is 2 or 5 ? 13 : 15,on ? Gold : Muted,i is 2 or 5 ? body : latin,38);
            Center(i==5 ? "闪避" : Skills[hero][i],x,787,16,on ? White : Muted,null,105);
        }
    }
}
