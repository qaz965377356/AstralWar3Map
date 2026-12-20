using Astral.Core;
using System.Numerics;
using static Astral.Core.Skill;

internal static class CampaignCheck
{
    internal static Command Input(Duel d)
    {
        if (!d.InWaves) return ScarletCheck.Play(d);
        var foe=d.Closest(d.Position);
        if (foe==null || d.Passing) return default;
        var facing=d.LockAim(Cut);
        float dist=Vector2.Distance(foe.Position,d.Position);
        var move=dist>d.CutReach*.77f ? facing : Vector2.Zero;
        foreach (var a in d.Targets)
        {
            if (!a.Winding || a.Until-d.Frame>9) continue;
            if (a.Intent==Intent.Slam && Vector2.Distance(a.To,d.Position)<a.Width && d.Cooldown(Dodge)==0)
                return new(new(-facing.Y,facing.X),facing,Dodge);
            if ((a.Intent is Intent.Charge or Intent.Cleave) && Duel.InLane(d.Position,a.From,a.To,a.Width) &&
                d.Cooldown(Guard)==0) return new(default,d.LockAim(Guard),Guard);
        }
        if (d.Cooldown(Dash)==0 && dist<5.25f && (d.Snow==3 || dist>d.CutReach))
            return new(move,facing,Dash);
        if (d.Cooldown(Egret)==0 && dist<3.15f && d.RoomTick>36)
            return new(move,facing,Egret);
        if (d.Cooldown(Frost)==0 && dist<(d.Character==Hero.NineTail ? 7 : d.FrostRange) &&
            (d.Character!=Hero.Redwing || d.Marks>=4)) return new(move,facing,Frost);
        return new(move,facing,dist<d.CutReach ? Cut : None);
    }

    public static void Run(Action<bool,string> check)
    {
        check(MathF.Abs(Duel.Limit-12.6f)<.0001f,"expanded combat radius");
        var ranged=Duel.Scarlet(Hero.CenJi,Crest.Mirror);
        for(int i=0;i<60*3;i++) ranged.Step(new(Vector2.UnitX,-Vector2.UnitY));
        check(ranged.Position.Length()>11.8f && ranged.Position.Length()<=Duel.Limit+.001f,"movement reaches the new rim");
        var flanking=Duel.Scarlet(Hero.CenJi,Crest.Echo);
        while(flanking.Flanks.Count==0 && flanking.Frame<560 && flanking.Health>0) flanking.Step(default);
        check(flanking.Flanks.Count==1,"first companion telegraphed");
        var original=flanking.Flanks[0];
        while(flanking.Frame<original.Strike-1 && flanking.Health>0) flanking.Step(new(Vector2.UnitX,-Vector2.UnitY));
        check(flanking.Flanks.Count==1 && flanking.Flanks[0]==original &&
            !flanking.Shots.Any(s=>s.Hue==4),"moving cannot rotate a locked crossfire, never shoots early");
        flanking.Step(default);
        var fan=flanking.Shots.Where(s=>s.Hue==4).ToArray();
        check(fan.Length==original.Count && flanking.Crossfires==1 && flanking.Flanks.Count==0,"fan released on its exact tick");
        for(int j=0;j<fan.Length;j++)
        {
            var dir=Vector2.Normalize(fan[j].Velocity);
            float theta=(j-fan.Length/2)*Duel.FanStep;
            var expected=Vector2.Transform(original.Heading,Matrix3x2.CreateRotation(theta));
            check(Vector2.Distance(dir,expected)<.0001f &&
                Vector2.Distance(fan[j].Position,original.At+expected*(.22f+original.Speed/Duel.Hz))<.001f,
                "telegraph direction, spawn and first movement match the projectile");
        }
        var first=Duel.Campaign(Hero.CenJi,Crest.Echo);
        check(first.InWaves && !first.Won && first.Phase==0 && first.Remaining==4,"four gate guards");
        check(first.Targets.Count(t=>t.Species==Foe.Bell)==1 && first.Targets.All(t=>!t.Boss),"gate formation");
        var strikes=new List<Effect>();
        first.Emitted+=e=>{if(e.Kind==Cue.Hit) strikes.Add(e);};
        first.Step(new(default,-Vector2.UnitY,Frost));
        check(strikes.Count==3 && strikes.All(e=>e.Source==Frost) && first.Snow==1,
              "one fan can hit three targets, grant a single pip");
        check(strikes.Select(e=>e.Actor).SequenceEqual([0,1,2]),"deterministic fan ordering");
        check(first.Targets.Take(3).All(f=>f.Intent==Intent.Stunned),"ice breaks light enemies");
        check(first.Targets[^1].Health==first.Targets[^1].MaxHealth,"distant bell is safe");
        var still=Duel.Campaign(Hero.NineTail,Crest.Comet);
        var seen=new HashSet<Cue>();
        still.Emitted+=e=>seen.Add(e.Kind);
        for (int i=0; i<3600; i++) still.Step(default);
        check(still.Health==0 && !still.Won && still.Shots.Count==0,"ignoring the waves is fatal");
        check(seen.IsSupersetOf([Cue.Signal,Cue.Swoop,Cue.Barrage,Cue.Hurt,Cue.Death]),"warnings and impacts executed");
        var actions=new HashSet<Intent>();
        foreach (Hero h in Enum.GetValues<Hero>())
        foreach (Crest c in Enum.GetValues<Crest>())
        foreach (Boon b in new[]{Boon.Moon,Boon.Ember,Boon.Zephyr})
        {
            Duel d=Duel.Campaign(h,c);
            int kills=0, gates=0, slides=0, waves=0, fullTime=0, minHp=d.Health, bossHp=0;
            bool clean=true;
            d.Emitted+=e=>{
                if (e.Kind==Cue.Vanish) kills++;
                if (e.Kind==Cue.Passage) { gates++; clean&=d.Shots.Count==0; }
                if (e.Kind==Cue.Arrive) waves++;
                if (e.Kind==Cue.Signal) actions.Add((Intent)e.Value);
            };
            int previous=1;
            for(int i=0;i<12000 && !d.Won && d.Health>0;i++)
            {
                if (d.AwaitingRelic) d.ChooseRelic(0);
                if (d.AwaitingBoon) d.ChooseBoon(b);
                d.Step(Input(d));
                if (d.Passing) { slides++; clean&=d.Shots.Count==0 && !d.Won; }
                if (d.InWaves) minHp=Math.Min(minHp,d.Health);
                if (d.Wave!=previous)
                {
                    clean&=d.Shots.Count==0 && d.Targets.All(f=>f.Health==f.MaxHealth) &&
                        d.Cooldown(Egret)==0 && !d.Guarding && !d.Travelling && d.Marks==0;
                    previous=d.Wave;
                    if (!d.InWaves) { fullTime=d.Frame; bossHp=d.Health; }
                }
                if (d.Targets.Any(t=>t.Position.Length()>Duel.Limit+.001f) ||
                    d.Shots.Any(s=>s.Actor<0 || s.Actor>=d.Targets.Count)) throw new Exception("slot or floor escape");
            }
            string desc=$"raid {h} {c} {b} gate {fullTime/60f:F1}s hp {minHp}->{bossHp}, clear {d.Frame/60f:F1}s left {d.Health}";
            if (Environment.GetEnvironmentVariable("SCARLET_REPORT")!=null) Console.WriteLine(desc);
            check(clean && kills==9 && d.Defeated==9 && gates==2 && waves==2 && slides==2*Duel.PassageTicks,"room state "+desc);
            check(d.Won && d.Phase==2 && d.Health>0 && d.BossStart==fullTime && fullTime>0 &&
                d.Crossfires>0 && d.Flanks.Count==0,desc);
        }
        check(actions.IsSupersetOf([Intent.Charge,Intent.Shoot,Intent.Cleave,Intent.Slam]),"all four ordinary enemy attacks");
    }
}
