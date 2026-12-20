using Astral.Core;
using Godot;

namespace Astral;

public partial class Hud
{
    private static readonly Color Copper=new("80512a"),Gilt=new("e4b969"),Gleam=new("ffe4a6"),Black=new("0c0713f5");
    private void JewelFrame(Vector2 p,float r,int sides,float turn,Color edge,float w)
    {
        for(int j=0;j<sides;j++)
        {
            var a=p+Vector2.Up.Rotated(turn+j*Mathf.Tau/sides)*r;
            var b=p+Vector2.Up.Rotated(turn+(j+1)*Mathf.Tau/sides)*r;
            Thread(a,b,j%2==0 ? edge : edge.Darkened(.31f),w);
        }
    }

    private void Crown(Vector2 p,float r)
    {
        DrawCircle(p,r+2,Black);
        Rim(p,r+1,Copper,2.25f);
        Rim(p,r-1,Gleam,1.27f);
        Rim(p,r-4,Brass,1.11f);
        for(int k=0;k<12;k++)
        {
            var n=Vector2.Up.Rotated(k*Mathf.Pi/6);
            var at=p+n*r;
            Plume(at-n,at+n*(k%3==0 ? 11 : 6),2.81f,Brass,Gleam);
            Gem(at,2.21f,Gleam);
        }
    }

    private void Lintel(Duel d,int tick)
    {
        if (d.InWaves) return;
        var b=d.Targets[0];
        float hp=b.Health/(float)b.MaxHealth;
        if(tick-lastTaken>4) scar=Mathf.MoveToward(scar,hp,.006f);
        var c=new Vector2(720,39);
        const float x=301,w=838;
        Facet(x-7,26,w+14,26,13,Black,Copper);
        Facet(x-2,29,w+4,20,9,new("21091b"),Gleam);
        Thread(new(x+8,31),new(x+w-8,31),Copper,2);
        if (scar>hp) DrawRect(new(x+9,33,(w-18)*scar,12),Gilt);
        float len=(w-18)*hp;
        if (len>0)
        {
            DrawRect(new(x+9,33,len,12),new("8e0a29"));
            DrawRect(new(x+9,34,len,8),new("ca0f33"));
            DrawRect(new(x+9,34,len,2),new("f95476"));
            Thread(new(x+9+len,33),new(x+9+len,45),Paper,1.8f);
        }
        float poise=d.Move==Pattern.Broken ? 1-d.MoveTick/(float)d.MoveLength : b.Stagger/(float)Duel.Poise;
        for(int s=-1;s<=1;s+=2)
        {
            var end=c+Vector2.Right*419*s;
            Vector2 outward=new(s,0);
            Gem(end,14,Black);Gem(end,11,Brass);Gem(end,8,Black);Gem(end,4,Gilt);
            Plume(end+outward*8,end+outward*41,3.79f,Gilt,Gleam);
            for(int k=-1;k<=1;k+=2)
            {
                Plume(end-outward*24+Vector2.Up*k*8,end+outward*14+Vector2.Up*k*19,2.8f,Brass,Gleam);
                Plume(c+outward*12+Vector2.Up*k*16,c+outward*63+Vector2.Up*k*16,2.55f,Copper,Gleam);
                Plume(c+outward*24+Vector2.Up*k*8,c+outward*42+Vector2.Up*k*23,2.1f,Gilt,Gleam);
            }
            var basePoint=c+outward*30+Vector2.Down*15;
            Thread(basePoint,basePoint+outward*367,new Color(Black,.77f),3.7f);
            if (poise>0) Thread(basePoint,basePoint+outward*367*poise,d.Move==Pattern.Broken?White:Gold,1.85f);
        }
        Crown(c,26);
        DrawCircle(c,19,new("5f0b27"));
        var moon=c+new Vector2(-1,0);
        DrawCircle(moon,13,new("ff475e"));
        DrawCircle(moon+new Vector2(5,-3),11,new("5f0b27"));
        Gem(c+new Vector2(4,-2),4,Gleam);
        if (d.Phase==2) Gem(c+Vector2.Down*28,4.2f,Rose);
        if(d.Warning || d.Move==Pattern.Broken || d.Flanks.Count>0 || d.Move==Pattern.Arrival)
        {
            string hint=d.Move switch
            {
                Pattern.Spear=>"神枪「贯穿红夜」  ·  横向脱离",
                Pattern.Lance=>"绯光贯影   /   右键迎击",
                Pattern.Dive=>"狱棘夜袭   /   离开红圈",
                Pattern.Broken=>$"架势击破    ·    伤害 +40%    {(d.MoveLength-d.MoveTick)/60f:F1} 秒",
                Pattern.Arrival=>d.Phase==1 ? "蕾米莉亚   ·   斯卡蕾特" : "红 月 初 升",
                _=>d.Flanks.Count>0 ? "蝠影夹击   /   侧移脱离" : Signs[(int)d.Move]
            };
            DrawStringOutline(body,new(470,93),hint,HorizontalAlignment.Center,500,16,5,Black);
            Center(hint,720,93,16,d.Move==Pattern.Broken ? Gold : White,body,500);
        }
    }

    private void NocturneBar(Duel d,int hero,int tick)
    {
        Lintel(d,tick);
        var accent=Tones[hero];
        for(int i=1;i<=4;i++)
        {
            float x=720+(i-2.5f)*82;
            var p=new Vector2(x,751);
            int cd=d.Cooldown(Codes[i]);
            bool hot=i==1 && d.Snow==3 || hero==1 && i==3 && d.Marks==6;
            Color ink=i==2 && hero==0 ? new("ff4a4f") : i==4 ? Paper : accent;
            Color bed=i==2 && hero==0 ? new("691329") : Beds[hero];
            if (i<4) Thread(p+Vector2.Right*28,p+Vector2.Right*53,Brass,2);
            if(i==1 || i==4)
            {
                int s=i==1 ? -1 : 1;
                var end=p+Vector2.Right*32*s;
                Plume(end,end+Vector2.Right*26*s,3.5f,Brass,Gleam);
                Gem(end+Vector2.Right*15*s,3.7f,Gilt);
            }
            DrawCircle(p,34,Black);
            DrawCircle(p,29,cd>0 ? new("111121") : bed);
            DrawCircle(p,23,new Color(Black,.48f));
            JewelFrame(p,34,8,0,hot ? Gleam : Gilt,2.2f);
            JewelFrame(p,34,4,Mathf.Pi*.25f,Brass,.9f);
            Rim(p,29,new Color(Gold,.57f),1);
            for(int j=0;j<8;j++)
            {
                var n=Vector2.Up.Rotated(j*Mathf.Pi/4);
                var a=p+n*31;
                Plume(a,a+n*(j%2==0 ? 8 : 5),3.5f,Gilt,Gleam);
                Gem(a,1.6f,White);
            }
            if(i==2 && d.Guarding)
            {
                var active=d.ParryReady ? Gleam : accent;
                DrawCircle(p,25,new Color(active,.16f));
                Rim(p,28,active,2.37f);
                CrestArt(hero,i,p,23,active);
                Gem(p+Vector2.Up*30,3.45f,White);
            }
            else if(cd==0)
            {
                CrestArt(hero,i,p,24,ink);
                if(hot) Rim(p,27,new Color(Gold,.66f+.26f*Mathf.Sin(tick*.13f)),2);
            }
            else
            {
                CrestArt(hero,i,p,24,new Color(ink,.19f));
                DrawCircle(p,21,new Color(Black,.69f));
                float alpha=1-cd/(float)d.CooldownLength(Codes[i]);
                if (alpha>0) DrawArc(p,27,-Mathf.Pi/2,Mathf.Tau*alpha-Mathf.Pi/2,44,accent,2,true);
                Center($"{cd/60f:F1}",p.X,p.Y+6,18,White,latin,58);
            }
            var font=i==2 ? body : latin;
            DrawStringOutline(font,new(x-20,802),Keys[i],HorizontalAlignment.Center,40,14,3,Black);
            Center(Keys[i],x,802,14,Gold,font,40);
        }
        for(int k=0;k<3;k++)
        {
            var p=new Vector2(695+25*k,696-Mathf.Abs(k%2)*4);
            var top=p+Vector2.Up*14;
            DrawColoredPolygon([top,p+new Vector2(-8,-1),p+new Vector2(-6,6),p+new Vector2(0,9),
                p+new Vector2(6,6),p+new Vector2(8,-1)],Brass);
            DrawCircle(p,6,k<d.Snow ? accent : Black);
            Plume(p,top+Vector2.Down*3,4.71f,k<d.Snow ? accent : Black,k<d.Snow ? White : Slate);
            if (k<d.Snow) DrawCircle(p+new Vector2(-2,-2),1.45f,White);
        }
        var anchor=new Vector2(61,757);
        DrawTextureRect(shade,new(0,712,349,89),false,new Color(1,1,1,.67f));
        DrawCircle(anchor,27,Black);
        Rim(anchor,27,Gilt,1.35f);
        CrestArt(hero,hero==0 ? 2 : 3,anchor,21,accent);
        Text(Names[hero],99,743,18,White,title);
        Text(d.Health.ToString(),233,744,17,White,latin);
        Facet(86,752,195,12,6,Black,Brass);
        if(d.Health>0) DrawRect(new(94,755,1.78f*d.Health,6),d.Health<25 ? Rose : accent);
        if(hero==1)
            for(int k=0;k<6;k++) Gem(new(104+k*19,778),4.5f,k<d.Marks ? Rose : new("524653"));
        int roll=d.Cooldown(Skill.Dodge);
        if(roll>0) DrawArc(anchor,30,-Mathf.Pi/2,Mathf.Tau*(1-roll/(float)d.CooldownLength(Skill.Dodge))-Mathf.Pi/2,48,Gold,2,true);
        if (d.Frame<275 || Arena.Paused || !Arena.FocusLock || Arena.Muted)
        {
            var help=!Arena.FocusLock ? "L  自由瞄准" : Arena.Muted ? "M  已静音" : "右键  格挡    空格  闪避    Esc  招式";
            if (d.Frame<275)
            {
                string movement=Arena.CursorDrive ? "左键点地移动 · 点敌追击    F2 切换" : "WASD 移动 · 左键连击    F2 切换";
                DrawStringOutline(body,new(1116,739),movement,HorizontalAlignment.Center,310,16,4,Black);
                Center(movement,1271,739,16,Paper,body,310);
            }
            DrawStringOutline(body,new(1116,768),help,HorizontalAlignment.Center,310,16,4,Black);
            Center(help,1271,768,16,Paper,body,310);
        }
    }
}
