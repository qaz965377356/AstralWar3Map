using Astral.Core;
using System.Globalization;
CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
bool sweep=args.Contains("--relics");
// Select a real first hand containing the requested rule. Never force-inject
// an item or alter the battle script to make a difficult build win.
int SeedFor(Hero hero,Crest crest,Relic item)
{
    if (item==Relic.None) return 0;
    for(int seed=0;seed<1024;seed++)
    {
        var plan=Duel.Checkpoint(hero,crest,Relic.None,seed);
        for(int i=0;i<3;i++) if(plan.Offer(i)==item) return seed;
    }
    throw new InvalidOperationException("Unreachable reward: "+item);
}
Console.WriteLine("hero,crest,boon,step,won,boss_sec,choice_sec,total_sec,hp,parries,breaks,peak,damage,relic,seed,first_sec,procs,relic_damage,releases,spent,pressure");
foreach(int step in new[]{1,3,5,7})
foreach(Hero hero in Enum.GetValues<Hero>())
foreach(Crest crest in Enum.GetValues<Crest>())
foreach(Boon boon in new[]{Boon.Moon,Boon.Zephyr,Boon.Ember})
foreach(Relic card in sweep ? Relics.Rules.Select(r=>r.Id) : new[]{Relic.None})
{
    Duel d=Duel.Campaign(hero,crest,SeedFor(hero,crest,card));
    int pressure=0;
    d.Emitted+=e=>{if(e.Kind==Cue.Pressure)pressure++;};
    Command cmd=default;
    int draft=0,peak=0;
    for(int i=0;i<12000&&!d.Won&&d.Health>0;i++)
    {
        if(d.AwaitingRelic)
        {
            int slot=sweep ? Enumerable.Range(0,3).Single(i=>d.Offer(i)==card) : 0;
            if(!d.ChooseRelic(slot)) throw new InvalidOperationException("Draft failed");
        }
        if(d.AwaitingBoon){draft=d.Frame; d.ChooseBoon(boon);}
        cmd=(i%step==0) ? CampaignCheck.Input(d) : cmd with {Skill=Skill.None};
        d.Step(cmd);
        peak=Math.Max(peak,d.Shots.Count);
    }
    if(!d.Won && d.Health>0) throw new InvalidOperationException("Simulation stalled");
    Console.WriteLine($"{hero},{crest},{boon},{step},{(d.Won?1:0)},{d.BossStart/60.0:F3},{draft/60.0:F3},{d.Frame/60.0:F3},{d.Health},{d.Parries},{d.Breaks},{peak},{d.Received},{d.Equipped},{d.RunSeed},{d.RelicDraftFrame/60.0:F3},{d.RelicTriggers},{d.RelicDamage},{d.Releases},{d.StoredSpent},{pressure}");
}
