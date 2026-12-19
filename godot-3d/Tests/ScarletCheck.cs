using Astral.Core;
using System.Numerics;
using System.Text.Json;
using static Astral.Core.Skill;

internal static class ScarletCheck
{
    private static readonly Vector2 North = -Vector2.UnitY;
    private static void Wait(Duel d, int frames)
    {
        for (int i = 0; i < frames; i++) d.Step(default);
    }

    internal static void Run(Action<bool, string> check)
    {
        var d = Duel.Scarlet(Hero.CenJi, Crest.Mirror);
        var boss = d.Targets[0];
        check(d.Challenge && boss.Boss && d.Targets.Count == 1 && d.Phase == 1 && d.Health == 100, "fresh Scarlet run");
        check(!d.ChooseBoon(Boon.Ember), "cannot bypass phase one");
        Wait(d, 68);
        check(d.Move == Pattern.Lance && d.Warning && d.MoveTick == 0, "first lance");
        var start = d.Origin;
        var end = d.AimPoint;
        check(Duel.InLane(new(.95f,0), start, end, .95f) && !Duel.InLane(new(.951f,0), start, end, .95f),
              "precise left and right edges of the lance");
        var along = Vector2.Normalize(end-start);
        check(!Duel.InLane(start-along*.1f,start,end,1.84f) &&
              !Duel.InLane(end+along*.1f,start,end,1.84f),"square head and tail, behind boss is safe");
        Wait(d, d.Windup - 1);
        check(d.Health == 100 && d.Warning && d.AimPoint == end, "lance locked and never early");
        d.Step(new(default, North, Guard));
        check(d.Health == 100 && d.Parries == 1 && d.Snow == 2 && boss.Health < boss.MaxHealth, "on-frame parry");
        check(d.Cooldown(Guard) == 105 && !d.Guarding, "mirror recovery");
        var held=Duel.Scarlet(Hero.Redwing,Crest.Mirror);
        Wait(held,88);
        held.Step(new(default,North,Guard,Brace:true));
        check(held.ParryReady,"right press arms the first counter");
        while(held.Frame<131) held.Step(new(default,North,Brace:true));
        check(held.Guarding && !held.ParryReady && held.Parries==0 && held.Health==93,
            "holding beyond the basic animation blocks without an automatic counter");
        held.Step(new(default,North,Brace:false));
        check(!held.Guarding,"release ends sustained defence");
        int remains=held.Cooldown(Guard);
        held.Step(new(default,North,Guard,Brace:true));
        check(held.Guarding && !held.ParryReady && held.Cooldown(Guard)==remains-1,
            "guard is available during parry cooldown without rearming or extending it");
        held.Step(new(default,North,Dodge,Brace:true));
        check(!held.Guarding && held.Evading,"dodge breaks a held guard");
        var instant=Duel.Scarlet(Hero.CenJi,Crest.Mirror,true);
        Wait(instant,120);
        var axis=Vector2.Normalize(instant.Targets[0].Position-instant.Position);
        instant.Step(new(default,axis,Guard,Brace:true));
        while(instant.Frame<137) instant.Step(new(default,axis,Brace:true));
        check(instant.Health==100 && instant.Parries==1 && !instant.ParryReady,
            "diagonal retry, hold after impact does not repeat the counter");
        var rear = Duel.Scarlet(Hero.CenJi, Crest.Mirror);
        Wait(rear, 130);
        rear.Step(new(default, -North, Guard));
        check(rear.Health == 81 && rear.Parries == 0, "rear lance hurts");
        var side = Duel.Scarlet(Hero.CenJi, Crest.Echo);
        Wait(side, 68);
        for (int i = 0; i < 30; i++) side.Step(new(Vector2.UnitX, North));
        Wait(side, 33);
        check(side.Health == 100 && side.AimPoint == end && side.Origin == start, "sidestep avoids locked hitbox");
        check(Math.Abs(Duel.SegmentDistance(new(.85f, 0), start, end) - .85f) < .001f &&
              Duel.SegmentDistance(new(0, -4), start, end) > 1.5f, "segment body and cap");
        var dodge = Duel.Scarlet(Hero.Redwing, Crest.Comet);
        Wait(dodge, 130);
        dodge.Step(new(North, North, Dodge));
        check(dodge.Evading && dodge.Travelling && dodge.Health == 100, "dodge on impact");
        var from = dodge.Position;
        Wait(dodge, 4);
        var partial = Vector2.Distance(from, dodge.Position);
        Wait(dodge, 5);
        check(partial is > 1 and < 3 && Math.Abs(Vector2.Distance(from, dodge.Position) - 3.05f) < .001f, "eased burst");
        var combo = Duel.Scarlet(Hero.Redwing, Crest.Echo);
        combo.Step(new(default, North, Dash));
        Wait(combo, 10);
        check(combo.Marks == 2 && combo.Snow == 1 && combo.Position.Y < combo.Targets[0].Position.Y, "redwing passes through");
        int hp = combo.Targets[0].Health;
        combo.Step(new(default, -North, Cut));
        Wait(combo, 3);
        check(combo.Targets[0].Health == hp, "blade waits for contact");
        combo.Step(default);
        check(combo.Targets[0].Health < hp && combo.Marks == 3, "blade contact");
        Wait(combo, 4);
        combo.Step(new(default, -North, Cut));
        Wait(combo, 7);
        check(combo.Chain == 2, "queued strike on first legal tick");
        combo.Step(new(default, North, Dodge));
        int cancelled = combo.Targets[0].Health;
        Wait(combo, 9);
        check(combo.Targets[0].Health == cancelled, "cancel before contact");
        var sentry = Duel.Scarlet(Hero.NineTail, Crest.Echo);
        sentry.Step(new(default, North, Cut));
        Wait(sentry, 5);
        check(sentry.Shots is [{ Friendly: true }] && sentry.Targets[0].Health == Duel.ScarletHealth, "foxfire has travel time");
        Wait(sentry, 24);
        check(sentry.Shots.Count == 0 && sentry.TotalHits == 1, "one wisp hits once");
        sentry.Step(new(default, -North, Cut));
        Wait(sentry, 26);
        check(sentry.TotalHits == 1, "no backwards homing");
        sentry.Step(new(default, North, Frost));
        Wait(sentry, 73);
        check(sentry.TotalHits == 5 && sentry.Snow == 1, "four fox seals on fixed target");
        var idle = Duel.Scarlet(Hero.Redwing, Crest.Echo);
        var blood = Duel.Scarlet(Hero.CenJi, Crest.Mirror);
        while (blood.Move!=Pattern.Rosette && blood.Frame<300) blood.Step(default);
        Wait(blood,59);
        check(!blood.BloodRing && blood.Move==Pattern.Rosette,"blood wave has a readable warning");
        blood.Step(default);
        check(blood.BloodRing && MathF.Abs(blood.BloodRadius-.65f)<.001f,"wave begins at the indicated inner radius");
        Wait(blood,76);
        check(blood.BloodRing && MathF.Abs(blood.BloodRadius-11.34f)<.001f,"wave covers 90 percent of the enlarged court radius");
        blood.Step(default);
        check(!blood.BloodRing,"hazard expires after its last visible tick");
        int death = 0;
        idle.Emitted += e => { if (e.Kind == Cue.Death) death++; };
        Wait(idle, 3600);
        int last = idle.Frame;
        Wait(idle, 240);
        check(idle.Health == 0 && death == 1 && idle.Shots.Count == 0 && last == idle.Frame, "standing still loses, one terminal tick");

        foreach (Hero hero in Enum.GetValues<Hero>())
        foreach (Crest crest in Enum.GetValues<Crest>())
        foreach (var boon in new[] { Boon.Zephyr, Boon.Moon, Boon.Ember })
        {
            var game = Duel.Scarlet(hero, crest);
            var patterns = new HashSet<Pattern>();
            int phaseGates = 0;
            int hitTotal = 0;
            int maxBullets = 0;
            game.Emitted += e => { if (e.Kind == Cue.Hit) hitTotal += e.Value; };
            for (int i = 0; i < 10800 && !game.Won && game.Health > 0; i++)
            {
                if (game.AwaitingBoon)
                {
                    int pause = game.Frame;
                    Wait(game, 60);
                    check(game.Frame == pause && game.Targets[0].Health * 2 == Duel.ScarletHealth &&
                        game.Shots.Count == 0 && game.Phase == 1, "draft freezes hazards at exactly 50%");
                    check(!game.ChooseBoon(Boon.None) && game.ChooseBoon(boon) && !game.ChooseBoon(boon), "one boon");
                    phaseGates++;
                }
                patterns.Add(game.Move);
                game.Step(Play(game));
                maxBullets = Math.Max(maxBullets, game.Shots.Count);
                if (game.Position.Length() > Duel.Limit + .0001f || game.Targets[0].Position.Length() > Duel.Limit + .0001f)
                    throw new Exception("off stage");
            }
            string desc = $"{hero}/{crest}/{boon} {game.Frame / 60f:F1}s HP {game.Health} left {game.Targets[0].Health}" +
                          $" break {game.Breaks} parry {game.Parries} graze {game.Grazes} peak {maxBullets}";
            if (Environment.GetEnvironmentVariable("SCARLET_REPORT") != null) Console.WriteLine(desc);
            check(game.Won && game.Health > 0 && game.Phase == 2 && game.Move == Pattern.Fallen &&
                  phaseGates == 1 && game.Shots.Count == 0 && hitTotal == Duel.ScarletHealth, desc);
            check(patterns.Contains(Pattern.Spear) && patterns.Contains(Pattern.Lance) && patterns.Contains(Pattern.Dive) && patterns.Contains(Pattern.Spiral) &&
                  patterns.Contains(Pattern.Rosette) && maxBullets < 128, $"boss sequence {desc}: {string.Join(',', patterns)}");
            int stopped = game.Frame;
            Wait(game, 50);
            check(game.Frame == stopped, "clear stops time");
        }
    }

    // Ordinary movement and inputs only. No writes to HP, cooldowns or the boss timeline.
    internal static Command Play(Duel g)
    {
        var rel = g.Targets[0].Position - g.Position;
        float range = rel.Length();
        var dir = Vector2.Normalize(rel);
        var side = new Vector2(-dir.Y, dir.X);
        bool fox = g.Character == Hero.NineTail;
        var move = range > (fox ? 5.5f : g.CutReach * .8f) ? dir : Vector2.Zero;
        bool Can(Skill x) => g.Cooldown(x) == 0;
        var remain = g.Windup - g.MoveTick;
        if (g.Move == Pattern.Spear && remain is >0 and <48 && Duel.SegmentDistance(g.Position,g.Origin,g.AimPoint)<2.35f)
            return new(side,dir,remain<10 && Can(Dodge) ? Dodge : None);
        if (g.Move == Pattern.Lance && remain is > 0 and < 9 && Can(Guard)) return new(default, dir, Guard);
        if (g.Move == Pattern.Dive && remain is > 0 and < 9 && Can(Dodge))
            return new(side, dir, Dodge);
        if (!g.Invulnerable && !g.Guarding && g.Move!=Pattern.Spear &&
            (g.BloodRing && MathF.Abs(Vector2.Distance(g.Position,g.Origin)-g.BloodRadius)<1.02f ||
            g.Shots.Any(b => !b.Friendly && Vector2.Distance(b.Position,g.Position)<.83f &&
                Vector2.Dot(b.Velocity,g.Position-b.Position)>0)))
        {
            if (Can(Guard)) return new(default,g.LockAim(Guard),Guard);
            if (Can(Dodge) && (g.Move!=Pattern.Dive || remain<0)) return new(side,dir,Dodge);
        }
        if (Can(Dash) && range < 5.4f && (g.Snow == 3 || (!fox && range > g.CutReach))) return new(move, dir, Dash);
        if (Can(Egret) && range <= (fox ? 8 : g.Character == Hero.CenJi ? 5 : 3.5f)) return new(move, dir, Egret);
        if (Can(Frost) && range < (fox ? 7 : g.FrostRange) && (g.Character != Hero.Redwing || g.Marks >= 5))
            return new(move, dir, Frost);
        return new(move, dir, range < g.CutReach ? Cut : None);
    }

    internal static void CheckGlb(string directory)
    {
        using var f = new BinaryReader(File.OpenRead(Path.Combine(directory, "ScarletVesper.glb")));
        if (f.ReadUInt32() != 0x46546c67 || f.ReadInt32() != 2 || f.ReadUInt32() != f.BaseStream.Length)
            throw new InvalidDataException("Scarlet GLB header");
        int size = f.ReadInt32();
        if (f.ReadUInt32() != 0x4e4f534a) throw new InvalidDataException("Missing glTF JSON");
        using var doc = JsonDocument.Parse(f.ReadBytes(size));
        var root = doc.RootElement;
        var clips = root.GetProperty("animations").EnumerateArray().Select(a => a.GetProperty("name").GetString()).ToHashSet();
        if (!clips.SetEquals(["Hover", "Glide", "Lance", "Rose", "Cast", "Dive", "Fall"]) ||
            root.GetProperty("skins")[0].GetProperty("joints").GetArrayLength() != 28 ||
            root.GetProperty("images").GetArrayLength() != 2 ||
            root.GetProperty("images").EnumerateArray().Any(a => !a.TryGetProperty("bufferView", out _)) ||
            root.GetProperty("buffers")[0].TryGetProperty("uri", out _))
            throw new InvalidDataException("Missing embedded textures, skin or boss motion");
        Console.WriteLine("PASS Scarlet rig, 7 takes, embedded textures");
    }
}
