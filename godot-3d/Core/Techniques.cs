using System.Numerics;

namespace Astral.Core;

public sealed partial class Duel
{
    private int travelStart, travelEnd, recovery, shieldUntil, pendingCut, marks, markExpiry, queuedUntil;
    private Vector2 travelFrom, travelTo, cutFacing, ringCenter;
    private Skill queued;
    private Vector2 queuedAim;
    private bool poweredDash, advancing;
    private int struckSlots;
    public const int BufferTicks = 9;
    public bool Travelling => Frame < travelEnd;
    public bool Veil => Frame < shieldUntil;
    public int Marks => Frame < markExpiry ? marks : 0;
    public int PerfectWindow => (Character == Hero.CenJi ? 19 : 13) + (Inscription == Crest.Mirror ? 7 : 0);
    public bool ParryReady => Guarding && !perfect && Frame-guardStart<PerfectWindow;
    public int GuardTicks => Character == Hero.CenJi ? 46 : 34;
    public float FrostRange => Character switch { Hero.CenJi => 5.4f, Hero.Redwing => 3.65f, _ => 2.35f };
    public int CooldownLength(Skill key) => key switch
    {
        Skill.Cut => CutFrames,
        Skill.Dash => Character == Hero.Redwing ? 162 : 192,
        Skill.Guard => Inscription == Crest.Mirror ? 105 : 192,
        Skill.Frost => Character switch { Hero.CenJi => 315, Hero.Redwing => 270, _ => 360 },
        Skill.Egret => Blessing == Boon.Moon ? 510 : 900,
        Skill.Dodge => Blessing == Boon.Zephyr ? 46 : 72,
        _ => 0
    };
    public int StrideTick => Frame - travelStart;
    private int ringTotal, ringGap;
    private int lanternAt, lanternPulses;
    private Vector2 lantern;
    private int echoPower;
    private bool sustained;

    private void AdvanceFighter(Command input)
    {
        if (Frame==detonateAt)
        {
            Detonate();
            if (Won || AwaitingBoon || InWaves && Remaining==0) return;
        }
        if (sustained)
        {
            if (input.Brace==true && guardEnd>=Frame)
            {
                guardEnd=Math.Max(guardStart+6,Frame+2);
                Facing=guardDir=Direction(input.Aim,guardDir);
            }
            else
            {
                guardEnd=Math.Min(guardEnd,Math.Max(guardStart+6,Frame));
                sustained=false;
            }
        }
        if (input.Brace==true && !Guarding && !Travelling && input.Skill==Skill.None && queued==Skill.None)
            input=input with { Skill=Skill.Guard };
        var move = input.Move;
        if (move.LengthSquared() > 1) move = Vector2.Normalize(move);
        if (input.Aim.LengthSquared() > .0001f && !Guarding && !Travelling)
            Facing = Vector2.Normalize(input.Aim);

        if (Frame <= travelEnd) MoveBurst();
        else
        {
            float speed = Guarding ? 2.05f : input.Walk ? 1.6f : 4.6f;
            Position = Clamp(Position + move * speed / Hz);
        }
        if (Won || AwaitingBoon) return;
        if (pendingCut == Frame) ResolveCut();
        if (Won || AwaitingBoon) return;
        if (returnAt == Frame)
        {
            Emit(Cue.Return, end, start, 1.1f, 16);
            foreach (var t in targets)
                if (SegmentDistance(t.Position, start, end) <= 1.1f)
                    DealTo(t, echoPower, 22, true, Skill.Dash);
        }
        if (Won || AwaitingBoon) return;
        if (rings > 0 && Frame == ringAt) UltimatePulse();
        if (Won || AwaitingBoon) return;
        if (lanternPulses > 0 && Frame == lanternAt) LanternPulse();
        if (Won || AwaitingBoon) return;

        // A held attack must never overwrite a deliberate buffered skill. Guard
        // and dodge can interrupt a swing, even before the blade makes contact.
        if (Frame > queuedUntil) queued = Skill.None;
        if (input.Skill != Skill.None && (input.Skill != Skill.Cut || queued == Skill.None) &&
            (Cooldown(input.Skill)<=BufferTicks || input.Skill==Skill.Guard && input.Brace==true))
        {
            queued = input.Skill;
            queuedUntil = Frame + BufferTicks;
            queuedAim = Direction(input.Aim, Facing);
        }
        // Held guard always permits frontal chip defence. Only a ready parry
        // can counter, earn stars or trigger a fox barrier. Holding never
        // restarts the timing window.
        bool basicGuard=queued==Skill.Guard && input.Brace==true && Cooldown(Skill.Guard)>0;
        if (queued == Skill.None || !basicGuard && Cooldown(queued)>0) return;
        bool dodge = queued == Skill.Dodge;
        if (!dodge && (Travelling || Guarding || (queued != Skill.Guard && Frame < recovery))) return;
        var skill = queued;
        queued = Skill.None;
        Facing = skill == Skill.Cut ? Direction(input.Aim, queuedAim) : queuedAim;
        if (!basicGuard) ready[(int)skill]=Frame+CooldownLength(skill);
        switch (skill)
        {
            case Skill.Cut:
                chain = Frame > nextCut ? 1 : chain % 4 + 1;
                nextCut = Frame + 58;
                cutFacing = Facing;
                pendingCut = Frame + (Character == Hero.Redwing ? 4 : 5);
                recovery = pendingCut + 1;
                Emit(Cue.Cut, Position, Position + Facing, CutReach, CutFrames, chain);
                break;
            case Skill.Dash: BeginDash(); break;
            case Skill.Guard:
                pendingCut = 0;
                sustained=input.Brace==true;
                (guardStart,guardEnd,guardDir,perfect)=(Frame,Frame+GuardTicks,Facing,basicGuard);
                if (Character == Hero.NineTail && !basicGuard) shieldUntil=Frame+27;
                Emit(Cue.Guard, Position, Position + Facing, Character == Hero.NineTail ? 1.65f : 1.12f, GuardTicks);
                break;
            case Skill.Frost: Signature(); break;
            case Skill.Egret:
                (ringTotal, ringGap) = Character switch
                {
                    Hero.Redwing => (6, 8), Hero.NineTail => (9, 5), _ => (3, 22)
                };
                ringCenter = Position;
                rings = ringTotal;
                recovery = Frame + 14;
                UltimatePulse();
                break;
            case Skill.Dodge:
                sustained=false;
                guardEnd = pendingCut = 0;
                Facing = Direction(move, Facing);
                evadeEnd = Frame + 15;
                Burst(Facing * 3.05f, 9, false);
                recovery = Frame + 8;
                Emit(Cue.Dodge, Position, travelTo, .32f, 15);
                LeaveBurst(Position,Skill.Dodge);
                if (Blessing == Boon.Zephyr) Fire(LockAim(Skill.Dodge), 78, 0, 10.5f, Skill.Dodge);
                break;
        }
    }

    private void ResolveCut()
    {
        bool finisher = chain == 4;
        if (Character == Hero.NineTail)
        {
            // Only acquire a lock in the aimed cone, never curve shots behind the caster.
            var lockOn=FanTarget(cutFacing,FoxReach);
            if (lockOn==null)
            {
                Emit(Cue.Foxfire, Position, Position + cutFacing * 1.4f, .18f, 14);
                return;
            }
            Fire(cutFacing, finisher ? 41 : 31, 0, target:lockOn);
            if (finisher)
            {
                Fire(cutFacing, 31, -.64f, target:lockOn);
                Fire(cutFacing, 31, .64f, target:lockOn);
                int sparks=Release(lockOn.Position,Skill.Cut);
                for(int i=0;i<sparks;i++)
                    Fire(cutFacing,37,(i%2==0 ? 1 : -1)*(.97f+i*.18f),13.7f,target:lockOn);
                FinishChain();
            }
            return;
        }
        if (FanTarget(cutFacing, CutReach)==null) return;
        if (Character == Hero.Redwing) AddMark(finisher ? 2 : 1);
        if (finisher) FinishChain();
        int power = Character == Hero.CenJi ? (finisher ? 97 : 42) : (finisher ? 84 : 40);
        foreach (var t in targets)
            if (InFan(t,cutFacing,CutReach)) DealTo(t,power,finisher ? 22 : 6,finisher,Skill.Cut);
    }

    private bool InFan(Target target,Vector2 dir, float reach)
    {
        var d = target.Position - Position;
        return target.Health>0 && d.LengthSquared() <= reach * reach && Vector2.Dot(dir, d) >= d.Length() * Sweep;
    }

    private Target? FanTarget(Vector2 dir, float reach)
    {
        float best=float.MaxValue;
        Target? pick=null;
        foreach (var t in targets)
        {
            if (!InFan(t,dir,reach)) continue;
            float range=Vector2.DistanceSquared(t.Position,Position);
            if (range>=best) continue;
            best=range;
            pick=t;
        }
        return pick;
    }

    private void AddMark(int n)
    {
        marks = Math.Min(Marks + n, 6);
        markExpiry = Frame + 300;
    }

    private void FinishChain()
    {
        Gain(1);
        FourthHit();
        if (Inscription != Crest.Echo) return;
        ready[(int)Skill.Frost] -= 60;
        Fire(LockAim(Skill.Cut), 66, .5f, 12);
    }

    private void Fire(Vector2 dir, int power, float angle, float speed = 12.5f, Skill source=Skill.Cut, Target? target=null, bool relic=false)
    {
        target??=Closest(Position);
        if(target==null) return;
        var heading = Turn(dir, angle);
        shots.Add(new(Position + heading * .36f, heading * speed, .16f, power, 75, true,
            Hue: angle < 0 ? 1 : 0, Actor:target.Slot, Source:source,RelicShot:relic,CastFrame:Frame));
        if (!relic) Emit(Cue.Foxfire, Position, Position + heading, .3f, 10);
    }

    private void Burst(Vector2 offset, int length, bool dash)
    {
        travelFrom = Position;
        travelTo = Clamp(Position + offset);
        travelStart = Frame;
        travelEnd = Frame + length;
        advancing = dash;
        struckSlots = 0;
    }

    private void BeginDash()
    {
        poweredDash = Snow == 3;
        refundCast=poweredDash && Equipped==Relic.Crescent ? Frame : 0;
        if (Equipped==Relic.Starfall) Salvo(Ascended && poweredDash ? 5 : 2,18);
        if (poweredDash) Snow = 0;
        var focus = FanTarget(Facing,FoxReach);
        var rel = (focus?.Position ?? Position) - Position;
        float along = Vector2.Dot(rel, Facing);
        float distance = Character == Hero.NineTail ? 2.7f : 5.25f;
        if (along > 0 && rel.LengthSquared() - along * along < 1.1f)
        {
            float offset = Character == Hero.Redwing ? 1.05f : -1.05f;
            distance = Math.Clamp(along + offset, 0, distance);
        }
        Burst(Facing * distance, 8, true);
        recovery = Frame + 10;
        evadeEnd = Frame + 10;
        Emit(Cue.Dash, Position, travelTo, 1.1f, 16, poweredDash ? 1 : 0);
        if (Character == Hero.NineTail && focus!=null)
        {
            int n = poweredDash ? 5 : 3;
            for (int i = 0; i < n; i++)
                Fire(Facing, DashPower(poweredDash ? 53 : 31), (i - n / 2) * .52f,source:Skill.Dash,target:focus);
            if (!poweredDash) Gain(1);
        }
    }

    private int DashPower(int basePower) => Inscription == Crest.Comet ? basePower * 3 / 2 : basePower;

    private void MoveBurst()
    {
        float u = (float)(Frame - travelStart) / (travelEnd - travelStart);
        var prev = Position;
        Position = Vector2.Lerp(travelFrom, travelTo, 1 - (1 - u) * (1 - u));
        if (!advancing || Character==Hero.NineTail) return;
        foreach (var t in targets)
        {
            int mask=1<<t.Slot;
            if (t.Health==0 || (struckSlots&mask)!=0 || SegmentDistance(t.Position,prev,Position)>1.1f) continue;
            if (struckSlots==0)
            {
                if (!poweredDash) Gain(1);
                else (start, end, returnAt, echoPower) = (travelFrom, travelTo, Frame + 17, DashPower(145));
                if (Character == Hero.Redwing)
                {
                    AddMark(2);
                    int blades=Release(travelTo,Skill.Dash);
                    if (blades>0)
                        (start,end,returnAt,echoPower)=(travelFrom,travelTo,Frame+17,
                            (poweredDash ? DashPower(145) : 0)+blades*63);
                }
                DashContact(travelStart);
            }
            struckSlots|=mask;
            DealTo(t,DashPower(poweredDash ? 170 : 88),36,poweredDash,Skill.Dash);
        }
    }

    private void Signature()
    {
        recovery = Frame + 13;
        if (Character == Hero.NineTail)
        {
            var where = FanTarget(Facing,FoxReach)?.Position ?? Clamp(Position + Facing * 5f);
            lantern = where;
            LeaveBurst(where,Skill.Frost);
            lanternPulses = 4;
            Emit(Cue.Frost, Position, where, FrostRange, 18);
            LanternPulse();
            return;
        }
        Emit(Cue.Frost, Position, Position + Facing, FrostRange, 22);
        var focus=FanTarget(Facing,FrostRange);
        LeaveBurst(focus?.Position ?? Clamp(Position+Facing*FrostRange),Skill.Frost);
        if (Character == Hero.CenJi)
        {
            shots.RemoveAll(s => !s.Friendly && Vector2.DistanceSquared(s.Position, Position) <= FrostRange * FrostRange &&
                Vector2.Dot(s.Position - Position, Facing) >= Vector2.Distance(s.Position, Position) * Sweep);
        }
        if (focus==null) return;
        Gain(1);
        if (Character == Hero.CenJi)
        {
            int ice=Release(focus.Position,Skill.Frost);
            foreach (var t in targets)
                if (InFan(t,Facing,FrostRange)) DealTo(t,143+ice*39,118+ice*17,true,Skill.Frost);
        }
        else
        {
            int consume = Marks;
            marks = 0;
            if (consume == 6) Restore(6);
            if (consume>=4) Store(consume==6 ? 2 : 1);
            foreach (var t in targets)
                if (InFan(t,Facing,FrostRange)) DealTo(t,66+consume*33,28+consume*6,true,Skill.Frost);
        }
    }

    private void LanternPulse()
    {
        lanternPulses--;
        lanternAt = Frame + 24;
        Emit(Cue.Seal, lantern, lantern, FrostRange, 24, lanternPulses);
        shots.RemoveAll(s => !s.Friendly && Vector2.Distance(s.Position, lantern) <= FrostRange);
        if (Closest(lantern) is not {} best || Vector2.Distance(best.Position,lantern)>FrostRange) return;
        if (lanternPulses == 3) Gain(1);
        Store(1);
        foreach (var t in targets)
            if (Vector2.Distance(t.Position,lantern)<=FrostRange)
                DealTo(t,62,20,lanternPulses==0,Skill.Frost);
    }

    private void UltimatePulse()
    {
        int index = ringTotal - rings--;
        ringAt = Frame + ringGap;
        int Power(int p) => Blessing == Boon.Moon ? p * 14 / 10 : p;
        var center = Character == Hero.CenJi ? ringCenter : Position;
        float radius = Character switch { Hero.Redwing => 3.85f, Hero.NineTail => FoxReach, _ => EgretRadius };
        var nearest=Closest(center);
        Emit(Cue.Ring, center, nearest?.Position ?? center, radius, Character == Hero.CenJi ? 26 : 14, index);
        if (index == 0)
        {
            PurgeEnemyShots();
            if (Blessing==Boon.Moon) Store(2);
        }
        if (nearest==null || Vector2.Distance(nearest.Position, center) > radius) return;
        if (Character == Hero.NineTail)
        {
            Fire(Direction(nearest.Position - Position, Facing), Power(62), (index % 2 == 0 ? 1 : -1) * (1.4f - index * .13f),
                source:Skill.Egret, target:nearest);
            return;
        }
        if (Character == Hero.Redwing) AddMark(1);
        foreach (var t in targets)
        {
            if (Vector2.Distance(t.Position,center)>radius) continue;
            if (Character == Hero.Redwing) DealTo(t,Power(rings==0 ? 182 : 82),12,rings==0,Skill.Egret);
            else DealTo(t,Power(rings==0 ? 235 : 151),40,true,Skill.Egret);
        }
    }
}
