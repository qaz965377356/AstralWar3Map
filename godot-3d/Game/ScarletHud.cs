using Astral.Core;
using Godot;
using System.Collections.Generic;

namespace Astral;

public partial class Hud
{
    private readonly record struct Label(Effect Cue, int Start, Vector2 Drift,int Count=1);
    private readonly List<Label> numbers = new(40);
    private readonly Rect2[] occupied=new Rect2[48];
    private int watchLabels;
    private static readonly Color Rose = new("ff8494"), Deep = new("0a101fde"), Line = new("ac8d62");
    private static readonly Color[] Tones = [new("86eaf6"), new("ff8a9f"), new("e0a5ff")];
    private static readonly string[] Crests = ["回 响", "明 镜", "逐 星"];
    private static readonly string[] Gifts = ["流 风", "满 月", "余 烬"];
    private static readonly string[] CrestRules =
    [
        "普攻第四段追加追击，专属技冷却缩短 1 秒。",
        "精准格挡窗口延长，反击回复 10 点生命，反击冷却缩短。",
        "开局获得三层星辉，Q 及回击伤害提高 50%。"
    ];
    private static readonly string[][] GiftRules =
    [
        ["闪避时发射一束追星", "闪避冷却缩短至 0.77 秒"],
        ["终式伤害提高 40%", "冷却缩短至 8.5 秒"],
        ["立即回复 40 点生命", "此后承伤降低 25%"]
    ];
    private static readonly string[][] Notes =
    [
        ["四段伞击，末段重击破势", "冲至身前，满星追加回斩", "迎击反震，精准格挡重创首领", "扇形冰棱，消弹并大幅破势", "白鹭回旋，原地三轮冰潮"],
        ["连斩叠蝶印，最多六枚", "穿身斩叠两印，满星回切", "精准架刀反击并叠三印", "引爆蝶印，满印回复 6 点生命", "贴身六连斩，追随自身移动"],
        ["八米半追踪狐火，末段三发", "闪身放出狐火，满星五发", "灵幕消弹，迎击可以反制", "锁定落点，四次绽放并消弹", "连续唤出九束追踪灵火"]
    ];
    private static readonly string[] Passive =
    [
        "对准红枪按右键反击，破防时伤害提高 40%",
        "攒满六枚蝶印，再用专属技引爆并回血",
        "保持中距离，花阵在落点连续绽放四次"
    ];
    private Texture2D spellCard=null!, moonCard=null!;
    private static readonly string[] Signs = ["降临", "绯光贯影", "蝠群血环", "狱棘夜袭", "红月螺旋", "掠影", "破防", "红月", "终幕", "神枪突贯"];
    private string callout = "";
    private int called = -500, hurtAt = -500, lastTaken = -500;
    private float scar;
    private int bossHp;
    private readonly int[] lagHp=new int[5],touched=new int[5];
    private int blockAt=-100;
    private Vector2 woundDirection;
    private static readonly Rect2[] Opening = [new(79,392,560,80),new(79,482,560,80),new(79,572,560,80)];
    private static readonly Rect2[] Mid = [new(184,277,340,292), new(550,277,340,292), new(916,277,340,292)];
    internal static readonly Rect2 RedrawBox=new(585,595,270,48);
    private static readonly string[] StoredName=["冰棱","蝶刃","狐焰"];
    private static readonly string[] StoreRule=[
        "完美格挡收冰棱，专属技命中时释放",
        "引爆四枚以上蝶印，下一次 Q 命中追加回斩",
        "花阵命中蓄狐焰，普攻第四段追加追踪弹"
    ];
    private static readonly string[] BoonRule=["成功闪身蓄一层","终式起手蓄两层","受到伤害蓄一层"];
    private int procAt=-100,releaseAt=-100,lastSpent;

    public int DraftHit(Vector2 p)
    {
        var boxes = Arena.Planning ? Opening : Mid;
        for (int i=0; i<3; i++) if (boxes[i].HasPoint(p)) return i;
        return -1;
    }

    internal void Reset()
    {
        numbers.Clear();
        called = hurtAt = lastTaken = -500;
        bossHp = Duel.ScarletHealth;
        System.Array.Clear(lagHp);
        System.Array.Clear(touched);
        blockAt=-100;
        procAt=releaseAt=-100;
        scar = 1;
        hover = -1;
    }

    internal void Notify(Effect e)
    {
        var d = Arena.Duel;
        if (e.Kind==Cue.Resonate) procAt=d.Frame;
        if (e.Kind==Cue.Unseal) { releaseAt=d.Frame; lastSpent=e.Value; }
        if (e.Kind==Cue.Block) blockAt=d.Frame;
        if (e.Kind is Cue.Hit or Cue.Hurt or Cue.Heal)
        {
            if (numbers.Count == 40) numbers.RemoveAt(0);
            int lane=d.TotalHits%4;
            var v = e.Kind==Cue.Hit ? new Vector2((lane%2==0 ? 1 : -1)*(94+lane/2*37),lane/2*26)
                                    : new Vector2(-62,6);
            // Accumulate closely spaced hits on a single enemy. Do not merge
            // across slots or combine a player wound with a monster hit.
            int count=1;
            if (e.Kind==Cue.Hit)
            {
                if (d.InWaves) v=new(e.To.X<d.Position.X ? -58 : 58,-12);
                for(int i=numbers.Count-1;i>=0;i--)
                {
                    var prior=numbers[i];
                    if (d.Frame-prior.Start>(d.InWaves ? 16 : 9)) break;
                    if (prior.Cue.Kind!=Cue.Hit || prior.Cue.Actor!=e.Actor) continue;
                    count=prior.Count+1;
                    v=prior.Drift;
                    numbers.RemoveAt(i);
                    numbers.Add(new(e with {Value=e.Value+prior.Cue.Value,Radius=Mathf.Max(prior.Cue.Radius,e.Radius)},d.Frame,v,count));
                    break;
                }
            }
            if (count==1) numbers.Add(new(e,d.Frame,v));
            if (e.Kind == Cue.Hurt && blockAt!=d.Frame)
            {
                hurtAt=d.Frame;
                woundDirection=Arena.Screen(e.To)-Arena.Screen(e.From);
            }
            if (e.Kind==Cue.Hit && d.InWaves && e.Actor>=0)
            {
                lagHp[e.Actor]=Mathf.Max(lagHp[e.Actor],d.Targets[e.Actor].Health+e.Value);
                touched[e.Actor]=d.Frame;
            }
            if (e.Kind == Cue.Hit && !d.InWaves)
            {
                scar = Mathf.Max(scar,bossHp/(float)Duel.ScarletHealth);
                bossHp = d.Targets[0].Health;
                lastTaken = d.Frame;
            }
        }
        string note = e.Kind switch
        {
            Cue.Perfect => "完美反击",
            Cue.Shatter => d.InWaves ? "击破架势  ·  硬直" : d.Cooldown(Skill.Frost)==0
                ? $"破防  ·  按 {Arena.SignatureKey} 追击" : $"破防  ·  {Arena.SignatureKey} 冷却减 2.5 秒",
            Cue.Pressure => "夹击逼近  ·  破防打断",
            Cue.Block => "格挡  ·  减伤",
            Cue.Charge => "星辉已满  ·  Q 强化",
            Cue.Graze => "擦弹  +1",
            Cue.Evade => "闪身  +1",
            _ => ""
        };
        if (note.Length > 0 && (d.Frame-called > 18 || e.Kind is Cue.Perfect or Cue.Shatter or Cue.Charge or Cue.Pressure))
        {
            callout = note;
            called = d.Frame;
        }
        if (e.Kind == Cue.Awake) { numbers.Clear(); called = -500; }
    }

    private void Center(string s, float x, float y, int size, Color c, Font? font=null, float width=440) =>
        Text(s,x-width*.5f,y,size,c,font,width);

    private void Rule(float start, float end, float y, Color c)
    {
        DrawLine(new(start,y),new(end,y),new Color(c,.58f),1,true);
        Gem(new(start,y),2.8f,c);
        Gem(new(end,y),2.8f,c);
    }

    private void Icon(Vector2 p, int kind, float r, Color c)
    {
        void Edge(Vector2 a, Vector2 b, float w=1.65f) => DrawLine(p+a*r,p+b*r,c,w,true);
        void Arc(float rad, float a, float b, float w=1.6f) => DrawArc(p,r*rad,a,b,42,c,w,true);
        switch (kind)
        {
            case 0:
                for (int i=-1;i<2;i++) Edge(new(-.68f+i*.24f,.63f),new(.38f+i*.29f,-.72f),i==0 ? 2.4f : 1.1f);
                Edge(new(-.5f,-.43f),new(.52f,.52f),1); break;
            case 1:
                for(int j=0;j<2;j++)
                {
                    float x=-.68f+j*.65f;
                    Edge(new(x,-.58f),new(x+.6f,0)); Edge(new(x+.6f,0),new(x,.58f));
                }
                break;
            case 2:
                DrawPolyline([p+new Vector2(0,-.84f)*r,p+new Vector2(.68f,-.55f)*r,p+new Vector2(.52f,.31f)*r,
                    p+new Vector2(0,.84f)*r,p+new Vector2(-.52f,.31f)*r,p+new Vector2(-.68f,-.55f)*r,p+new Vector2(0,-.84f)*r],c,1.7f,true);
                Gem(p,r*.33f,c); break;
            case 3:
                for (int j=0;j<6;j++)
                {
                    Vector2 v=Vector2.Up.Rotated(j*Mathf.Tau/6);
                    Edge(v*.22f,v*.93f);
                    Edge(v*.41f,v.Rotated(.51f)*.71f,1.1f);
                }
                Gem(p,r*.23f,c); break;
            case 4:
                Arc(.68f,0,Mathf.Tau,1.2f);
                for(int i=0;i<4;i++)
                {
                    Vector2 n=Vector2.Up.Rotated(i*Mathf.Tau/4);
                    Edge(n,n.Orthogonal()*.24f);
                    Edge(n,-n.Orthogonal()*.24f);
                }
                Gem(p,.14f*r,c); break;
            default:
                Arc(.78f,-2.88f,.28f);
                Arc(.57f,.48f,3.1f);
                Edge(new(-.72f,.54f),new(.78f,-.61f),2);
                Gem(p,r*.18f,c); break;
        }
    }

    private void TechniqueList(float x, float y, int hero)
    {
        for (int i=0; i<5; i++)
        {
            float row=y+i*31;
            Facet(x,row-18,47,24,6,new("1b253b"),new("b9976b8a"));
            Text(Keys[i],x,row+1,14,Gold,null,47);
            Text(Skills[hero][i],x+64,row+1,17,White);
            Text(Notes[hero][i],x+162,row+1,16,Muted);
        }
    }

    private void DrawRelicDraft(Duel d)
    {
        int h=(int)d.Character;
        var tone=Tones[h];
        DrawRect(new(0,0,1440,810),new("060c1ce8"));
        Rule(365,541,133,Brass);
        Rule(899,1075,133,Brass);
        Center("S T A R F A L L     /     "+Crests[(int)d.Inscription],720,139,16,Gold);
        Center(d.InWaves ? "回廊遗珍" : "首领遗珍",720,203,49,White,title);
        Center(d.InWaves ? "选择一件遗珍，击败第二波敌人后自动进阶" : "首领重试点  ·  所选遗珍直接进阶",
            720,242,19,Paper,body,840);
        for (int i=0;i<3;i++)
        {
            var r=Relics.Get(d.Offer(i));
            var b=Mid[i];
            var p=b.GetCenter();
            bool on=Arena.Highlight==i;
            bool linked=r.Family==d.Inscription;
            Color ink=on ? Gold : linked ? tone : Muted;
            Facet(b.Position.X,b.Position.Y,b.Size.X,b.Size.Y,23,on ? new("38283a") : new("111c30"),ink);
            Facet(b.Position.X+7,b.Position.Y+7,b.Size.X-14,b.Size.Y-14,18,new Color(ink,.025f),new Color(ink,.35f));
            var icon=p+Vector2.Up*73;
            DrawCircle(icon,34,Navy);
            Rim(icon,34,ink); Rim(icon,30,new Color(ink,.39f));
            Icon(icon,r.Id switch
            {
                Relic.Riposte=>2,Relic.Bell=>4,Relic.Mist=>5,Relic.Afterglow=>3,
                Relic.TwinStars=>1,Relic.Starfall=>4,Relic.Wake=>5,Relic.Crescent=>1,_=>0
            },21,ink);
            if (on)
            {
                FeatherPair(icon+Vector2.Left*33,-1,29,ink);
                FeatherPair(icon+Vector2.Right*33,1,29,ink);
            }
            Center("0"+(i+1),p.X-127,p.Y-103,17,ink,latin,50);
            Center(linked ? "星印契合" : Crests[(int)r.Family],p.X+101,p.Y-103,15,linked ? Gold : Muted,body,104);
            Center(r.Name,p.X,p.Y-1,29,White,title,310);
            Center(RelicTrigger(r,d.Character),p.X,p.Y+35,16,ink,body,310);
            Center(r.Effect.Replace("专属蓄力",StoredName[h]),p.X,p.Y+64,17,Paper,body,310);
            Rule(p.X-118,p.X+118,p.Y+82,new Color(ink,.62f));
            Center("进阶  ·  "+r.Ascension.Replace("专属蓄力",StoredName[h]),p.X,p.Y+113,15,Gold,body,312);
        }
        var refresh=RedrawBox;
        Facet(refresh.Position.X,refresh.Position.Y,refresh.Size.X,refresh.Size.Y,14,Navy,d.CanRedraw ? Gold : Slate);
        Center(d.CanRedraw ? "V    换一组   ·   1 次" : "已换一组",720,626,18,d.CanRedraw ? Gold : Muted);
        Center(StoreRule[h],720,692,18,tone,body,850);
        Center("战斗暂停中     /     1  2  3  选取     ·     方向键切换     ·     Enter  确定",720,737,16,Muted,body,830);
    }

    private static string RelicTrigger(RelicRule rule,Hero hero) =>
        hero==Hero.NineTail && rule.Id is (Relic.TwinStars or Relic.Weave)
            ? "普攻第四段锁定目标" : rule.Trigger;

    private void DrawBuild(Duel d,int h)
    {
        if (d.Passing || Arena.Finished || Arena.Paused) return;
        var accent=Tones[h];
        float y=Arena.Detailed ? 656 : 673;
        bool spent=d.Frame-releaseAt<24 && d.Stored==0;
        string spend=d.Stored==0
            ? h==0 ? "完美格挡蓄力" : h==1 ? "引爆四印蓄力" : "花阵命中蓄力"
            : h==0 ? Arena.SignatureKey+" 扇扫释放" : h==1 ? "Q 命中回斩" : "第四击追射";
        Facet(34,y-26,289,37,11,new("09132add"),new Color(accent,.54f));
        Text(StoredName[h],51,y,17,accent);
        for(int i=0;i<Duel.Capacity;i++)
        {
            var c=new Vector2(115+24*i,y-7);
            bool lit=spent && i<lastSpent;
            Gem(c,9,i<d.Stored || lit ? Gold : Slate);
            Gem(c,5,i<d.Stored ? accent : lit ? Paper : Navy);
        }
        Center(spent ? $"释放 {lastSpent} 层" : spend,247,y,16,d.Stored>0 || spent ? Gold : Muted,body,125);
        if (d.Equipped==Relic.None) return;
        var rule=Relics.Get(d.Equipped);
        bool triggered=d.Frame-procAt<30;
        string state=triggered ? "触发" : d.Ascended ? "进阶" : "已装备";
        Facet(34,y-65,289,34,10,triggered ? new("56313bf0") : Deep,triggered ? Gold : Line);
        Text(rule.Name,51,y-42,16,Gold);
        Center(state+"  ·  "+d.RelicTriggers+" 次",231,y-42,15,triggered ? Paper : Muted,body,158);
    }

    private void DrawDraft()
    {
        var d=Arena.Duel;
        if (d.AwaitingRelic) { DrawRelicDraft(d); return; }
        if (Arena.Planning)
        {
            DrawTextureRect(shade,new(0,0,1032,810),false);
            Star(new(99,68),19);
            Text("I     /     S C A R L E T    N O C T U R N E",136,75,17,Gold,latin);
            Rule(485,638,68,Gold);
            Text(Names[(int)d.Character],76,146,52,White,title);
            Text(Style[(int)d.Character],341,138,19,Tones[(int)d.Character]);
            TechniqueList(80,193,(int)d.Character);
            Text(StoreRule[(int)d.Character],80,342,15,Tones[(int)d.Character]);
            Text("选择起始星印",80,370,22,Gold);
            Text(Arena.CursorDrive ? "F2  鼠标移动  ·  Q W R" : "F2  WASD 移动  ·  Q F R",427,369,16,Muted);
            for (int i=0;i<3;i++)
            {
                Rect2 box=Opening[i]; bool on=Arena.Highlight==i;
                Color tone=on ? Gold : Muted;
                var pos=box.Position;
                Facet(pos.X,pos.Y,box.Size.X,box.Size.Y,15,on?new("422d3ced"):new("101c2eeb"),on ? Gold : new("53607b"));
                if (on) FeatherPair(pos+new Vector2(0,50),-1,27,Gold);
                var emblem=pos+new Vector2(41,40);
                DrawCircle(emblem,28,Navy);
                Rim(emblem,29,new Color(tone,.64f));
                Rim(emblem,25,new Color(tone,.27f));
                Icon(emblem,i==0 ? 0 : i==1 ? 2 : 4,21,tone);
                Text(Crests[i],pos.X+83,pos.Y+32,23,White,title);
                Text(KeyText(CrestRules[i]),pos.X+84,pos.Y+61,16,on ? White : Muted);
                Text("0"+(i+1),pos.X+506,pos.Y+31,17,tone,latin);
            }
            Text(Arena.CheckpointPlan ? "首领重试点     /     直接选择进阶遗珍" : "首战选遗珍     /     次战进阶     /     半血获祝福",81,694,18,White);
            Text("1 / 2 / 3  选印出战      Enter  确定      Tab  返回选人",81,729,16,Muted);
            if (Arena.BossUnlocked) Text(Arena.CheckpointPlan ? "P   切换至完整关卡" : "P   切换至首领重试点",81,763,16,Gold);
            Facet(816,651,452,102,18,new("180f20e2"),new("b88b73"));
            Rule(846,1238,654,Rose);
            FeatherPair(new(819,700),-1,36,Rose);
            FeatherPair(new(1265,700),1,36,Rose);
            Center("蕾米莉亚  ·  斯卡蕾特",1042,700,31,White,title);
            Center("红魔之主     /     双阶段符卡战",1042,735,17,new("ffb1b8"));
            return;
        }
        DrawRect(new(0,0,1440,810),new("080b1ae1"));
        DrawTextureRect(moonCard,new(-21+19*Mathf.Sin(uiTime*.47f),0,1482,324),false,new Color(1,1,1,.58f));
        DrawRect(new(0,0,1440,318),new("1709186c"));
        Center("II    /    T H E    C R I M S O N    M O O N",720,126,17,Rose,latin);
        Center("红 月 初 升",720,201,54,White,title);
        Center("选取祝福，重置全部冷却    ·    流风与满月回复 15 点生命",720,241,18,Paper,null,750);
        for (int i=0;i<3;i++)
        {
            var box=Mid[i]; var p=box.GetCenter(); bool on=i==Arena.Highlight;
            Color color=on ? Gold : new("88a1b7");
            Facet(box.Position.X,box.Position.Y,box.Size.X,box.Size.Y,26,on ? new("392539") : new("101a30"),color);
            Facet(box.Position.X+7,box.Position.Y+7,box.Size.X-14,box.Size.Y-14,21,new Color(color,.018f),new Color(color,.31f));
            var icon=p+Vector2.Up*75;
            DrawCircle(icon,48,Navy);
            Rim(icon,47,new Color(color,.59f));
            Rim(icon,42,new Color(color,.36f));
            for(int k=0;k<4;k++)
            {
                var orbit=Vector2.Up.Rotated(k*Mathf.Pi*.5f+uiTime*.59f);
                Gem(icon+orbit*47,3.72f,color);
            }
            FeatherPair(icon+Vector2.Left*49,-1,36,color);
            FeatherPair(icon+Vector2.Right*49,1,36,color);
            Icon(icon,i==0 ? 5 : i==1 ? 4 : 2,31,color);
            Center(Gifts[i],p.X,p.Y+8,32,White,title);
            Center(GiftRules[i][0],p.X,p.Y+36,17,color);
            Center(GiftRules[i][1],p.X,p.Y+61,16,Muted);
            Center(BoonRule[i]+StoredName[(int)d.Character],p.X,p.Y+88,16,Tones[(int)d.Character]);
            Rule(p.X-98,p.X-32,p.Y+113,new Color(color,.56f));
            Rule(p.X+32,p.X+98,p.Y+113,new Color(color,.56f));
            Center($"0{i+1}",p.X,p.Y+119,18,color,latin);
        }
        Center("1 / 2 / 3  选取      ·      方向键切换      ·      Enter  确定",720,644,18,Gold,null,730);
        Center("战斗已暂停，选择后继续",720,685,16,Muted);
    }

    private void DrawChallenge()
    {
        var d=Arena.Duel;
        int hero=(int)d.Character;
        Color accent=Tones[hero];
        int tick=d.Frame+Arena.Finale;
        watchLabels=0;
        if (d.InWaves) DrawWatch(d,tick);
        if (tick-hurtAt<18)
        {
            float f=1-(tick-hurtAt)/18f;
            var p=Arena.Screen(d.Position,.62f);
            float a=woundDirection.Angle();
            DrawRect(new(0,0,1440,810),new Color(.84f,.015f,.027f,f*.064f));
            DrawArc(p,64+(1-f)*28,a-.79f,a+.79f,24,new Color(Rose,.79f*f),5,true);
            DrawArc(p,68+(1-f)*28,a-.47f,a+.47f,22,new Color(White,.94f*f),2,true);
        }
        int placed=watchLabels;
        for(int i=numbers.Count-1;i>=0;i--)
        {
            var label=numbers[i]; var fx=label.Cue;
            float u=(tick-label.Start)/(d.InWaves?35f:42f);
            if(u>=1) { numbers.RemoveAt(i); continue; }
            bool enemy=fx.Kind==Cue.Hit;
            bool strong=fx.Radius>.75f;
            Vector2 p=Arena.Screen(enemy ? fx.To : fx.From,enemy ? 1.66f : 1.54f) + label.Drift;
            p.Y=Mathf.Clamp(p.Y-u*62,152,648);
            p.X+=Mathf.Sign(label.Drift.X)*u*32;
            p.X=Mathf.Clamp(p.X,64,1376);
            for(int k=0;k<7;k++)
            {
                var candidate=new Rect2(p.X-36,p.Y-24,72,29);
                bool clear=true;
                for(int j=0;j<placed;j++) if (candidate.Intersects(occupied[j])) {clear=false;break;}
                if(clear) break;
                if (p.Y>182) p.Y-=30; else p.X+=p.X<720 ? 74 : -74;
            }
            occupied[placed++]=new Rect2(p.X-36,p.Y-24,72,29);
            var s=(fx.Kind==Cue.Hurt ? "−" : fx.Kind==Cue.Heal ? "+" : "")+fx.Value;
            Color c=enemy ? strong ? Gold : White : fx.Kind==Cue.Hurt ? Rose : new("72ffb4");
            int size=(strong ? 27 : 21)+(int)(5*Mathf.Exp(-14*u))-(d.InWaves?2:0);
            float alpha=1-Mathf.SmoothStep(.51f,1,u);
            DrawStringOutline(latin,new(p.X-72.5f,p.Y),s,HorizontalAlignment.Center,145,size,4,new Color(new Color("1a0c23"),alpha*.9f));
            Center(s,p.X,p.Y,size,new Color(c,alpha),latin,145);
        }
        if (!Arena.Finished)
        {
            if (Arena.HasWaypoint)
            {
                Vector2 dest=Arena.Screen(Arena.Waypoint,.06f);
                float u=Mathf.Clamp(Arena.MarkerAge/22f,0,1);
                DrawArc(dest,8+12*(1-u),0,Mathf.Tau,40,new Color(Gold,.88f-u*.46f),1.55f,true);
                Gem(dest,3.25f,Paper);
            }
            // Keep the exact collision centre readable during a bullet wave.
            if (d.Shots.Count>0 || Arena.Detailed || d.Invulnerable)
            {
                var point=Arena.Screen(d.Position,.065f);
                var tint=d.Invulnerable ? Gold : new Color("bcfaff");
                float rx=Arena.Screen(d.Position+System.Numerics.Vector2.UnitX*Duel.HitRadius,.065f).DistanceTo(point);
                for(int k=0;k<4;k++)
                {
                    float a=k*Mathf.Pi*.5f;
                    DrawArc(point,rx,a-.36f,a+.36f,10,new Color(Ink,.79f),3.25f,true);
                    DrawArc(point,rx,a-.36f,a+.36f,10,new Color(tint,.84f),1.39f,true);
                }
                Gem(point,4f,Ink); Gem(point,2.4f,White);
            }
        }
        if (d.Combo>=3 && !Arena.Finished && Arena.Detailed)
        {
            DrawStringOutline(latin,new(63,211),d.Combo.ToString("00"),HorizontalAlignment.Left,-1,48,5,Deep);
            Text(d.Combo.ToString("00"),63,211,48,Gold,latin);
            DrawStringOutline(body,new(67,237),"连 击",HorizontalAlignment.Left,-1,16,4,Deep);
            Text("连 击",67,237,16,White);
        }
        if (tick-called<52 && !Arena.Finished && (Arena.Detailed || callout.StartsWith("破防") || callout.StartsWith("夹击") || callout=="完美反击"))
        {
            float f=1-Mathf.SmoothStep(40,61,tick-called);
            Facet(601,609,238,33,13,new Color(Deep,f*.89f),new Color(Brass,f*.54f));
            Center(callout,720,632,17,new Color(Gold,f));
        }

        if (Arena.Detailed)
        {
            if (!d.InWaves) DrawBoss(d,tick);
            HeroMeter(d,hero,tick);
            TechniqueBar(d,hero,tick);
        }
        else NocturneBar(d,hero,tick);
        DrawBuild(d,hero);
        if (d.Passing || (d.RoomTick<16 && d.Frame>16))
        {
            float fade=d.Passing ? Mathf.SmoothStep(0,18,18-d.PassageLeft) : 1-Mathf.SmoothStep(0,16,d.RoomTick);
            if (fade>0) DrawRect(new(0,0,1440,810),new Color(.025f,.037f,.096f,fade*.96f));
        }
        if (d.Move==Pattern.Spear && d.MoveTick<53)
        {
            float t=d.MoveTick/53f;
            float u=Mathf.SmoothStep(0,.2f,t)*(1-Mathf.SmoothStep(.76f,1,t));
            float x=(t<.5f ? -1 : 1)*(1-u)*1450;
            DrawRect(new(0,0,1440,810),new Color(.08f,.006f,.04f,.61f*u));
            DrawTextureRect(spellCard,new(x,206,1440,338),false);
            DrawRect(new(x,206,1440,3),Rose);
            DrawRect(new(x,543,1440,3),Gold);
            DrawColoredPolygon([new(x+710,544),new(x+832,394),new(x+1440,394),new(x+1440,544)],new("260b1cdd"));
            Text("红 符     /     S C A R L E T    S P E A R",x+890,441,19,Gold);
            Text("神枪「贯穿红夜」",x+849,516,52,White,title);
        }
        if (Arena.Paused || Arena.Finished && Arena.Finale>=35) Results(d);
    }

    private void DrawWatch(Duel d,int tick)
    {
        bool gate=d.Wave==1;
        Color ice=new("86eaf6");
        var lockOn=Arena.FocusLock ? Arena.LockedFoe : null;
        if (Arena.Detailed)
        {
        Facet(438,16,564,68,17,new("0a1227ed"),new("997553b8"));
        FeatherPair(new(454,61),-1,34,Gold); FeatherPair(new(986,61),1,34,Gold);
        Rule(480,602,46,Line);
        Rule(838,960,46,Line);
        Center(gate ? "暮 色 回 廊" : "钟 塔 之 门",720,49,25,White,title);
        Center($"第  {d.Wave}  /  2  波        ·        余敌  {d.Remaining}        ·        已击破  {d.Defeated}  /  9",720,75,15,Gold);
        }
        else
        {
            var heading=(gate ? "暮色回廊   I" : "钟塔之门   II")+"      ·      余敌  "+d.Remaining;
            DrawStringOutline(title,new(490,47),heading,HorizontalAlignment.Center,460,24,4,Black);
            Center(heading,720,47,24,White,title);
            Rule(496,591,39,Gilt);Rule(849,944,39,Gilt);
        }
        if (d.Passing)
        {
            float t=Duel.PassageTicks-d.PassageLeft;
            float ink=Mathf.SmoothStep(0,13,t)*Mathf.SmoothStep(0,12,d.PassageLeft);
            Facet(453,298,534,128,20,new Color(Deep,ink*.92f),new Color(Brass,ink));
            Rule(485,952,299,new Color(Gold,ink));
            for (int q=0;q<18;q++)
            {
                float theta=q*Mathf.Tau/18+.008f*t;
                var at=new Vector2(720,362)+new Vector2(Mathf.Cos(theta)*(280+t*.62f),Mathf.Sin(theta)*(86+t*.31f));
                Gem(at,(q%3==0 ? 4 : 2)*ink,new Color(Gold,ink*.77f));
            }
            var gift=d.Equipped==Relic.None ? null : Relics.Get(d.Equipped);
            Center(gift==null ? "回 廊 肃 清" : gift.Name+(gate ? "  ·  已获得" : "  ·  已进阶"),
                   720,356,32,new Color(White,ink),title);
            Center(gift==null ? "选择遗珍，带入下一战" : gate ? "生命回复 14    ·    技能冷却重置" :
                gift.Ascension.Replace("专属蓄力",StoredName[(int)d.Character]),720,397,18,new Color(Gold,ink));
            return;
        }
        if (d.RoomTick<218 && Arena.Detailed)
        {
            float fade=Mathf.SmoothStep(0,24,218-d.RoomTick);
            Facet(522,88,396,32,10,new Color(Deep,.85f*fade),new Color(Brass,.52f*fade));
            Center(gate ? "直线突袭按右键迎击    ·    蓝灯会扇射" : "重甲挥剑可格挡    ·    红圈重砸请闪避",720,110,16,new Color(White,fade));
        }
        foreach(var f in d.Targets)
        {
            if (f.Health<=0) continue;
            bool great=f.Species==Foe.Marshal;
            var c=f.Species==Foe.Bell ? ice : great ? Gold : Rose;
            var pos=Arena.Screen(f.Position,great ? 2.66f : 1.96f);
            var actor=Arena.Screen(d.Position,.91f);
            if (Mathf.Abs(pos.X-actor.X)<85 && Mathf.Abs(pos.Y-actor.Y)<64)
                pos.Y=actor.Y-71;
            float width=great ? 128 : 72;
            float x=pos.X-width*.5f,y=Mathf.Clamp(pos.Y-5,128,632);
            occupied[watchLabels++]=new Rect2(x-7,y-(great || f.Winding || f.Intent==Intent.Stunned?25:3),width+14,great || f.Winding || f.Intent==Intent.Stunned?38:16);
            if (f==lockOn) { Gem(new(x-9,y+4),5,Gold);Gem(new(x-9,y+4),2,White); }
            var hp=f.Health/(float)f.MaxHealth;
            DrawRect(new(x-2,y-2,width+4,13),Deep);
            if (tick-touched[f.Slot]>5)
                lagHp[f.Slot]=Mathf.Max(f.Health,lagHp[f.Slot]-(great ? 27 : 9));
            float delayed=lagHp[f.Slot]/(float)f.MaxHealth;
            if (delayed>hp) DrawRect(new(x,y,width*delayed,5),White);
            DrawRect(new(x,y,width*hp,5),c);
            bool stun=f.Intent==Intent.Stunned;
            float fill=stun ? (f.Until-tick)/(float)(f.Until-f.Started) : f.Stagger/(float)f.Toughness;
            if (fill>0) DrawRect(new(x,y+7,width*fill,2),stun ? White : Gold);
            if (f.Winding || stun || great)
            {
                string tag=f.Intent switch {Intent.Charge=>"突袭",Intent.Shoot=>"扇射",Intent.Cleave=>"横斩",
                    Intent.Slam=>"重砸",Intent.Stunned=>"硬直",_=>"钟楼守卫"};
                DrawStringOutline(body,new(pos.X-66,y-7),tag,HorizontalAlignment.Center,132,15,4,Deep);
                Center(tag,pos.X,y-7,15,stun ? ice : f.Winding ? Rose : Gold,body,132);
            }
        }
    }

    private void DrawBoss(Duel d, int tick)
    {
        var b=d.Targets[0];
        float hp=b.Health/(float)b.MaxHealth;
        float poise=b.Stagger/(float)Duel.Poise;
        if (tick-lastTaken>5) scar=Mathf.MoveToward(scar,hp,.0072f);
        Facet(387,15,666,75,20,new("130f24ec"),new("946145dc"));
        FeatherPair(new(411,60),-1,39,Rose);FeatherPair(new(1029,60),1,39,Rose);
        Rule(537,578,38,Line);Rule(862,903,38,Line);
        Center("蕾米莉亚  ·  斯卡蕾特",720,45,24,White,title);
        Text(d.Phase==1 ? "I     绯夜" : d.Frenzy ? "II    狂宴" : "II    红月",420,44,17,Rose);
        Text($"{hp*100:F1}%",948,44,17,White,latin);
        Rect2 bar=new(419,57,602,11);
        DrawRect(bar,new("452137"));
        if(scar>0) DrawRect(new(419,57,602*scar,11),new("ffe2a7"));
        if(hp>0) DrawRect(new(419,57,602*hp,11),d.Phase==2 ? new("de1546") : new("df4767"));
        if(hp>0) DrawRect(new(419,59,602*hp,4),d.Phase==2 ? new("ff3975") : new("ff6a86"));
        if (d.Frenzy) Thread(new(419,69),new(419+hp*602,69),new Color(Gold,.68f+.32f*Mathf.Sin(tick*.16f)),1.75f);
        DrawRect(new(419,57,602*hp,2),new("ffabb4"));
        for(int i=1;i<10;i++) DrawLine(new(419+i*60.2f,57),new(419+i*60.2f,68),new("5d143b"),1);
        Gem(new(720,62),7,Gold); Gem(new(720,62),3,new("8c2649"));
        Gem(new(411,62),5,Rose); Gem(new(1029,62),5,Rose);
        DrawRect(new(421,76,598,4),new("43405a"));
        bool broken=d.Move==Pattern.Broken;
        if (broken) poise=1-d.MoveTick/(float)d.MoveLength;
        if (poise>0) DrawRect(new(421,76,poise*598,4),broken ? White : Gold);
        string hint=d.Move switch
        {
            Pattern.Lance => "侧移或按右键迎击",
            Pattern.Dive => "离开红圈  ·  不可格挡",
            Pattern.Spiral => "顺着空隙移动",
            Pattern.Rosette => "穿过红环  ·  格挡或闪避",
            Pattern.Spear => "横向脱离  ·  无法格挡",
            Pattern.Broken => $"增伤 40%   {(d.MoveLength-d.MoveTick)/60f:F1} 秒",
            Pattern.Arrival => "第四击、擦弹蓄星，满星按 Q",
            _ => ""
        };
        if (d.Flanks.Count>0 && d.Move!=Pattern.Spear && d.Move!=Pattern.Dive && d.Move!=Pattern.Lance)
            hint="蝙蝠夹击  ·  离开瞄准线";
        if (hint.Length==0) return;
        Facet(528,96,384,34,11,new("130f20df"),new("bda08369"));
        Center(Signs[(int)d.Move]+"     /     "+hint,720,119,16,broken ? Gold : White);
        if(d.Warning) DrawRect(new(539,129,362*d.MoveTick/(float)d.Windup,2),Rose);
    }

    private void Results(Duel d)
    {
        DrawRect(new(0,0,1440,810),new("050b18c6"));
        Facet(377,140,686,524,38,new("101729fa"),Brass);
        Facet(384,147,672,510,33,new("100f2200"),new("74624f"));
        FeatherPair(new(681,222),-1,43,Gold);FeatherPair(new(759,222),1,43,Gold);
        for(int j=0;j<8;j++) Gem(new Vector2(720,208)+Vector2.Up.Rotated(uiTime*.39f+j*Mathf.Pi*.25f)*34,2.21f,Gold);
        Rule(442,620,208,Line); Star(new(720,208),23); Rule(820,998,208,Line);
        Center(Arena.Paused ? "战斗暂停" : d.Won ? "红月退散" : "挑战未竟",720,287,50,White,title);
        int hero=(int)d.Character;
        if (Arena.Paused)
        {
            TechniqueList(470,322,hero);
            Center(StoreRule[hero],720,470,16,Tones[hero],body,632);
            Center(Arena.CursorDrive ? "左键点地移动  ·  点敌追击  ·  右键格挡  ·  空格闪避" :
                "WASD 移动  ·  左键连击  ·  右键格挡  ·  空格闪避",720,496,17,Paper,null,610);
            if (d.Equipped!=Relic.None)
            {
                var r=Relics.Get(d.Equipped);
                Center($"{r.Name}  ·  {RelicTrigger(r,d.Character)}，{r.Effect}".Replace("专属蓄力",StoredName[hero]),720,523,16,Gold,body,638);
                Center(d.Ascended ? "进阶  ·  "+r.Ascension.Replace("专属蓄力",StoredName[hero]) : "下一战结束后进阶",720,546,15,Muted);
            }
            else Center("F2  切换键位    F8  抗锯齿    F11  全屏    H  界面    M  静音",720,535,16,Muted,null,620);
        }
        else
        {
            Center($"{Names[hero]}    /    {Crests[(int)d.Inscription]}    { (d.Blessing==Boon.None ? "" : "·   "+Gifts[(int)d.Blessing-1]) }",720,339,21,Gold);
            if (d.Equipped!=Relic.None)
                Center($"{Relics.Get(d.Equipped).Name}  ·  触发 {d.RelicTriggers} 次      {StoredName[hero]}  ·  释放 {d.Releases} 次",720,374,17,Tones[hero],body,610);
            string[] captions=["用时","最高连击","完美反击","擦弹"];
            string[] scores=[$"{d.Frame/3600:00}:{d.Frame/60%60:00}", $"{d.MaxCombo}", $"{d.Parries}", $"{d.Grazes}"];
            for (int i=0;i<4;i++)
            {
                Center(scores[i],510+140*i,432,36,White,latin,130);
                Center(captions[i],510+140*i,471,17,Muted,null,130);
            }
            Center(d.Won ? $"庭院击破 {d.Defeated}    ·    首领破防 {d.Breaks}    ·    剩余生命 {d.Health}" :
                d.InWaves ? "先击破灯灵，红圈重砸用空格闪避。" : "直线枪可迎击，俯冲请用空格闪避。",720,532,18,Gold);
        }
        Rule(456,984,564,Line);
        Center(Arena.Paused ? "Esc  继续      Enter  重开      B  换星印      Tab  换人" :
            d.InWaves ? "Enter  重闯庭院      B  更换星印      Tab  返回选人" :
                "Enter  重试首领      B  更换星印      Tab  返回选人",720,613,19,White,null,620);
    }
}
