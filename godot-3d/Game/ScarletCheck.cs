#if DEBUG
using Astral.Core;
using Godot;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using V = System.Numerics.Vector2;

namespace Astral;

// Runs only with --verify-scarlet. Drive the real viewport and key events.
// The verifier never advances the simulation or writes combat state.
internal partial class ScarletCheck : Node
{
    private Arena arena = null!;
    private readonly HashSet<Key> held = new();
    private readonly HashSet<string> shots = new();
    private readonly HashSet<string> seen = new();
    private readonly List<double> times = new();
    private readonly List<double> wall = new();
    private ulong rendered;
    private int settling;
    private int physical, step;
    private string prefix = "";
    private bool recording;
    private async Task Frames(int n)
    {
        for (int i=0; i<n; i++) await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
    }
    private void Hold(Key k, bool down)
    {
        if (down ? !held.Add(k) : !held.Remove(k)) return;
        Input.ParseInputEvent(new InputEventKey { Keycode=k, PhysicalKeycode=k, Pressed=down });
    }
    private void AllUp()
    {
        foreach (var k in new List<Key>(held)) Hold(k,false);
    }
    private async Task Tap(Key key)
    {
        Hold(key,true);
        await Frames(2);
        Hold(key,false);
        await Frames(2);
    }
    private void Check(bool ok, string label)
    {
        Duel d=arena.Duel;
        if (!ok) throw new InvalidOperationException($"{label} frame={d.Frame} hp={d.Health} boss={d.Targets[0].Health} move={d.Move}/{d.MoveTick} hero={d.Character} paused={arena.Paused}");
        GD.Print("PASS ",label);
    }
    private void Shot(string name)
    {
        if (!shots.Add(name) || recording || Array.IndexOf(OS.GetCmdlineUserArgs(),"--timing")>=0) return;
        settling=4;
        using var view=GetViewport().GetTexture().GetImage();
        string path=ProjectSettings.GlobalizePath($"res://../Dist/Scarlet-{prefix}{name}.png");
        if (view.SavePng(path)!=Error.Ok) throw new InvalidOperationException(path);
    }
    // Drag the selection model through the same input path as a player.
    // Keep a native-pixel strip, since a front render hides the resting head tilt.
    private async Task CheckTurn()
    {
        var dimensions=GetViewport().GetTexture().GetSize();
        int size=Mathf.RoundToInt(dimensions.Y*134f/810f);
        var region = new Rect2I(Mathf.RoundToInt(dimensions.X*921f/1440f),
            Mathf.RoundToInt(dimensions.Y*78f/810f),size,size);
        using var strip = Image.CreateEmpty(size*7, size, false, Image.Format.Rgba8);
        float start=arena.PreviewYaw;
        var pointer = new Vector2(965, 313);
        void Button(bool down) => Input.ParseInputEvent(new InputEventMouseButton {
            Position=pointer, ButtonIndex=MouseButton.Left, Pressed=down });
        Button(true);
        await Frames(2);
        int previous=0, i=0;
        foreach (int angle in new[] { -90, -60, -30, 0, 30, 60, 90, 0 })
        {
            var move=new Vector2(Mathf.DegToRad(angle-previous)/.012f,0);
            pointer+=move;
            Input.ParseInputEvent(new InputEventMouseMotion {
                Position=pointer, Relative=move, ButtonMask=MouseButtonMask.Left });
            previous=angle;
            await Frames(6);
            if (Mathf.Abs(Mathf.AngleDifference(start+Mathf.DegToRad(angle),arena.PreviewYaw))>.005f)
                throw new InvalidOperationException($"Selection did not rotate to {angle} degrees");
            if (i==7) break;
            using var view=GetViewport().GetTexture().GetImage();
            view.Convert(strip.GetFormat());
            strip.BlitRect(view,region,new Vector2I(size*i++,0));
        }
        Button(false);
        await Frames(2);
        Check(arena.Choosing && arena.CorrectMesh,"selection drag keeps detail mesh");
        var path=ProjectSettings.GlobalizePath("res://../Dist/Scarlet-CenJi-Turn.png");
        if (strip.SavePng(path)!=Error.Ok) throw new InvalidOperationException(path);
    }
    public override void _Process(double delta)
    {
        var now=Time.GetTicksUsec();
        if (arena!=null && !arena.Choosing && !arena.Drafting && !arena.Finished && !arena.Paused)
        {
            if (settling<=0 && rendered>0)
            {
                times.Add(delta*1000);
                wall.Add((now-rendered)*.001);
            }
            if (settling>0) settling--;
            rendered=now;
        }
        else rendered=0;
    }

    private void Steer(Duel d)
    {
        var target=d.Closest(d.Position);
        if (target==null || d.Passing) { AllUp(); return; }
        if (!d.InWaves && d.Frame-d.BossStart<39) { AllUp(); return; }
        var delta=target.Position-d.Position;
        float dist=delta.Length();
        var v=delta.LengthSquared()>.0001f ? V.Normalize(delta) : -V.UnitY;
        var walk=dist>(d.Character==Hero.NineTail ? 5.3f : d.CutReach*.77f) ? v : V.Zero;
        int left=d.Windup-d.MoveTick;
        bool protect=d.Move==Pattern.Lance && left is >0 and <=10;
        bool roll=d.Move==Pattern.Dive && left is >0 and <=9;
        bool escape=d.Move==Pattern.Spear && left is >0 and <53 && Duel.SegmentDistance(d.Position,d.Origin,d.AimPoint)<2.4f;
        if(d.Move==Pattern.Spear && left is >0 and <53) walk=escape ? new(-d.BossFacing.Y,d.BossFacing.X) : V.Zero;
        bool ready(Skill s)=>d.Cooldown(s)==0;
        if (d.InWaves)
        {
            foreach(var f in d.Targets)
            {
                if (!f.Winding || f.Until-d.Frame>9) continue;
                if (f.Intent==Intent.Slam && V.Distance(d.Position,f.To)<=f.Width) roll=true;
                if ((f.Intent is Intent.Charge or Intent.Cleave) && Duel.InLane(d.Position,f.From,f.To,f.Width))
                    protect=true;
            }
        }
        if (!d.InWaves && d.Move!=Pattern.Spear && !d.Guarding && !d.Invulnerable)
        {
            if (d.BloodRing && MathF.Abs(V.Distance(d.Position,d.Origin)-d.BloodRadius)<1.02f) protect=true;
            foreach (var b in d.Shots)
                if (!b.Friendly && V.Distance(b.Position,d.Position)<.83f && V.Dot(b.Velocity,d.Position-b.Position)>0)
                {
                    if (ready(Skill.Guard)) protect=true;
                    else if (ready(Skill.Dodge) && (d.Move!=Pattern.Dive || left<0)) roll=true;
                    break;
                }
        }
        Key press=Key.None;
        if (d.Move==Pattern.Spear && left is >0 and <53) press=Key.None;
        else if (roll && ready(Skill.Dodge))
        {
            walk=new(-v.Y,v.X);
            press=Key.Space;
        }
        else if (protect && ready(Skill.Guard)) press=Key.Ctrl;
        else if (ready(Skill.Dash) && dist<5.25f && (d.Snow==3 || dist>d.CutReach)) press=Key.Q;
        else if (ready(Skill.Egret) && (!d.InWaves || d.RoomTick>55 && dist<3.08f) &&
                 dist < (d.Character==Hero.Redwing ? 3.5f : 5.8f)) press=Key.R;
        else if (ready(Skill.Frost) && dist < (d.Character==Hero.NineTail ? 7 : d.FrostRange)
                 && (d.Character!=Hero.Redwing || d.Marks>=5)) press=Key.F;
        Hold(Key.D,walk.X>.37f); Hold(Key.A,walk.X<-.37f);
        Hold(Key.S,walk.Y>.37f); Hold(Key.W,walk.Y<-.37f);
        Hold(Key.J,true);
        foreach (var k in new[] { Key.Q, Key.Ctrl, Key.F, Key.R, Key.Space })
            Hold(k,k==press && !held.Contains(k));
    }

    private async Task CompleteRun()
    {
        var game=arena.Duel;
        bool drafted=false;
        int peak=0;
        while(!arena.Finished && physical++<9000)
        {
            if (game.AwaitingRelic)
            {
                AllUp();
                int tick=game.Frame;
                await Frames(24);
                Check(arena.Drafting && game.Frame==tick && game.Shots.Count==0,
                      "relic draft suspends passage and input");
                Shot("Relics");
                if (!recording)
                {
                    var first=game.Offer(0);
                    await Tap(Key.V);
                    Check(!game.CanRedraw && first!=game.Offer(0), "fresh hand after redraw");
                }
                await Tap(Key.Key1);
                Check(!arena.Drafting && game.Equipped!=Relic.None,"relic locked in");
                continue;
            }
            if (game.AwaitingBoon)
            {
                AllUp();
                int tick=game.Frame;
                await Frames(40);
                Check(game.Frame==tick && game.Shots.Count==0 && !drafted,"half-health draft pauses the encounter");
                Shot("Draft");
                await Tap(Key.D);
                await Frames(22);
                await Tap(Key.Enter);
                Check(game.Phase==2 && game.Blessing==Boon.Moon,"choose second phase Moon");
                drafted=true;
            }
            if (arena.Paused) throw new InvalidOperationException("Window lost focus during automated fight");
            Steer(game);
            await Frames(1);
            peak=Math.Max(peak,game.Shots.Count);
            if (game.Frame==step) continue;
            step=game.Frame;
            if (!game.InWaves) seen.Add(arena.ScarletClip);
            if (game.Wave==1 && game.RoomTick>16) Shot("Gate");
            if (!game.InWaves && game.Frame-game.BossStart is >=17 and <23) Shot("RoseHall");
            if (game.Wave==2 && game.RoomTick>17) Shot("Sentry");
            if (game.Flanks.Count>0 && game.Flanks[0].Strike-game.Frame<19) Shot("Crossfire");
            if (game.Frenzy && game.Flanks.Count>0) Shot("Frenzy");
            if (game.InWaves && !game.Passing)
                foreach (var f in game.Targets)
                    if (f.Winding && f.Until-game.Frame<=15) Shot("Enemy"+f.Intent);
            if (game.InWaves && game.Passing && game.PassageLeft<50) Shot("Clear"+game.Wave);
            if (game.Frame-arena.HurtTick is >=2 and <5) Shot("Hurt");
            if (!game.InWaves && game.Frame-game.BossStart>25 && game.Frame-game.BossStart<41) Shot("Opening");
            if (game.InWaves && arena.MusicIndex!=3 || !game.InWaves && arena.MusicIndex!=game.Phase)
                throw new InvalidOperationException("Wrong score playing");
            if (game.StrideTick>=4 && game.Travelling) Shot("Rush");
            if (game.Cooldown(Skill.Egret) == game.CooldownLength(Skill.Egret)-19) Shot("Finale");
            if (game.Cooldown(Skill.Frost) == game.CooldownLength(Skill.Frost)-9) Shot("Signature");
            if (game.Move==Pattern.Lance && game.MoveTick>=game.Windup-21 && game.Warning) Shot("Tell");
            if (game.Move==Pattern.Lance && game.MoveTick>=game.Windup+3) Shot("Lance");
            if (game.Move==Pattern.Rosette && game.Shots.Count>18) Shot("Rose");
            if (game.Move==Pattern.Dive && game.MoveTick>game.Windup-18 && game.Warning) Shot("Dive");
            if (game.Move==Pattern.Spiral && game.Shots.Count>26) Shot("Spiral");
            if (game.Move==Pattern.Spear && game.MoveTick>=27) Shot("CutIn");
            if (game.Move==Pattern.Spear && game.MoveTick>=game.Windup-31) Shot("Charge");
            if (game.Move==Pattern.Spear && game.MoveTick>=game.Windup+9) Shot("Spear");
            if (game.BloodRing && game.BloodRadius>3.6f) Shot("Bats");
            if (game.Move==Pattern.Dive && game.MoveTick>=game.Windup+11) Shot("Thorns");
            if (game.Move==Pattern.Broken && game.MoveTick>8) Shot("Broken");
            if (arena.BladeLightVisible && game.Chain==4 && game.Frame>110) Shot("Combo");
            if (game.Move==Pattern.Dive && game.Evading && game.MoveTick>game.Windup) Shot("Dodge");
        }
        AllUp();
        await Frames(95);
        Shot("Result");
        Check(game.Won && game.Health>0 && drafted && game.Shots.Count==0,"win with live commands and clean arena");
        Check(game.Defeated==9 && game.BossStart>0 && arena.BossUnlocked && shots.Contains("Gate") &&
            shots.Contains("Sentry") && shots.Contains("Clear1") && shots.Contains("Clear2"),"both rooms and checkpoint");
        Check(game.Crossfires>0 && game.Flanks.Count==0 && peak>15 && seen.Contains("Lance") && seen.Contains("Dive") && seen.Contains("Rose") && seen.Contains("Cast"),
              "articulated spell cards and bullet field");
        times.Sort();
        wall.Sort();
        GD.Print($"WALL render intervals excluding readbacks N={wall.Count} p50 {wall[wall.Count/2]:F2}ms p95 {wall[(int)(wall.Count*.95)]:F2}ms p99 {wall[(int)(wall.Count*.99)]:F2}ms >25ms {wall.FindAll(t=>t>25).Count} max {wall[^1]:F2}ms");
        GD.Print($"SCARLET RUN {game.Character} {game.Frame/60f:F1}s HP {game.Health} damage {game.Received} hits {game.TotalHits} parry {game.Parries} graze {game.Grazes} break {game.Breaks} peak {peak}");
        GD.Print($"RENDER delta {times.Count} frames p50 {times[times.Count/2]:F2}ms p95 {times[(int)(times.Count*.95)]:F2}ms");
    }

    public override async void _Ready()
    {
        try
        {
            arena=(Arena)GetParent();
            string[] args=OS.GetCmdlineUserArgs();
            recording=Array.IndexOf(args,"--reel")>=0;
            bool cen=Array.IndexOf(args,"--cen")>=0, fox=Array.IndexOf(args,"--fox")>=0;
            prefix=cen ? "CenJi-" : fox ? "NineTail-" : "";
            await Frames(30);
            Check(arena.Choosing && arena.MusicPlaying,"four musical acts and combat sounds loaded");
            await Tap(cen ? Key.Key1 : fox ? Key.Key3 : Key.Key2);
            await Frames(30);
            Shot("Menu");
            if (cen && !recording && Array.IndexOf(args,"--timing")<0) await CheckTurn();
            await Tap(Key.Enter);
            await Frames(recording ? 108 : 50);
            Check(arena.Planning && arena.Duel.Frame==0 && arena.ScarletClip=="Hover","boss preview before draft");
            Shot("Plan");
            if (cen && !recording && Array.IndexOf(args,"--timing")<0)
            {
                // Hover moves from upstroke to widest span in a quarter cycle.
                await Frames(24);
                Shot("Spread");
            }
            await Tap(Key.Key1);
            Check(arena.Duel.Challenge && arena.Duel.InWaves && arena.Duel.Inscription==Crest.Echo && arena.CorrectMesh,"start "+arena.Duel.Character);
            await CompleteRun();
            if (recording || cen || fox)
            {
                await Frames(56);
                GD.Print("SCARLET VERIFIED");
                GetTree().Quit();
                return;
            }
            await Tap(Key.Enter);
            Check(arena.Duel.Phase==1 && arena.Duel.Health==100 && arena.Duel.Frame<12 && arena.Duel.Shots.Count==0,"fresh encounter on retry");
            await Tap(Key.H);
            Check(arena.Detailed,"switch to complete HUD");
            await Tap(Key.H);
            Check(!arena.Detailed,"return to four emblems");
            await Tap(Key.Escape);
            int f=arena.Duel.Frame;
            await Frames(12);
            Shot("Pause");
            Check(arena.Paused && arena.Duel.Frame==f,"pause and attack reference");
            await Tap(Key.B);
            Check(arena.Planning,"change starting crest");
            await Tap(Key.Tab);
            await Tap(Key.Key3);
            await Tap(Key.Enter);
            await Frames(14);
            await Tap(Key.Key3);
            await Tap(Key.F);
            await Tap(Key.R);
            Hold(Key.J,true);
            await Frames(24);
            Shot("Fox");
            Check(arena.Duel.Character==Hero.NineTail && arena.Duel.TotalHits>=2 && arena.Duel.Snow==3,"fox fire and Comet");
            AllUp();
            await Tap(Key.Tab);
            await Tap(Key.Key1);
            await Tap(Key.Enter);
            await Tap(Key.P);
            Check(arena.CheckpointPlan,"earned checkpoint across character changes");
            await Tap(Key.Key2);
            if (arena.Duel.AwaitingRelic) await Tap(Key.Key1);
            await Tap(Key.L);
            Check(!arena.FocusLock,"free aim");
            await Tap(Key.L);
            await Tap(Key.M);
            Check(arena.Muted,"mute");
            await Tap(Key.M);
            await Tap(Key.R);
            await Frames(12);
            Shot("Snow");
            await Tap(Key.F);
            await Frames(11);
            Shot("Frost");
            while (arena.Duel.Frame<114 && !arena.Paused) await Frames(1);
            await Tap(Key.Ctrl);
            await Frames(7);
            Shot("Guard");
            await Frames(16);
            Check(arena.Duel.Parries==1 && arena.Duel.Health==100,"CenJi mirror parry");
            await Tap(Key.Tab);
            Check(arena.Choosing && !arena.Duel.Challenge && arena.Duel.Frame==0,"return to selection");
            GD.Print("SCARLET VERIFIED");
            GetTree().Quit();
        }
        catch (Exception ex)
        {
            AllUp();
            GD.PushError(ex.ToString());
            GetTree().Quit(1);
        }
    }
}
#endif
