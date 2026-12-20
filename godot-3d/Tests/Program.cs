using Astral.Core;
using System.Numerics;
using static Astral.Core.Skill;

int checks = 0;
void Check(bool valid, string why)
{
    if (!valid) throw new Exception(why);
    checks++;
}

// Anti-example N4: Core must remain pure .NET with zero Godot assembly references.
Check(typeof(Duel).Assembly.GetReferencedAssemblies().All(a => !(a.Name?.Contains("Godot") ?? false)),
    "Core assembly must not reference Godot");

var north = -Vector2.UnitY;
Command Use(Skill s) => new(Vector2.Zero, north, s);
void Wait(Duel d, int n) { for (int i = 0; i < n; i++) d.Step(default); }

var d = new Duel();
var boss = d.Spawn(north * 4, true);
var mob = d.Spawn(new(1, -2));
d.Step(Use(Frost));
Check(d.Snow == 1 && mob.FrozenUntil > 0 && mob.Position.X < .5f, "one stack per cast");
Check(boss.Position == north * 4 && boss.Stagger == 30 && boss.FrozenUntil == 0, "boss resistance");
d.Step(Use(Dash));
Check(d.Position == north * 3 && d.Snow == 2, "stop in front of boss");
for (int i = 0; i < 4; i++) { d.Step(Use(Cut)); Wait(d, 16); }
Check(d.Snow == 3 && d.Cooldown(Dash) == 0, "fourth cut refreshes Q");
var hp = boss.Health;
d.Step(new(default, Vector2.UnitX, Dash));
Check(d.Snow == 0 && boss.Health == hp - 100, "charged dash");
Wait(d, 20);
Check(boss.Health == hp - 100, "no early echo");
var end = d.Position;
d.Step(default);
Check(boss.Health == hp - 185 && end == d.Position && d.Snow == 0, "one echo, no movement");
Wait(d, 40);
Check(boss.Health == hp - 185, "no duplicate echo");

foreach (var age in new[] { 0, 14, 15, 47, 48 })
{
    var duel = new Duel();
    var attacker = duel.Spawn(north * 2, true);
    duel.Step(Use(Guard));
    Wait(duel, age);
    duel.Receive(attacker, 20, true);
    Check(duel.Health == (age < 15 ? 100 : age < 48 ? 93 : 80), $"guard age {age}");
    duel.Receive(attacker, 20, true);
    Check(duel.Snow == (age < 15 ? 2 : 0) && attacker.Health == (age < 15 ? 1728 : 1800), "one perfect");
}

d = new Duel();
var back = d.Spawn(-north);
boss = d.Spawn(north, true);
d.Step(Use(Guard));
d.Receive(back, 20, true);
d.Receive(boss, 20, false);
Check(d.Snow == 0 && d.Health == 60, "rear and ground bypass guard");
d.Step(Use(Dodge));
d.Receive(boss, 20, true);
Check(!d.Guarding && d.Health == 60, "dodge cancel");
d = new Duel();
boss = d.Spawn(-north * 6, true);
var far = d.Spawn(north * 6.01f, true);
var pulses = new List<Effect>();
d.Emitted += cue => { if (cue.Kind == Cue.Ring) pulses.Add(cue); };
d.Step(Use(Egret));
d.Step(Use(Dodge));
d.Step(Use(Egret));
Wait(d, 70);
Check(pulses.Count == 3 && pulses.All(x => x.From == Vector2.Zero), "three fixed rings");
Check(boss.Health == 1580 && far.Health == 1800, "stationary damage boundary");
d = new Duel();
boss = d.Spawn(north, true);
d.Step(Use(Egret));
d.Receive(boss, 100, false);
Wait(d, 90);
Check(boss.Health == 1738 && d.Health == 0, "death cancels future pulses");
d = new Duel(true);
Wait(d, 179);
d.Step(Use(Guard));
Check(d.Snow == 2 && d.Health == 100, "training parry");
Wait(d, 180);
Check(d.Health == 80, "even attack is ground damage");

// Verify all 3 heroes (CenJi, Redwing, NineTail), 4-stage combo Chain, cooldowns & victory/defeat.
Check(Enum.GetValues<Hero>().Length == 3 && Enum.IsDefined(Hero.NineTail), "three playable heroes");

foreach (Hero hero in Enum.GetValues<Hero>())
{
    var run = new Duel(character: hero);
    var stroll = new Duel(character: hero);
    for (int i = 0; i < Duel.Hz; i++)
    {
        run.Step(new(new(1, 1), north));
        stroll.Step(new(Vector2.UnitX, north, Walk: true));
    }
    Check(Math.Abs(run.Position.Length() - 4.6f) < .0001f && Math.Abs(stroll.Position.X - 1.6f) < .0001f,
        $"{hero} stride and diagonal speed");
    for (int i = 0; i < 150; i++) run.Step(new(new(1, 1), north));
    Check(Math.Abs(run.Position.Length() - Duel.Limit) < .0001f, "rim");

    var trial = new Duel(character: hero);
    Check(trial.Chain == 0, $"{hero} initial chain 0");
    var front = trial.Spawn(north * trial.CutReach);
    var beyond = trial.Spawn(north * (trial.CutReach + .01f));
    var rear = trial.Spawn(-north);
    int cut = hero switch { Hero.Redwing => 22, Hero.NineTail => 24, _ => 26 };
    int fin = hero switch { Hero.Redwing => 55, Hero.NineTail => 52, _ => 47 };

    trial.Step(Use(Cut));
    Check(trial.Chain == 1 && front.Health == 180 - cut && beyond.Health == 180 && rear.Health == 180, $"{hero} exact reach & chain 1");
    // Negative case: pressing Cut during cooldown must not advance Chain or deal early damage.
    for (int i = 1; i < trial.CutFrames; i++) trial.Step(Use(Cut));
    Check(trial.Chain == 1 && front.Health == 180 - cut, $"{hero} no early second swing");
    trial.Step(Use(Cut));
    Check(trial.Chain == 2 && front.Health == 180 - 2 * cut, $"{hero} chain 2 on first eligible frame");
    Wait(trial, trial.CutFrames - 1);
    trial.Step(Use(Cut));
    Check(trial.Chain == 3 && front.Health == 180 - 3 * cut && trial.Snow == 0, $"{hero} chain 3");
    Wait(trial, trial.CutFrames - 1);
    trial.Step(Use(Cut));
    Check(trial.Chain == 4 && front.Health == 180 - 3 * cut - fin && trial.Snow == 1, $"{hero} chain 4 finisher & snow");
    // Wraparound to chain 1 on 5th consecutive swing
    Wait(trial, trial.CutFrames - 1);
    trial.Step(Use(Cut));
    Check(trial.Chain == 1, $"{hero} chain wraps 4 -> 1");
    // Negative case: combo window expiry (>52 frames) resets chain to 1
    Wait(trial, 55);
    trial.Step(Use(Cut));
    Check(trial.Chain == 1, $"{hero} expired combo resets to 1");

    var game = new Duel(true, hero);
    Check(game.Character == hero && game.Targets.Count == 6 && game.Targets.All(t => t.Health == t.MaxHealth), "clean start");
    game.Step(Use(Egret));
    Wait(game, 50);
    Check(game.Targets.Count(t => t.Health > 0) == 1, "clear lesser crystals");
    game.Step(Use(Dash));
    for (int i = 0; i < 900 && !game.Won; i++) game.Step(Use(Cut));
    Check(game.Won && game.Health > 0, $"{hero} reachable victory");
    var stopped = game.Frame;
    game.Step(Use(Dodge));
    Check(game.Frame == stopped, "finished stops time");
    var failed = new Duel(true, hero);
    Wait(failed, 990);
    Check(failed.Health == 0 && !failed.Won && failed.Frame == 900, "tower defeat and stop");
}

// A held cut may not pause the mover or delay the fan to match animation.
var moving = new Duel(character: Hero.Redwing);
var cutTicks = new List<int>();
moving.Emitted += e =>
{
    if (e.Kind != Cue.Cut) return;
    cutTicks.Add(moving.Frame);
    Check(e.From == moving.Position && e.To == e.From + north, "cut follows the moving attack origin");
};
Check(moving.CutFrames == 16, "Redwing normal cut lasts 16 ticks at 60 Hz");
Check(new Duel(character: Hero.CenJi).CutFrames == 17 && new Duel(character: Hero.NineTail).CutFrames == 15,
    "Redwing timing must leave the other heroes unchanged");
for (int tick = 1; tick <= 4 * moving.CutFrames + 1; tick++)
{
    moving.Step(new Command(Vector2.UnitX, north, Cut));
    Check(moving.Chain == (tick - 1) / moving.CutFrames % 4 + 1, "no extra cut during recovery");
    Check(Math.Abs(moving.Position.X - tick * 4.6f / Duel.Hz) < .0001f, "no movement lock during cuts");
}
Check(cutTicks.SequenceEqual(new[] { 1, 17, 33, 49, 65 }), "moving Redwing combo cadence and wrap");

ScarletCheck.Run(Check);
CampaignCheck.Run(Check);
RelicCheck.Run(Check);
var assetsDir = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../Game/Assets"));
CelCheck.Run(assetsDir,Check);
Console.WriteLine($"PASS {checks} checks, pure .NET, no engine");
ScarletCheck.CheckGlb(assetsDir);
AssetCheck.Run(Path.Combine(assetsDir, "CenJi.glb"));
AssetCheck.Run(Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../ArtSource/CenJi.high.glb")));
foreach (Hero hero in Enum.GetValues<Hero>())
{
    AssetCheck.Run(Path.Combine(assetsDir, $"{hero}Battle.glb"), hero);
    var iconPath = Path.Combine(assetsDir, $"{hero}Icon.png");
    if (!File.Exists(iconPath) || new FileInfo(iconPath).Length < 512)
        throw new InvalidDataException($"Missing or invalid portrait icon: {iconPath}");
}
Console.WriteLine("PASS all 3 portrait icons verified");
