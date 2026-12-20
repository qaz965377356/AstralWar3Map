using System.Numerics;

namespace Astral.Core;

// The family is the starting crest that favours a relic. All nine work for
// every hero. Hero affinity changes the draw weight, never eligibility.
public enum Relic
{
    None, TwinStars, Weave, Afterglow, Riposte, Mist, Bell, Starfall, Wake, Crescent
}

public sealed record RelicRule(Relic Id, Crest Family, Hero Affinity,
    string Name, string Trigger, string Effect, string Ascension);

public static class Relics
{
    private static readonly RelicRule[] Pool =
    [
        new(Relic.TwinStars,Crest.Echo,Hero.NineTail,"双星弦","普攻第四击命中","追加两枚追踪星矢","增至四枚星矢"),
        new(Relic.Weave,Crest.Echo,Hero.Redwing,"千丝结","普攻第四击命中","专属蓄力增加一层","专属技再缩短 0.8 秒冷却"),
        new(Relic.Afterglow,Crest.Echo,Hero.CenJi,"流光盏","施放专属技","在落点留下延时爆发的光阵","爆发时消除阵内敌弹"),
        new(Relic.Riposte,Crest.Mirror,Hero.CenJi,"返照镜","完美反击","向敌人反射三枚星矢","再获得一层专属蓄力"),
        new(Relic.Mist,Crest.Mirror,Hero.NineTail,"薄雾纱","擦弹或成功闪身","专属蓄力加一层，间隔约 0.63 秒","同时缩短反击冷却 0.6 秒"),
        new(Relic.Bell,Crest.Mirror,Hero.Redwing,"破晓钟","击破敌人架势","向周围敌人发射三枚星矢","终式冷却缩短两秒"),
        new(Relic.Starfall,Crest.Comet,Hero.NineTail,"星落羽","施放 Q","射出两枚追踪星矢","满星 Q 改为射出五枚"),
        new(Relic.Wake,Crest.Comet,Hero.Redwing,"残月影","施放闪避","在起点留下延时爆发的残影","爆发时消除阵内敌弹"),
        new(Relic.Crescent,Crest.Comet,Hero.CenJi,"弦月轮","满星 Q 命中","返还一颗星辉","再获得一层专属蓄力")
    ];
    public static IReadOnlyList<RelicRule> Rules { get; } = Array.AsReadOnly(Pool);

    public static RelicRule Get(Relic id)
    {
        foreach (var rule in Pool)
            if (rule.Id==id) return rule;
        throw new ArgumentOutOfRangeException(nameof(id));
    }

    // Draw without replacement. One aligned slot and one off-family slot
    // leave at least one aligned rule available even on a full redraw.
    internal static void Draw(Hero hero,Crest crest,Random rng,Relic[] hand)
    {
        int used=0;
        foreach(var r in hand) used |= 1 << (int)r;
        for(int i=0;i<hand.Length;i++)
        {
            int total=0;
            foreach(var rule in Pool)
            {
                if ((used & (1 << (int)rule.Id))!=0) continue;
                bool linked=rule.Family==crest;
                if (i==0 && !linked || i==1 && linked) continue;
                int weight=(linked ? 5 : 2)*(hero==rule.Affinity ? 2 : 1);
                total+=weight;
                if (rng.Next(total)<weight) hand[i]=rule.Id;
            }
            if (total==0) throw new InvalidOperationException("Empty relic slot");
            used |= 1 << (int)hand[i];
        }
    }
}

public sealed partial class Duel
{
    private readonly Relic[] hand = new Relic[3];
    private Random? rewardRandom;
    public bool AwaitingRelic { get; private set; }
    public bool AwaitingChoice => AwaitingRelic || AwaitingBoon;
    public bool CanRedraw => AwaitingRelic && !redrawn;
    private bool redrawn;
    public Relic Equipped { get; private set; }
    public bool Ascended => Equipped!=Relic.None && (!InWaves || (Wave==2 && Passing));
    public int RelicTriggers { get; private set; }
    public int RelicDamage { get; private set; }
    public int Stored { get; private set; }
    public int Releases { get; private set; }
    public int StoredSpent { get; private set; }
    public int BreakPulses { get; private set; }
    public int RelicDraftFrame { get; private set; }
    public int RunSeed { get; private set; }

    public Relic Offer(int index) => AwaitingRelic && index is >=0 and <3 ? hand[index] : Relic.None;

    private void OfferRelics()
    {
        rewardRandom=new Random(RunSeed);
        Relics.Draw(Character,Inscription,rewardRandom,hand);
        AwaitingRelic=true;
        RelicDraftFrame=Frame;
    }

    public bool Redraw()
    {
        if (!CanRedraw) return false;
        Relics.Draw(Character,Inscription,rewardRandom!,hand);
        redrawn=true;
        return true;
    }

    public bool ChooseRelic(int index)
    {
        Relic pick=Offer(index);
        if (pick==Relic.None) return false;
        Equipped=pick;
        AwaitingRelic=false;
        Array.Clear(hand);
        rewardRandom=null;
        Emit(Cue.Attune,Position,Position,1.4f,28,(int)pick);
        return true;
    }

    // Retry with the selected build. Switching hero/crest from the plan
    // screen offers a fresh hand at the checkpoint without skipping a reward.
    public static Duel Checkpoint(Hero hero, Crest crest, Relic retained, int seed)
    {
        var d=Scarlet(hero,crest,true);
        d.RunSeed=seed;
        if (retained==Relic.None) d.OfferRelics();
        else
        {
            d.Equipped=Relics.Get(retained).Id;
        }
        return d;
    }

    private bool intercept;
    private int refundCast;
    private int queuedStars, starPower;
    private int detonateAt;
    private float blastRadius;
    private Vector2 blastPoint;
    private Skill blastSkill;
    private int nextMist;
    public const int Capacity = 3;
    public const int FuseTicks = 24;

    private void ClearBuildActions()
    {
        Stored=queuedStars=detonateAt=nextMist=0;
        intercept=false;
        refundCast=0;
    }

    private bool Store(int n)
    {
        if (n<=0 || Stored>=Capacity || Won || AwaitingChoice || Health<=0 || Passing) return false;
        Stored=Math.Min(Capacity,Stored+n);
        Emit(Cue.Store,Position,Position,1.1f,18,Stored);
        return true;
    }

    private int Release(Vector2 point,Skill source)
    {
        int n=Stored;
        if (n==0) return 0;
        Stored=0;
        StoredSpent+=n;
        Releases++;
        Emit(Cue.Unseal,Position,point,1.2f,18,n,source:source);
        return n;
    }

    private bool Reduce(Skill key,int ticks)
    {
        int index=(int)key;
        if (ready[index]<=Frame) return false;
        ready[index]=Math.Max(Frame,ready[index]-ticks);
        return true;
    }

    private void Proc()
    {
        RelicTriggers++;
        Emit(Cue.Resonate,Position,Position,1.25f,17,(int)Equipped);
    }

    // Postpone adding arrows until the shot walk has finished. A hit can
    // also interrupt that walk by ending a room or phase.
    private void Salvo(int n,int power)
    {
        Proc();
        queuedStars+=n;
        starPower=power;
    }

    private void FourthHit()
    {
        if (Equipped==Relic.TwinStars) Salvo(Ascended ? 4 : 2,21);
        if (Equipped==Relic.Weave)
        {
            bool changed=Store(1);
            if (Ascended && Reduce(Skill.Frost,48)) changed=true;
            if (changed) Proc();
        }
    }

    private void OnCounter()
    {
        if (Character==Hero.CenJi)
        {
            Store(1);
            intercept=true;
        }
        if (Equipped==Relic.Riposte)
        {
            Salvo(3,50);
            if (Ascended) Store(1);
        }
    }

    private void NearMiss()
    {
        if (Equipped!=Relic.Mist || Frame<nextMist) return;
        bool changed=Store(1);
        if (Ascended && Reduce(Skill.Guard,36)) changed=true;
        if (!changed) return;
        nextMist=Frame+38;
        Proc();
    }

    private void OnBreak(bool boss)
    {
        if (Equipped==Relic.Bell)
        {
            Salvo(3,53);
            if (Ascended) Reduce(Skill.Egret,120);
        }
        if (!boss) return;
        // The stagger window is a chance to spend a technique, even for
        // players who had to use it to take down the stance bar.
        BreakPulses++;
        Reduce(Skill.Frost,150);
        Gain(1);
    }

    private void DashContact(int cast)
    {
        if (refundCast==0 || refundCast!=cast) return;
        refundCast=0;
        Gain(1);
        if (Ascended) Store(1);
        Proc();
    }

    private void LeaveBurst(Vector2 point,Skill key)
    {
        if (key==Skill.Frost ? Equipped!=Relic.Afterglow : Equipped!=Relic.Wake) return;
        blastPoint=point;
        blastSkill=key;
        blastRadius=key==Skill.Frost ? 2.6f : 2.35f;
        detonateAt=Frame+FuseTicks;
        Emit(Cue.Prime,point,point,blastRadius,FuseTicks,source:key);
    }

    private void Detonate()
    {
        detonateAt=0;
        bool changed=false;
        if (Ascended)
            changed=shots.RemoveAll(s=>!s.Friendly && Vector2.DistanceSquared(s.Position,blastPoint)<=blastRadius*blastRadius)>0;
        Emit(Cue.Burst,blastPoint,blastPoint,blastRadius,19,source:blastSkill);
        // Count exactly once, before a lethal hit can close a phase or fight.
        if (changed) Proc();
        foreach (var target in targets)
        {
            if (target.Health<=0 || Vector2.DistanceSquared(target.Position,blastPoint)>blastRadius*blastRadius) continue;
            if (!changed) Proc();
            changed=true;
            DealTo(target,blastSkill==Skill.Frost ? 115 : 126,24,true,blastSkill,relic:true);
            if (Won || AwaitingBoon) break;
        }
    }

    private void ResolveBuild()
    {
        if (Health<=0 || Won || AwaitingChoice || Passing) return;
        if (intercept)
        {
            intercept=false;
            int n=0;
            for(int i=0;i<shots.Count && n+Stored<Capacity;)
            {
                var shot=shots[i];
                var delta=shot.Position-Position;
                if (shot.Friendly || delta.LengthSquared()>3.2f*3.2f ||
                    Vector2.Dot(delta,guardDir)<delta.Length()*Sweep) { i++; continue; }
                shots.RemoveAt(i);
                n++;
            }
            Store(n);
        }
        if (queuedStars==0) return;
        int count=queuedStars;
        queuedStars=0;
        var target=Closest(Position);
        if (target==null) return;
        // Bell rings fan out across living targets. For a lone boss all
        // three projectiles converge, so the relic still works in phase two.
        int slot=target.Slot;
        for(int i=0;i<count;i++)
        {
            var dir=Direction(target.Position-Position,Facing);
            float spread=Equipped==Relic.TwinStars ? .77f : Equipped==Relic.Riposte ? .37f : .52f;
            Fire(dir,starPower,(i-(count-1)*.5f)*spread,13.5f,source:Skill.None,target:target,relic:true);
            if (Equipped!=Relic.Bell || targets.Count<2) continue;
            do { slot=(slot+1)%targets.Count; } while (targets[slot].Health<=0);
            target=targets[slot];
        }
    }
}
