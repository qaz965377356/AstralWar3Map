using System.Numerics;

namespace Astral.Core;

public enum Crest { Echo, Mirror, Comet }
public enum Boon { None, Zephyr, Moon, Ember }
public enum Pattern { Arrival, Lance, Rosette, Dive, Spiral, Glide, Broken, Eclipse, Fallen, Spear }
public readonly record struct Shot(Vector2 Position, Vector2 Velocity, float Radius, int Power,
    int Life, bool Friendly = false, bool Grazed = false, int Hue = 0,
    int Actor = 0, Skill Source = Skill.None, bool RelicShot = false, int CastFrame = 0);

// One 60 Hz simulation owns both the tell and its eventual footprint. No timers run
// in the view, so suspending for a draft or losing focus cannot advance an attack.
public sealed partial class Duel
{
    public const int ScarletHealth = 20800;
    public const int Poise = 720;
    public const float HitRadius = .21f, FoxReach = 8.5f;
    private static readonly Pattern[] First = [Pattern.Lance, Pattern.Rosette, Pattern.Dive, Pattern.Rosette, Pattern.Lance, Pattern.Dive];
    private static readonly Pattern[] Last = [Pattern.Spear, Pattern.Spiral, Pattern.Lance, Pattern.Dive, Pattern.Rosette, Pattern.Spear, Pattern.Dive, Pattern.Spiral];
    public bool Frenzy => Phase==2 && Queen.Health<=ScarletHealth/4;
    public readonly record struct Ambush(Vector2 At,Vector2 Heading,int Born,int Strike,int Count,float Speed);
    private readonly List<Ambush> flanks=new(4);
    public IReadOnlyList<Ambush> Flanks=>flanks;
    public int Crossfires {get;private set;}
    public const float FanStep=.186f;
    private readonly List<Shot> shots = new(128);
    private int moveStart, moveDuration, moveIndex, nextGraze, immunity, dodgedAt = -1;
    private Vector2 departure, destination;
    private bool crossedRing;

    public static Duel Scarlet(Hero hero, Crest crest, bool diagonal=false)
    {
        var d = new Duel(character: hero)
        {
            Challenge = true, Inscription = crest, Position = new(0, 2.1f), Phase = 1,
            Snow = crest == Crest.Comet ? 3 : 0
        };
        if (diagonal) d.OpeningDuel();
        else d.targets.Add(new Target(new(0, -2.45f), true, ScarletHealth));
        d.SetPattern(Pattern.Arrival, 68);
        return d;
    }

    public bool Challenge { get; private init; }
    public Crest Inscription { get; private init; }
    public Boon Blessing { get; private set; }
    public int Phase { get; private set; }
    public bool AwaitingBoon => Move == Pattern.Eclipse;
    public Pattern Move { get; private set; }
    public int MoveTick => Frame - moveStart;
    public int MoveLength => moveDuration;
    public int Windup { get; private set; }
    public bool Warning => Windup > MoveTick;
    public const float RingHalfWidth = .43f;
    public bool BloodRing => Move==Pattern.Rosette && MoveTick is >=60 and <=136;
    public float BloodRadius => .65f + Math.Clamp((MoveTick-60)/76f,0,1)*10.69f;
    public Vector2 Origin { get; private set; }
    public Vector2 AimPoint { get; private set; }
    public Vector2 BossFacing { get; private set; } = Vector2.UnitY;
    public float Width { get; private set; }
    public IReadOnlyList<Shot> Shots => shots;
    public bool Evading => Frame < evadeEnd;
    public bool Invulnerable => Evading || Frame < immunity;
    public int Parries { get; private set; }
    public int Grazes { get; private set; }
    public int TotalHits { get; private set; }
    public int MaxCombo { get; private set; }
    public int Combo => Frame - lastHit <= 105 ? streak : 0;
    public int Breaks { get; private set; }
    public int Received { get; private set; }
    private Target Queen => targets[0];
    private int lastHit, streak;
    private bool pressed;

    public bool ChooseBoon(Boon pick)
    {
        if (!AwaitingBoon || pick is < Boon.Zephyr or > Boon.Ember) return false;
        Blessing = pick;
        Phase = 2;
        moveIndex = 0;
        Array.Clear(ready);
        Restore(pick == Boon.Ember ? 40 : 15);
        SetPattern(Pattern.Arrival, 60);
        Emit(Cue.Awake, Queen.Position, Queen.Position, 3.2f, 48);
        return true;
    }

    private static Vector2 Direction(Vector2 delta, Vector2 fallback) =>
        delta.LengthSquared() > .00001f ? Vector2.Normalize(delta) : fallback;

    private static Vector2 Turn(Vector2 v, float angle)
    {
        var (s, c) = MathF.SinCos(angle);
        return new(c * v.X - s * v.Y, s * v.X + c * v.Y);
    }

    public static float SegmentDistance(Vector2 p, Vector2 a, Vector2 b)
    {
        var v = b - a;
        var u = Math.Clamp(Vector2.Dot(p - a, v) / Math.Max(.000001f, v.LengthSquared()), 0, 1);
        return Vector2.Distance(p, a + u * v);
    }

    // Sigil draws a rectangle with a square start. A capsule would let the
    // phase-two spear hit a fighter who dashed behind the caster.
    public static bool InLane(Vector2 p, Vector2 a, Vector2 b, float halfWidth)
    {
        var axis = b-a;
        float len = axis.Length();
        if (len < .00001f) return false;
        axis /= len;
        var rel = p-a;
        float along = Vector2.Dot(rel, axis);
        return along >= 0 && along <= len && MathF.Abs(axis.X*rel.Y-axis.Y*rel.X) <= halfWidth;
    }

    private void StepScarlet(Command command)
    {
        if (InWaves) { StepCourtyard(command); return; }
        // A killing hit or the 50% gate always wins a simultaneous exchange.
        AdvanceFighter(command);
        if (Won || AwaitingBoon) return;
        AdvanceQueen();
        if (Health>0 && !Won && !AwaitingBoon) AdvanceFlanks();
        if (Health > 0 && !Won && !AwaitingBoon) AdvanceShots();
        if (Health == 0 || Won || AwaitingBoon) return;
        // Never strand a melee fighter inside the boss when a dive lands.
        var delta = Position - Queen.Position;
        if (delta.LengthSquared() < 1.035f * 1.035f && !Travelling && (Move != Pattern.Dive || !Warning))
            Position = Clamp(Queen.Position + Direction(delta, -Facing) * 1.035f);
    }

    private void SetPattern(Pattern next, int duration, int tell = 0, float radius = 0)
    {
        Move = next;
        moveStart = Frame;
        moveDuration = duration;
        Windup = tell;
        Width = radius;
        Origin = Queen.Position;
        BossFacing = Direction(Position - Origin, BossFacing);
        AimPoint = next switch
        {
            Pattern.Dive => Position.Length() > 11.5f ? Vector2.Normalize(Position)*11.5f : Position,
            Pattern.Lance or Pattern.Spear => Origin + BossFacing * (2*Limit+.6f),
            _ => Origin
        };
        if (next == Pattern.Lance)
        {
            var through = Position + BossFacing*2.45f;
            destination = through.Length()>11.1f ? Vector2.Normalize(through)*11.1f : through;
        }
        crossedRing=false;
        if (tell > 0) Emit(Cue.Windup, Origin, AimPoint, radius, tell, (int)next);
    }

    private void BeginAttack()
    {
        bool late = Phase == 2;
        var order = late ? Last : First;
        var next=order[moveIndex++%order.Length];
        if (next!=Pattern.Spear && Vector2.DistanceSquared(Position,Queen.Position)>90)
            next=moveIndex%2==0 ? Pattern.Dive : Pattern.Lance;
        switch (next)
        {
            case Pattern.Lance: SetPattern(Pattern.Lance, late ? 76 : 94, Frenzy ? 39 : late ? 44 : 63, late ? 1.13f : .95f); break;
            case Pattern.Rosette: SetPattern(Pattern.Rosette, 147, 42, .14f); break;
            case Pattern.Dive: SetPattern(Pattern.Dive, late ? 99 : 113, late ? 60 : 73, late ? 3.12f : 2.63f); break;
            case Pattern.Spiral: SetPattern(Pattern.Spiral, 149, 39, .15f); break;
            case Pattern.Spear: SetPattern(Pattern.Spear, 162, 111, 2.07f); break;
        }
    }

    private void Glide()
    {
        SetPattern(Pattern.Glide,Frenzy ? 21 : Phase==2 ? 26 : 32);
        departure = Queen.Position;
        // Orbit relative to the player; repeated sidesteps cannot carry her off stage.
        Vector2 toPlayer = Direction(Position - departure, Vector2.UnitY);
        Vector2 next=Position-Turn(toPlayer,moveIndex%2==0 ? 1.19f : -1.44f)*(Phase==2 ? 2.93f : 3.89f);
        destination=next.Length()>10.8f ? Vector2.Normalize(next)*10.8f : next;
        if (Vector2.DistanceSquared(destination,departure)<2)
            destination=Clamp(Position+Turn(toPlayer,1.48f)*3.45f);
    }

    // A red bat turns toward the *recorded* player location. Every needle
    // follows one of the visible guides. A break cancels pending fans.
    private void Pin(int side,int delay,int count)
    {
        var offset=Turn(Direction(Position-Queen.Position,BossFacing),side*1.26f);
        var pos=Clamp(Position+offset*5.54f);
        if (Vector2.DistanceSquared(pos,Position)<13) pos=Clamp(Position-offset*5.65f);
        if (Vector2.DistanceSquared(pos,Position)<13) return;
        flanks.Add(new(pos,Direction(Position-pos,-offset),Frame,Frame+delay,count,Frenzy ? 6.8f : 5.85f));
    }

    private void AdvanceFlanks()
    {
        if (Move==Pattern.Broken) { flanks.Clear(); return; }
        for(int i=flanks.Count-1;i>=0;i--)
        {
            var f=flanks[i];
            if (Frame<f.Strike) continue;
            for(int j=-f.Count/2;j<=f.Count/2;j++)
            {
                var dir=Turn(f.Heading,j*FanStep);
                shots.Add(new(f.At+dir*.22f,dir*f.Speed,.144f,Phase==2 ? 8 : 6,285,Hue:4));
            }
            Emit(Cue.Barrage,f.At,f.At+f.Heading,1,16,f.Count);
            Crossfires++;
            flanks.RemoveAt(i);
        }
    }

    private void AdvanceQueen()
    {
        int t = MoveTick;
        if (t >= MoveLength)
        {
            if (Move is Pattern.Arrival or Pattern.Glide) BeginAttack();
            else Glide();
            return;
        }
        bool late = Phase == 2;
        // A final, fully telegraphed pincer near the break threshold. Never
        // stack it on an active tell. Breaking stance clears its pending shot.
        if (!pressed && Move==Pattern.Glide && t==2 && Queen.Stagger>=Poise*2/3 && flanks.Count==0)
        {
            int before=flanks.Count;
            Pin(moveIndex%2==0 ? -1 : 1,late ? 53 : 63,3);
            if (flanks.Count!=before)
            {
                pressed=true;
                Emit(Cue.Pressure,Queen.Position,Position,1.2f,30);
            }
        }
        if (Move==Pattern.Rosette && t==21 || Move==Pattern.Dive && t==14 || Move==Pattern.Spiral && t==29)
            Pin(moveIndex%2==0 ? 1 : -1,late ? 39 : 51,late ? 5 : 3);
        if (late && (Move==Pattern.Spear && t==54 || Move==Pattern.Spiral && t==81 || Move==Pattern.Lance && t==8))
            Pin(moveIndex%2==0 ? -1 : 1,43,5);
        if (Frenzy && t==5 && Move==Pattern.Glide) Pin(moveIndex%2==0 ? 1 : -1,49,3);
        if ((Move==Pattern.Lance && t==Windup-27) || (Move==Pattern.Dive && t==Math.Max(2,Windup-67)))
            Emit(Cue.Call,Origin,AimPoint,Width,Windup-t,(int)Move);
        switch (Move)
        {
            case Pattern.Arrival:
                BossFacing = Direction(Position - Queen.Position, BossFacing);
                break;
            case Pattern.Glide:
                float u = (float)t / moveDuration;
                Queen.Position = Vector2.Lerp(departure, destination, u * u * (3 - 2 * u));
                BossFacing = Direction(Position - Queen.Position, BossFacing);
                break;
            case Pattern.Lance:
                if (t == Windup)
                {
                    Emit(Cue.Lance, Origin, AimPoint, Width, 35);
                    if (InLane(Position, Origin, AimPoint, Width)) Hurt(late ? 27 : 19, true);
                }
                if (Move!=Pattern.Lance || Health<=0) return;
                if (t>=Windup && t<=Windup+10)
                {
                    float dash = (t-Windup)/10f;
                    Queen.Position=Vector2.Lerp(Origin,destination,1-(1-dash)*(1-dash));
                }
                if (t>Windup+11) BossFacing=Direction(Position-Queen.Position,BossFacing);
                if (late && t==Windup+17) Wheel(10,.23f,4.53f,1);
                break;
            case Pattern.Spear when t==Windup:
                Emit(Cue.Cataclysm,Origin,AimPoint,Width,66);
                if (InLane(Position,Origin,AimPoint,Width)) Hurt(39,false);
                break;
            case Pattern.Dive:
                if (t < Windup - 13 || t > Windup) break;
                float k = 1 - (Windup - t) / 13f;
                Queen.Position = Vector2.Lerp(Origin, AimPoint, k * k);
                if (t != Windup) break;
                Emit(Cue.Dive, Origin, AimPoint, Width, 42);
                if (Vector2.Distance(Position, AimPoint) <= Width) Hurt(late ? 29 : 23, false);
                if (Health>0) Wheel(late ? 15 : 9,.19f,late ? 4.62f : 3.82f,1);
                break;
            case Pattern.Rosette:
                if (t==60) Emit(Cue.BloodRing,Origin,Origin,RingHalfWidth,77);
                if (BloodRing && !crossedRing && Math.Abs(Vector2.Distance(Position,Origin)-BloodRadius)<=RingHalfWidth)
                {
                    crossedRing=true;
                    Hurt(14,true);
                    if (Move!=Pattern.Rosette || Health==0) return;
                }
                int age = t - Windup;
                if (age >= 0 && age % 26 == 0 && age <= (late ? 52 : 26))
                    Wheel(late ? 19 : 14, age / 26 * .24f, late ? 5.1f : 4.24f, age == 26 ? 2 : 0);
                break;
            case Pattern.Spiral:
                int n = t - Windup;
                if (n is >= 0 and <= 96 && n % 8 == 0)
                    Wheel(Frenzy ? 6 : 5, n * .029f, 4.04f + n * .006f, n / 8 % 2);
                break;
        }
    }

    private void Wheel(int count, float offset, float speed, int hue)
    {
        var p = Queen.Position;
        for (int i = 0; i < count; i++)
        {
            var v = Turn(BossFacing, offset + MathF.Tau * i / count);
            shots.Add(new(p + v * .19f, v * speed, .145f, Phase == 1 ? 8 : 9, 270, Hue: hue));
        }
        Emit(Cue.Volley, p, p, 1.4f, 16, count);
    }

    private void AdvanceShots()
    {
        // Walk oldest first, compact once. Counter/break can invalidate the whole
        // hostile volley; stop immediately on a phase transition or final strike.
        int keep = 0;
        for (int i = 0; i < shots.Count; i++)
        {
            Shot s = shots[i];
            var v = s.Velocity;
            var actor = targets[s.Actor];
            if (s.Friendly)
            {
                if (actor.Health <= 0)
                {
                    var next = Closest(s.Position);
                    if (next == null) continue;
                    actor = next;
                    s = s with { Actor = actor.Slot };
                }
                var towards = Direction(actor.Position - s.Position, Facing);
                v = Direction(Vector2.Lerp(v / v.Length(), towards, .23f), towards) * v.Length();
            }
            Vector2 p = s.Position + v / Hz;
            var dist = SegmentDistance(s.Friendly ? actor.Position : Position, s.Position, p);
            if (s.Friendly && dist <= actor.BodyRadius + s.Radius)
            {
                if (s.Source==Skill.Dash) DashContact(s.CastFrame);
                DealTo(actor, s.Power, 5, s.Power >= 60, s.Source,s.RelicShot);
                if (Won || AwaitingBoon) return;
                continue;
            }
            if (!s.Friendly)
            {
                if (Move == Pattern.Broken || (Frame < shieldUntil && dist <= 1.65f)) continue;
                if (dist <= HitRadius + s.Radius)
                {
                    Hurt(s.Power, true, actor, -v);
                    if (Won || Health == 0 || AwaitingBoon) return;
                    continue;
                }
                if (!s.Grazed && dist <= HitRadius + s.Radius + .32f && !Invulnerable)
                {
                    s = s with { Grazed = true };
                    if (Frame >= nextGraze)
                    {
                        nextGraze = Frame + 38;
                        Grazes++;
                        Gain(1);
                        NearMiss();
                        Emit(Cue.Graze, Position, p, .65f, 20);
                    }
                }
            }
            if (s.Life > 1 && p.LengthSquared() < (Limit+1)*(Limit+1))
                shots[keep++] = s with { Position = p, Velocity = v, Life = s.Life - 1 };
        }
        shots.RemoveRange(keep, shots.Count - keep);
        if (Move == Pattern.Broken) PurgeEnemyShots();
    }

    private void PurgeEnemyShots() => shots.RemoveAll(static s => !s.Friendly);

    private void Restore(int hp)
    {
        int amount = Math.Min(100 - Health, hp);
        Health += amount;
        if (amount > 0) Emit(Cue.Heal, Position, Position, 1.35f, 36, amount);
    }

    private void Hurt(int amount, bool blockable, Target? source = null, Vector2? incoming = null)
    {
        if (Health <= 0 || Won || AwaitingBoon) return;
        source ??= Queen;
        Vector2 toward = Direction(incoming ?? source.Position - Position, -Facing);
        if (Evading)
        {
            if (dodgedAt != evadeEnd)
            {
                dodgedAt = evadeEnd;
                Gain(1);
                NearMiss();
                if (Blessing==Boon.Zephyr) Store(1);
                Emit(Cue.Evade, Position, source.Position, 1f, 22);
            }
            return;
        }
        if (Frame < immunity) return;
        if (blockable && Guarding && Vector2.Dot(guardDir, toward) >= .25f)
        {
            if (!perfect && Frame - guardStart < PerfectWindow)
            {
                perfect = true;
                Parries++;
                immunity = Frame + 29;
                guardEnd = Frame;
                recovery = Frame;
                Gain(2);
                if (Inscription == Crest.Mirror) Restore(10);
                var victim = source.Health > 0 ? source : Closest(Position);
                Emit(Cue.Perfect, Position, source.Position, 1, 22);
                OnCounter();
                if (victim==null) return;
                Emit(Cue.Counter, Position, victim.Position, .28f, 18);
                if (Character == Hero.Redwing) AddMark(3);
                DealTo(victim, Character == Hero.CenJi ? 265 : 170, Character == Hero.CenJi ? 150 : 95, true, Skill.Guard);
                return;
            }
            amount = (int)MathF.Ceiling(amount * (Character == Hero.CenJi ? .16f : .35f));
            Emit(Cue.Block, Position, Position+toward, .78f, 14);
        }
        if (Blessing == Boon.Ember) amount = (amount * 3 + 3) / 4;
        immunity = Frame + 31;
        Received += Math.Min(Health, amount);
        Health = Math.Max(0, Health - amount);
        streak = 0;
        Emit(Cue.Hurt, Position, Position+toward, .85f, 15, amount, source.Slot);
        if (Health != 0)
        {
            if (Blessing==Boon.Ember) Store(1);
            return;
        }
        ResetHazards();
        Emit(Cue.Death, Position, Position, 0, 0);
    }

    private void DealTo(Target target, int power, int stagger, bool heavy, Skill source, bool relic=false)
    {
        if (Won || AwaitingBoon || Health == 0 || target.Health <= 0) return;
        if (Move == Pattern.Broken) power = power * 14 / 10;
        if (Move == Pattern.Spear && Warning) power = Math.Max(1,power/2);
        int floor = target.Boss && Phase == 1 ? target.MaxHealth / 2 : 0;
        int actual = Math.Min(power, target.Health - floor);
        target.Health -= actual;
        if (relic) RelicDamage+=actual;
        TotalHits++;
        streak = Combo + 1;
        MaxCombo = Math.Max(streak, MaxCombo);
        lastHit = Frame;
        Emit(Cue.Hit, Position, target.Position, heavy ? 1 : .5f, 12, actual, target.Slot, source);
        if (!target.Boss)
        {
            ImpactMinion(target, stagger, heavy);
            return;
        }
        if (Queen.Health == floor)
        {
            ResetHazards();
            Queen.Stagger = 0;
            SetPattern(floor == 0 ? Pattern.Fallen : Pattern.Eclipse, 0);
            Emit(floor == 0 ? Cue.Victory : Cue.Awake, Queen.Position, Queen.Position, 3, 60);
            return;
        }
        if (Move is Pattern.Broken or Pattern.Arrival || (Move==Pattern.Spear && Warning)) return;
        Queen.Stagger += stagger;
        if (Queen.Stagger < Poise) return;
        Breaks++;
        pressed=false;
        Queen.Stagger = 0;
        flanks.Clear();
        SetPattern(Pattern.Broken, Phase==1 ? 96 : 79);
        OnBreak(true);
        Emit(Cue.Shatter, Queen.Position, Queen.Position, 2.1f, 32);
    }

    private void ResetHazards()
    {
        ClearBuildActions();
        pressed=false;
        shots.Clear();
        flanks.Clear();
        guardEnd = evadeEnd = immunity = shieldUntil = travelEnd = recovery = 0;
        pendingCut = ringAt = rings = returnAt = marks = chain = lanternPulses = 0;
        queued = Skill.None;
        sustained=false;
    }
}
