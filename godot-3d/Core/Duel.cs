using System.Numerics;

namespace Astral.Core;

public enum Hero { CenJi, Redwing, NineTail }
public enum Skill { None, Cut, Dash, Guard, Frost, Egret, Dodge }
public enum Cue
{
    Cut, Dash, Return, Guard, Counter, Frost, Ring, Dodge, Warning, Strike, Death,
    Hit, Hurt, Heal, Graze, Shatter, Volley, Lance, Dive, Bloom, Awake, Victory,
    Windup, Seal, Foxfire, Charge, Evade, Perfect, Cataclysm, BloodRing, Call,
    Signal, Swoop, Barrage, Crush, Vanish, Passage, Arrive, Block,
    Store, Unseal, Attune, Ascend, Resonate, Prime, Burst, Pressure
}
public readonly record struct Effect(Cue Kind, Vector2 From, Vector2 To, float Radius, int Frames,
    int Value = 0, int Actor = -1, Skill Source = Skill.None);
public readonly record struct Command(Vector2 Move, Vector2 Aim, Skill Skill = Skill.None, bool Walk = false,
    bool? Brace = null);

public sealed partial class Target(Vector2 position, bool boss, int? vitality = null)
{
    public Vector2 Position { get; internal set; } = position;
    public bool Boss { get; } = boss;
    private static int Vitality(bool boss) => boss ? 1800 : 180;
    public int MaxHealth { get; } = vitality ?? Vitality(boss);
    public int Health { get; internal set; } = vitality ?? Vitality(boss);
    public int Stagger { get; internal set; }
    public int FrozenUntil { get; internal set; }
}

// One step = one physics tick. Coordinates in metres on the XZ floor.
// Targets are a stable ordered list. All follow-up attacks use saved world positions.
public sealed partial class Duel
{
    public const int Hz = 60;
    public const int RedwingCutFrames = 16;
    public const float Limit = 12.6f, EgretRadius = 6f, Sweep = 0.5f;
    public const int WarningFrames = 60;
    public const float StrikeRadius = 1.65f;
    private readonly List<Target> targets = [];
    private readonly int[] ready = new int[7];
    private readonly bool training;
    private int nextCut, guardEnd, guardStart, evadeEnd, chain, returnAt, ringAt, rings;
    private Vector2 guardDir, start, end, center, strike;
    private bool perfect;
    public event Action<Effect>? Emitted;
    public IReadOnlyList<Target> Targets => targets;
    public Vector2 Position { get; private set; }
    public Vector2 Facing { get; private set; } = -Vector2.UnitY;
    public int Health { get; private set; } = 100;
    public int Snow { get; private set; }
    public int Frame { get; private set; }
    public Hero Character { get; }
    public int Chain => chain;
    public int CutFrames => Character switch { Hero.Redwing => RedwingCutFrames, Hero.NineTail => 15, _ => 17 };
    public float CutReach => Challenge && Character == Hero.NineTail ? FoxReach :
        Character switch { Hero.Redwing => 2.25f, Hero.NineTail => 2.5f, _ => 2.6f };
    public bool Guarding => Frame < guardEnd;
    public bool Won => !InWaves && targets.Count > 0 && targets.All(t => t.Health == 0);
    public int Cooldown(Skill key) => Math.Max(0, ready[(int)key] - Frame);

    public Duel(bool training = false, Hero character = Hero.CenJi)
    {
        Character = character;
        this.training = training;
        if (!training) return;
        Spawn(new(0, -4), true);
        for (int i = -2; i <= 2; i++) Spawn(new(i * 1.5f, -2.1f));
    }

    public Target Spawn(Vector2 p, bool boss = false)
    {
        var t = new Target(p, boss);
        targets.Add(t);
        return t;
    }

    public void Step(Command input)
    {
        if (Health <= 0 || Won || AwaitingChoice) return;
        Frame++;
        if (Challenge) { StepScarlet(input); ResolveBuild(); return; }
        if (input.Aim.LengthSquared() > .0001f && !Guarding) Facing = Vector2.Normalize(input.Aim);
        var move = input.Move;
        if (move.LengthSquared() > 1) move = Vector2.Normalize(move);
        Position = Clamp(Position + move * (Guarding || input.Walk ? 1.6f : 4.6f) / Hz);
        if (returnAt == Frame) Line(end, start, 85, Cue.Return);
        if (rings > 0 && Frame == ringAt) Pulse();
        Cast(input.Skill, move);
        if (training && targets[0].Health > 0)
        {
            // Each 3s exercise alternates a parryable bolt and unblockable ground pulse.
            var tower = targets[0];
            if (Frame % 180 == 120)
            {
                strike = Position;
                Emit(Cue.Warning, tower.Position, strike, StrikeRadius, WarningFrames);
            }
            if (Frame % 180 == 0)
            {
                Emit(Cue.Strike, tower.Position, strike, StrikeRadius, 10);
                if (Vector2.Distance(Position, strike) <= StrikeRadius)
                    Receive(tower, 20, Frame % 360 == 180);
            }
        }
    }

    private static Vector2 Clamp(Vector2 point) =>
        point.LengthSquared() > Limit * Limit ? Vector2.Normalize(point) * Limit : point;
    private void Emit(Cue kind, Vector2 a, Vector2 b, float radius, int frames, int value = 0,
        int actor = -1, Skill source = Skill.None) =>
        Emitted?.Invoke(new Effect(kind, a, b, radius, frames, value, actor, source));

    private void Gain(int count)
    {
        int old = Snow;
        Snow = Math.Min(Snow + count, 3);
        if (Snow != 3) return;
        ready[(int)Skill.Dash] = Frame;
        if (Challenge && old < 3) Emit(Cue.Charge, Position, Position, 1, 20);
    }

    private void Cast(Skill key, Vector2 movement)
    {
        if (key == Skill.None || Cooldown(key) > 0 || (Guarding && key != Skill.Dodge)) return;
        switch (key)
        {
            case Skill.Cut:
                chain = Frame > nextCut ? 1 : chain % 4 + 1;
                nextCut = Frame + 52;
                ready[(int)key] = Frame + CutFrames;
                int damage = Character switch
                {
                    Hero.Redwing => chain == 4 ? 55 : 22,
                    Hero.NineTail => chain == 4 ? 52 : 24,
                    _ => chain == 4 ? 47 : 26
                };
                if (Fan(CutReach, damage, false) && chain == 4) Gain(1);
                break;
            case Skill.Dash:
                bool charged = Snow == 3;
                if (charged) Snow = 0;
                ready[(int)key] = Frame + 240;
                var origin = Position;
                float distance = 5;
                foreach (var t in targets)
                {
                    if (!t.Boss || t.Health == 0) continue;
                    var delta = t.Position - origin;
                    float along = Vector2.Dot(delta, Facing);
                    float side2 = Math.Max(0, delta.LengthSquared() - along * along);
                    if (along > 0 && side2 < 1)
                        distance = Math.Min(distance, Math.Max(0, along - MathF.Sqrt(1 - side2)));
                }
                Position = Clamp(origin + Facing * distance);
                if (Line(origin, Position, charged ? 100 : 49, Cue.Dash) && !charged) Gain(1);
                if (charged) (start, end, returnAt) = (origin, Position, Frame + 21);
                break;
            case Skill.Guard:
                ready[(int)key] = Frame + 360;
                (guardStart, guardEnd, guardDir, perfect) = (Frame, Frame + 48, Facing, false);
                Emit(Cue.Guard, Position, Position + Facing, 1, 48);
                break;
            case Skill.Frost:
                ready[(int)key] = Frame + 540;
                if (Fan(5, 44, true)) Gain(1);
                break;
            case Skill.Egret:
                ready[(int)key] = Frame + 1680;
                (center, rings) = (Position, 3);
                Pulse();
                break;
            case Skill.Dodge:
                ready[(int)key] = Frame + 90;
                guardEnd = Frame;
                evadeEnd = Frame + 13;
                var previous = Position;
                Position = Clamp(Position + (movement == Vector2.Zero ? Facing : Vector2.Normalize(movement)) * 3);
                Emit(Cue.Dodge, previous, Position, .25f, 10);
                break;
        }
    }

    private static void Damage(Target t, int power) => t.Health = Math.Max(0, t.Health - power);

    private bool Fan(float range, int damage, bool frost)
    {
        Emit(frost ? Cue.Frost : Cue.Cut, Position, Position + Facing, range, 15);
        bool hit = false;
        foreach (var t in targets)
        {
            var d = t.Position - Position;
            if (t.Health <= 0 || d.Length() > range || Vector2.Dot(d, Facing) < d.Length() * Sweep) continue;
            hit = true;
            Damage(t, damage);
            if (!frost) continue;
            if (t.Boss) t.Stagger += 30;
            else
            {
                t.FrozenUntil = Frame + 72;
                t.Position = Clamp(Position + Facing * Vector2.Dot(d, Facing) + (d - Facing * Vector2.Dot(d, Facing)) * .35f);
            }
        }
        return hit;
    }

    private bool Line(Vector2 a, Vector2 b, int damage, Cue cue)
    {
        Emit(cue, a, b, .72f, 12);
        bool hit = false;
        var delta = b - a;
        foreach (var t in targets)
        {
            if (t.Health == 0) continue;
            float f = Math.Clamp(Vector2.Dot(t.Position - a, delta) / Math.Max(delta.LengthSquared(), .00001f), 0, 1);
            if (Vector2.Distance(t.Position, a + f * delta) > (t.Boss ? 1.1f : .72f)) continue;
            Damage(t, damage);
            hit = true;
        }
        return hit;
    }

    private void Pulse()
    {
        rings--;
        ringAt = Frame + 24;
        Emit(Cue.Ring, center, center, EgretRadius, 24);
        foreach (var t in targets)
        {
            var d = t.Position - center;
            if (t.Health == 0 || d.Length() > EgretRadius) continue;
            Damage(t, rings > 0 ? 62 : 96);
            if (t.Boss) t.Stagger += 20;
            else if (rings == 0 && d != Vector2.Zero) t.Position = Clamp(t.Position + Vector2.Normalize(d) * 2);
            else t.FrozenUntil = Frame + 24;
        }
    }

    public void Receive(Target source, int amount, bool blockable)
    {
        if (Health == 0 || source.Health == 0 || Frame < evadeEnd || amount <= 0) return;
        var dir = source.Position - Position;
        if (blockable && Guarding && Vector2.Dot(guardDir, dir) >= MathF.Cos(70 * MathF.PI / 180) * dir.Length())
        {
            if (!perfect && Frame - guardStart < 15)
            {
                perfect = true;
                Gain(2);
                Emit(Cue.Counter, Position, source.Position, .16f, 15);
                Damage(source, 3 * 24);
                return;
            }
            amount = (int)MathF.Ceiling(amount * .35f);
        }
        Health = Math.Max(0, Health - amount);
        if (Health == 0)
        {
            rings = returnAt = guardEnd = 0;
            Emit(Cue.Death, Position, Position, 0, 0);
        }
    }
}
