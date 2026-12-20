using Astral;
using Astral.Core;
using System.Numerics;
using static Astral.Core.Skill;

internal static class RelicCheck
{
    private static readonly Vector2 North=-Vector2.UnitY;

    private static void Wait(Duel d,int n)
    {
        for(int i=0;i<n;i++) d.Step(default);
    }

    public static void Run(Action<bool,string> check)
    {
        check(Relics.Rules.Count==9 && Relics.Rules.Select(x=>x.Id).Distinct().Count()==9,
              "nine unique relic rules");
        foreach(var hero in Enum.GetValues<Hero>())
        foreach(var crest in Enum.GetValues<Crest>())
        {
            HashSet<Relic> found=new();
            bool valid=true;
            int aligned=0, affinity=0;
            for(int seed=0;seed<256;seed++)
            {
                var a=Duel.Checkpoint(hero,crest,Relic.None,seed);
                var b=Duel.Checkpoint(hero,crest,Relic.None,seed);
                var offered=new HashSet<Relic>();
                for(int draw=0;draw<2;draw++)
                {
                    valid &= a.AwaitingRelic && !a.ChooseRelic(-1) && !a.ChooseRelic(3) && !a.ChooseBoon(Boon.Moon);
                    for(int i=0;i<3;i++)
                    {
                        var r=a.Offer(i);
                        found.Add(r);
                        valid &= r==b.Offer(i) && offered.Add(r);
                        if(i==0) valid &= Relics.Get(r).Family==crest;
                        if(i==1) valid &= Relics.Get(r).Family!=crest;
                        if(draw==0 && Relics.Get(r).Affinity==hero) affinity++;
                        if(draw==0 && i==2 && Relics.Get(r).Family==crest) aligned++;
                    }
                    valid &= a.Redraw()==(draw==0) && b.Redraw()==(draw==0);
                }
                Wait(a,10);
                var selected=a.Offer(1);
                valid &= a.Frame==0 && a.ChooseRelic(1) && a.Ascended && !a.AwaitingChoice &&
                    !a.ChooseRelic(2) && a.Equipped==selected && !a.Redraw() && a.Offer(0)==Relic.None;
            }
            check(valid && found.Count==9,$"{hero}/{crest} deterministic draft, guaranteed link, redraw excludes all prior picks");
            check(affinity>284 && aligned>88,$"{hero}/{crest} weighted hand favours hero and crest");
        }

        var cen=Duel.Scarlet(Hero.CenJi,Crest.Mirror);
        Wait(cen,130);
        cen.Step(new(default,North,Guard));
        check(cen.Stored==1 && cen.Parries==1,"CenJi stores one ice shard on a perfect parry");
        cen.Step(new(default,-North,Frost));
        check(cen.Stored==1 && cen.Releases==0,"a missed fan cannot spend shards");
        var block=Duel.Scarlet(Hero.CenJi,Crest.Echo);
        Wait(block,96);
        block.Step(new(default,North,Guard,Brace:true));
        for(int i=0;i<37;i++) block.Step(new(default,North,Brace:true));
        check(block.Stored==0 && block.Parries==0,"holding too early never creates ice");
        var miss=Duel.Scarlet(Hero.NineTail,Crest.Echo);
        miss.Step(new(default,-North,Frost));
        Wait(miss,73);
        check(miss.Stored==0,"an empty blossom field grants no charges");
        var fox=Duel.Scarlet(Hero.NineTail,Crest.Echo);
        fox.Step(new(default,North,Frost));
        Wait(fox,73);
        check(fox.Stored==Duel.Capacity,"overlapping blossom pulses stop at three");
        var wake=Duel.Checkpoint(Hero.Redwing,Crest.Comet,Relic.Wake,41);
        int start=-1,end=-1; float reach=0;
        Vector2 at=default;
        wake.Emitted+=e=>{
            if (e.Kind==Cue.Prime) { start=wake.Frame; at=e.From; reach=e.Radius; }
            if (e.Kind==Cue.Burst && e.From==at && e.Radius==reach) end=wake.Frame;
        };
        wake.Step(new(Vector2.UnitX,North,Dodge));
        Wait(wake,Duel.FuseTicks-1);
        check(start==1 && end<0 && wake.Position!=at,"wake is anchored at takeoff; never hits before the tell");
        Wait(wake,1);
        check(end==start+Duel.FuseTicks && wake.RelicDamage==0,"wake exact geometry and empty detonation");
        var ritual=Duel.Checkpoint(Hero.NineTail,Crest.Echo,Relic.Afterglow,73);
        ritual.Step(new(default,ritual.LockAim(Frost),Frost));
        Wait(ritual,Duel.FuseTicks);
        check(ritual.RelicDamage==115 && ritual.RelicTriggers==1,"lantern detonation damages its aimed target once");
        var burst=Duel.Checkpoint(Hero.CenJi,Crest.Comet,Relic.Starfall,11);
        burst.Step(new(default,burst.Facing,Dash));
        check(burst.Shots.Count(s=>s.RelicShot)==5 && burst.RelicTriggers==1,"empowered checkpoint starfall fires five real shots");
        check(burst.Shots.All(s=>!s.RelicShot || s.Source==None),"relic shots never count as weapon strikes");
        var crescent=Duel.Checkpoint(Hero.NineTail,Crest.Comet,Relic.Crescent,73);
        crescent.Step(new(default,crescent.Facing,Dash));
        check(crescent.Shots.Count(s=>s.Source==Dash && s.CastFrame==1)==5 && crescent.RelicTriggers==0,
            "the fox must land a shot before receiving a refund");
        Wait(crescent,55);
        check(crescent.RelicTriggers==1 && crescent.Snow==1 && crescent.Stored==1,
            "five projectiles from the same cast refund once");

        foreach(var h in Enum.GetValues<Hero>())
        {
            var game=Duel.Campaign(h,Crest.Mirror,52);
            int drafts=0,ranks=0,releases=0,attuned=0,pressure=0;
            bool clean=true;
            game.Emitted+=e=>{
                if (e.Kind==Cue.Ascend) ranks++;
                if (e.Kind==Cue.Attune) attuned++;
                if (e.Kind==Cue.Pressure) pressure++;
                if (e.Kind==Cue.Unseal)
                {
                    releases++;
                    clean &= e.Source==(h==Hero.CenJi ? Frost : h==Hero.Redwing ? Dash : Cut);
                }
            };
            for(int i=0;i<9000 && !game.Won && game.Health>0;i++)
            {
                if(game.AwaitingRelic)
                {
                    int tick=game.Frame;
                    drafts++;
                    Wait(game,45);
                    clean &= game.Frame==tick && game.Passing && game.Wave==1 &&
                        game.Stored==0 && game.Shots.Count==0 && !game.Ascended;
                    clean &= game.Redraw() && game.ChooseRelic(0) && !game.Ascended;
                }
                if(game.AwaitingBoon)
                {
                    clean &= game.Ascended && !game.ChooseRelic(0) && game.Stored==0;
                    game.ChooseBoon(Boon.Moon);
                }
                game.Step(CampaignCheck.Input(game));
                clean &= game.Stored is >=0 and <=Duel.Capacity;
                if (game.Passing || game.AwaitingChoice || game.Won || game.Health<=0)
                    clean &= game.Shots.Count==0 && game.Stored==0;
            }
            check(clean && drafts==1 && ranks==1 && attuned==1 && game.Won,$"{h} rewards, freeze, ascension, cleanup");
            check(releases==game.Releases && releases>0 && game.StoredSpent>=releases,$"{h} distinct spend action");
            check(game.Breaks>0 && game.Breaks==game.BreakPulses && pressure>0,$"{h} pressure and one payout per break");
            var retry=Duel.Checkpoint(h,Crest.Mirror,game.Equipped,game.RunSeed);
            check(!retry.AwaitingChoice && retry.Ascended && retry.Equipped==game.Equipped &&
                  retry.Stored==0 && retry.RelicTriggers==0 && retry.Health==100,"checkpoint restores build only");
        }
        var beat=new ContactBeat();
        beat.Begin(Cut);
        beat.Strike(3,Dash,true);
        check(beat.Rate(3)==1,"out-of-band damage cannot slow another move");
        foreach(bool hard in new[]{true,false})
        {
            beat.Begin(Cut);
            beat.Strike(60,Cut,hard);
            var rates=Enumerable.Range(60,10).Select(beat.Rate).ToArray();
            check(rates.Count(x=>x<1)==(hard ? 3 : 2) && MathF.Abs(rates.Sum()-10)<.0001f,
                  "local pause repays exact authored time");
            beat.Begin(Dodge);
            check(beat.Rate(61)==1,"cancelling the attack frees dodge immediately");
        }
    }
}
