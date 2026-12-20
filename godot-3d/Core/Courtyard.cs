using System.Numerics;

namespace Astral.Core;

public enum Foe { None, Wing, Bell, Marshal }
public enum Intent { Hunting, Charge, Shoot, Cleave, Slam, Recover, Stunned, Gone }

// Slot is a stable index for this room, including for projectiles still in flight.
// No scene references, physics queries or random iteration can change target order.
public sealed partial class Target
{
    public int Slot { get; internal set; }
    public Foe Species { get; internal set; }
    public Intent Intent { get; internal set; }
    public Vector2 Heading { get; internal set; } = Vector2.UnitY;
    public Vector2 From { get; internal set; }
    public Vector2 To { get; internal set; }
    public float Width { get; internal set; }
    public int Started { get; internal set; }
    public int Until { get; internal set; }
    public int Attacks { get; internal set; }
    public bool Winding => Intent is Intent.Charge or Intent.Shoot or Intent.Cleave or Intent.Slam;
    public float BodyRadius => Species switch { Foe.Wing => .38f, Foe.Bell => .47f, Foe.Marshal => .71f, _ => .57f };
    internal int NextAttack;
    internal int DashEnd;
    internal int StunReady;
    internal int DeathTick;
    internal Vector2 Knock;
    internal Vector2 Destination;
    public int DefeatedAt => DeathTick;
    public int Toughness => Species switch { Foe.Marshal => 285, Foe.Bell => 104, _ => 72 };
}

public sealed partial class Duel
{
    public const int PassageTicks = 78;
    public const int RelicReveal = 34;
    private int roomStart, advanceAt, signalReady;
    public bool InWaves => Wave != 0;
    public int Wave { get; private set; }
    public bool Passing => advanceAt != 0;
    public int PassageLeft => Math.Max(0, advanceAt - Frame);
    public int RoomTick => Frame-roomStart;
    public int Defeated { get; private set; }
    public int BossStart { get; private set; }
    public int Remaining
    {
        get
        {
            int n=0;
            foreach (var t in targets) if (t.Health>0) n++;
            return n;
        }
    }

    public static Duel Campaign(Hero hero, Crest crest, int seed=0)
    {
        var d=new Duel(character:hero)
        {
            Challenge=true, Inscription=crest, RunSeed=seed, Position=new(0,2.1f), Snow=crest==Crest.Comet ? 3 : 0
        };
        d.OpenRoom(1);
        return d;
    }

    public Target? Closest(Vector2 where)
    {
        Target? best=null;
        float range=float.MaxValue;
        foreach (var t in targets)
        {
            float r=Vector2.DistanceSquared(where,t.Position);
            if (t.Health==0 || r>=range) continue;
            best=t;
            range=r;
        }
        return best;
    }

    // While an enemy is winding up, give a deliberate guard the right facing.
    // Attack assist otherwise keeps its ordinary nearest-target semantics.
    public Vector2 LockAim(Skill key)
    {
        if (key==Skill.Guard)
        {
            float bestTime=.17f;
            Vector2 threat=default;
            foreach (var shot in shots)
            {
                if (shot.Friendly) continue;
                var vec=Position-shot.Position;
                float time=Vector2.Dot(shot.Velocity,vec)/Math.Max(.01f,shot.Velocity.LengthSquared());
                if (time<0 || time>=bestTime || (vec-time*shot.Velocity).LengthSquared()>.27f) continue;
                bestTime=time;
                threat=-shot.Velocity;
            }
            if (threat!=default) return Direction(threat,Facing);
        }
        var best=Closest(Position);
        if (key==Skill.Guard && InWaves)
        {
            int soonest=int.MaxValue;
            foreach (var f in targets)
            {
                if (!f.Winding || f.Until>=soonest || f.Intent==Intent.Slam) continue;
                if (f.Intent!=Intent.Shoot && !InLane(Position,f.From,f.To,f.Width)) continue;
                best=f;
                soonest=f.Until;
            }
        }
        if (best==null) return Facing;
        return Direction(best.Position-Position,Facing);
    }

    private void OpenRoom(int index)
    {
        targets.Clear();
        Wave=index;
        advanceAt=0;
        signalReady=roomStart=Frame;
        Position=new(0,2.1f);
        Facing=-Vector2.UnitY;
        ResetHazards();
        Array.Clear(ready);
        nextCut=0;
        if (Frame>0) Restore(index==0 ? 32 : 14);
        void Add(Foe kind,float x,float y,int wait)
        {
            // Give the opening fan time to fire even when a full ultimate
            // catches all three wings. The second room keeps its mixed pack.
            int hp=kind switch { Foe.Wing=>index==1 ? 665 : 475,
                Foe.Bell=>index==1 ? 1010 : 655, _=>1760 };
            var pos=new Vector2(x,y);
            targets.Add(new(pos,false,hp) { Slot=targets.Count, Species=kind, Started=Frame,
                From=pos, To=pos, NextAttack=Frame+wait, Heading=Direction(Position-pos,Vector2.UnitY) });
        }
        if (index==1)
        {
            Add(Foe.Wing,0,-.68f,54);
            Add(Foe.Wing,-3.18f,-2.15f,128);
            Add(Foe.Wing,3.18f,-2.15f,172);
            Add(Foe.Bell,0,-5.65f,74);
        }
        else if (index==2)
        {
            Add(Foe.Marshal,0,-1.72f,55);
            Add(Foe.Bell,-4.42f,-3.98f,88);
            Add(Foe.Bell,4.42f,-3.98f,159);
            Add(Foe.Wing,-3.92f,.51f,116);
            Add(Foe.Wing,3.92f,.51f,201);
        }
        else
        {
            Phase=1;
            BossStart=Frame;
            OpeningDuel();
            SetPattern(Pattern.Arrival,68);
        }
        Emit(Cue.Arrive,Position,targets[0].Position,1,44,index);
    }

    private void OpeningDuel()
    {
        // The same 4.55 m opening gap on the diagonal keeps the two
        // silhouettes distinct in the lower three-quarter camera.
        Position=new(-1.68f,1.26f);
        Facing=new(.8f,-.6f);
        targets.Add(new Target(new(1.96f,-1.47f),true,ScarletHealth));
    }

    private void StepCourtyard(Command cmd)
    {
        if (Passing)
        {
            // A single, bounded transition; the next room cannot inherit attacks,
            // queued inputs or a stale slot from the previous group.
            if (Wave==1 && PassageLeft==PassageTicks-RelicReveal && Equipped==Relic.None)
                OfferRelics();
            if (Frame>=advanceAt) OpenRoom(Wave==1 ? 2 : 0);
            return;
        }
        AdvanceFighter(cmd);
        if (Remaining==0) { CloseRoom(); return; }
        foreach (var f in targets)
        {
            if (f.Health==0) continue;
            AdvanceMinion(f);
            if (Health<=0) return;
        }
        AdvanceShots();
        if (Health<=0) return;
        if (Remaining==0) { CloseRoom(); return; }
        // Stable symmetric separation, skipping active telegraphs and short dashes.
        for (int i=0;i<targets.Count;i++)
        {
            var f=targets[i];
            if (f.Health==0 || f.Winding || f.DashEnd>Frame) continue;
            float radius=f.BodyRadius+.45f;
            var offset=f.Position-Position;
            if (!Travelling && offset.LengthSquared()<radius*radius)
                f.Position=Clamp(Position+Direction(offset,-Facing)*radius);
            for (int j=0;j<i;j++)
            {
                var other=targets[j];
                if (other.Health==0 || other.DashEnd>Frame) continue;
                float distance=f.BodyRadius+other.BodyRadius+.4f;
                var delta=f.Position-other.Position;
                if (delta.LengthSquared()>=distance*distance) continue;
                var push=Direction(delta,Vector2.UnitX)*(distance-delta.Length());
                f.Position=Clamp(f.Position+push*(other.Winding ? 1 : .5f));
                if (!other.Winding) other.Position=Clamp(other.Position-push*.5f);
            }
        }
    }

    private void CloseRoom()
    {
        ResetHazards();
        advanceAt=Frame+PassageTicks;
        Emit(Cue.Passage,Position,Position,2,54,Wave);
        if (Wave==2 && Equipped!=Relic.None)
            Emit(Cue.Ascend,Position,Position,2.2f,60,(int)Equipped);
    }

    private void ImpactMinion(Target f,int poise,bool heavy)
    {
        if (f.Health==0)
        {
            f.Intent=Intent.Gone;
            f.DeathTick=Frame;
            Defeated++;
            Emit(Cue.Vanish,f.Position,Position,f.BodyRadius,37,(int)f.Species,f.Slot);
            return;
        }
        if (f.Intent!=Intent.Stunned && Frame>=f.StunReady) f.Stagger+=poise;
        if (f.Stagger>=f.Toughness)
        {
            f.Stagger=0;
            f.Intent=Intent.Stunned;
            f.Started=Frame;
            f.DashEnd=0;
            f.Until=Frame+(f.Species==Foe.Marshal ? 58 : 39);
            f.StunReady=f.Until+84;
            f.NextAttack=f.Until+30;
            Emit(Cue.Shatter,f.Position,Position,f.BodyRadius*1.44f,20,0,f.Slot);
            OnBreak(false);
        }
        if (f.Winding || f.DashEnd>Frame) return;
        float kick=(heavy ? .114f : .031f)*(f.Species==Foe.Marshal ? .38f : 1);
        f.Knock=Direction(f.Position-Position,Facing)*kick;
    }

    private void Telegraph(Target f,Intent type,float radius,int tell,float length)
    {
        f.From=f.Position;
        f.Heading=Direction(Position-f.From,f.Heading);
        f.To=type switch
        {
            Intent.Slam => Position,
            Intent.Shoot => Position,
            _ => f.From+length*f.Heading
        };
        f.Started=Frame;
        f.Until=Frame+tell;
        f.Width=radius;
        f.Intent=type;
        f.Knock=Vector2.Zero;
        f.Attacks++;
        signalReady=Frame+(Wave==1 ? 32 : 23);
        Emit(Cue.Signal,f.From,f.To,radius,tell,(int)type,f.Slot);
    }

    private void AdvanceMinion(Target f)
    {
        if (f.Winding)
        {
            if (Frame>=f.Until) Release(f);
            return;
        }
        if (f.DashEnd>Frame)
        {
            float u=1-(f.DashEnd-Frame)/12f;
            f.Position=Vector2.Lerp(f.From,f.Destination,1-(1-u)*(1-u));
            return;
        }
        if (f.DashEnd==Frame) f.Position=f.Destination;
        if (f.Knock.LengthSquared()>.000004f)
        {
            f.Position=Clamp(f.Position+f.Knock);
            f.Knock*=.78f;
        }
        if (Frame<f.Until || RoomTick<22) return;
        f.Intent=Intent.Hunting;
        var delta=Position-f.Position;
        float dist=delta.Length();
        var to=Direction(delta,f.Heading);
        f.Heading=to;
        bool mage=f.Species==Foe.Bell;
        bool elite=f.Species==Foe.Marshal;
        if (Frame>=signalReady && Frame>=f.NextAttack)
        {
            if (mage && dist<11.8f) { Telegraph(f,Intent.Shoot,.14f,48,0); return; }
            if (elite && (f.Attacks%2==1 || dist>3.85f))
            {
                Telegraph(f,Intent.Slam,1.94f,68,0); return;
            }
            if (elite && dist<3.85f) { Telegraph(f,Intent.Cleave,1.17f,49,4.32f); return; }
            if (!elite && !mage && dist<5.75f) { Telegraph(f,Intent.Charge,.59f,44,6.21f); return; }
        }
        float preferred=mage ? 4.83f : elite ? 2.17f : 1.58f;
        float speed=mage ? 1.35f : elite ? 2.09f : 2.76f;
        var side=new Vector2(-to.Y,to.X)*(f.Slot%2==0 ? 1 : -1);
        float advance=Math.Clamp((dist-preferred)*.84f,mage ? -.59f : 0,1);
        float orbit=dist<preferred+1.6f && !elite ? .36f : .09f;
        f.Position=Clamp(f.Position+(to*advance+side*orbit)*(speed/Hz));
    }

    private void Release(Target f)
    {
        var attack=f.Intent;
        f.Started=Frame;
        f.Intent=Intent.Recover;
        f.Until=Frame+(attack==Intent.Slam ? 57 : 33);
        f.NextAttack=Frame+(f.Species switch { Foe.Wing=>99, Foe.Bell=>118, _=>88 });
        switch (attack)
        {
            case Intent.Charge:
            case Intent.Cleave:
                bool charging=attack==Intent.Charge;
                Emit(Cue.Swoop,f.From,f.To,f.Width,21,(int)attack,f.Slot);
                if (charging) { f.Destination=Clamp(f.To); f.DashEnd=Frame+12; }
                if (InLane(Position,f.From,f.To,f.Width)) Hurt(charging ? 8 : 14,true,f);
                break;
            case Intent.Shoot:
                for (int i=-1;i<=1;i++)
                {
                    var v=Turn(f.Heading,i*.242f);
                    shots.Add(new(f.Position+v*.33f,v*4.55f,.154f,6,222,Hue:3,Actor:f.Slot));
                }
                Emit(Cue.Barrage,f.From,f.To,.98f,19,3,f.Slot);
                break;
            case Intent.Slam:
                Emit(Cue.Crush,f.From,f.To,f.Width,28,0,f.Slot);
                if (Vector2.Distance(f.To,Position)<=f.Width) Hurt(18,false,f);
                for (int i=0; i<9 && Health>0; i++)
                {
                    var v=Turn(f.Heading,MathF.Tau*i/9);
                    shots.Add(new(f.To+v*.32f,v*3.35f,.132f,6,241,Hue:1,Actor:f.Slot));
                }
                break;
        }
    }
}
