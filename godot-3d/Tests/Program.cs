using Astral.Core;
using System.Numerics;
using static Astral.Core.Skill;

int checks = 0;
void Check(bool valid, string why)
{
    if (!valid) throw new Exception(why);
    checks++;
}

var north = -Vector2.UnitY;
Command Use(Skill s) => new(Vector2.Zero, north, s);
void Wait(Duel d, int n) { for (int i=0;i<n;i++) d.Step(default); }

var d = new Duel();
var boss = d.Spawn(north * 4, true);
var mob = d.Spawn(new(1, -2));
d.Step(Use(Frost));
Check(d.Snow == 1 && mob.FrozenUntil > 0 && mob.Position.X < .5f, "one stack per cast");
Check(boss.Position == north * 4 && boss.Stagger == 30 && boss.FrozenUntil == 0, "boss resistance");
d.Step(Use(Dash));
Check(d.Position == north * 3 && d.Snow == 2, "stop in front of boss");
for (int i=0;i<4;i++) { d.Step(Use(Cut)); Wait(d, 16); }
Check(d.Snow == 3 && d.Cooldown(Dash) == 0, "fourth cut refreshes Q");
var hp = boss.Health;
d.Step(new(default,Vector2.UnitX,Dash));
Check(d.Snow == 0 && boss.Health == hp - 100, "charged dash");
Wait(d,20);
Check(boss.Health == hp-100, "no early echo");
var end = d.Position;
d.Step(default);
Check(boss.Health == hp-185 && end == d.Position && d.Snow == 0,"one echo, no movement");
Wait(d,40);
Check(boss.Health == hp-185,"no duplicate echo");

foreach (var age in new[]{0,14,15,47,48})
{
    var duel = new Duel();
    var attacker = duel.Spawn(north * 2,true);
    duel.Step(Use(Guard));
    Wait(duel, age);
    duel.Receive(attacker,20,true);
    Check(duel.Health == (age < 15 ? 100 : age < 48 ? 93 : 80), $"guard age {age}");
    duel.Receive(attacker,20,true);
    Check(duel.Snow == (age<15 ? 2 : 0) && attacker.Health == (age<15 ? 1728 : 1800),"one perfect");
}

d = new Duel();
var back = d.Spawn(-north);
boss = d.Spawn(north,true);
d.Step(Use(Guard));
d.Receive(back,20,true);
d.Receive(boss,20,false);
Check(d.Snow == 0 && d.Health == 60,"rear and ground bypass guard");
d.Step(Use(Dodge));
d.Receive(boss,20,true);
Check(!d.Guarding && d.Health == 60,"dodge cancel");
d = new Duel();
boss = d.Spawn(-north*6,true);
var far = d.Spawn(north*6.01f,true);
var pulses = new List<Effect>();
d.Emitted += cue => { if (cue.Kind == Cue.Ring) pulses.Add(cue); };
d.Step(Use(Egret));
d.Step(Use(Dodge));
d.Step(Use(Egret));
Wait(d,70);
Check(pulses.Count == 3 && pulses.All(x=>x.From == Vector2.Zero),"three fixed rings");
Check(boss.Health == 1580 && far.Health == 1800,"stationary damage boundary");
d = new Duel();
boss = d.Spawn(north,true);
d.Step(Use(Egret));
d.Receive(boss,100,false);
Wait(d,90);
Check(boss.Health == 1738 && d.Health == 0,"death cancels future pulses");
d = new Duel(true);
Wait(d,179);
d.Step(Use(Guard));
Check(d.Snow == 2 && d.Health == 100,"training parry");
Wait(d,180);
Check(d.Health == 80,"even attack is ground damage");
Console.WriteLine($"PASS {checks} checks, pure .NET, no engine");
AssetCheck.Run(Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../Game/Assets/CenJi.glb")));
AssetCheck.Run(Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../ArtSource/CenJi.high.glb")));
