using Astral.Core;
using Godot;
using System.Collections.Generic;

namespace Astral;

// The gate and both phases each have their own time signature, melodic form
// and seamless loop. Only the departing and entering scores run during fades.
internal partial class Resonance : Node
{
    private readonly AudioStreamPlayer[] score=[new(),new(),new(),new()];
    private readonly AudioStreamPlayer voice=new();
    private readonly AudioStreamPlayer[] voices=new AudioStreamPlayer[22];
    private readonly Dictionary<string,AudioStream> samples=new();
    private readonly Dictionary<string,int> last=new();
    private readonly float[] levels=new float[4];
    private int cursor,scene=-1,cast,frame,hits,contactAt=-90;
    private bool paused,resolved;
    public bool Muted { get; private set; }
    internal bool Playing=>scene>=0 && score[scene].Playing && samples.Count==38 && !samples.ContainsValue(null!);
    internal int Act=>scene;

    public override void _Ready()
    {
        var titles=new[]{"Nocturne","NightFlight","Tempest","Gate"};
        for (int i=0;i<score.Length;i++)
        {
            var track=GD.Load<AudioStreamOggVorbis>($"res://Audio/{titles[i]}.ogg");
            track.Loop=true;
            score[i].Stream=track;
            score[i].VolumeDb=-80;
            AddChild(score[i]);
        }
        AddChild(voice);
        for (int i=0;i<voices.Length;i++)
        {
            voices[i]=new AudioStreamPlayer();
            AddChild(voices[i]);
        }
        foreach (var sample in new[]{"Chime","Omen","Impact","Gale","Wisp","Mirror","Clear","Lost",
            "RushCall","ThornCall","SpearCall","MoonCall","BatCall","DarkLaugh","Crush","Crack",
            "DrawBlade","DrawSilk","DrawFox","BladeBite","CaneBite","OrbBite","FinishHit","FocusParry",
            "CrackGuard","BodyHit","Glide","CutThrough","BreakFrost","Butterfly","Lotus","Oath","Release",
            "RushWind","GateOpen","BossGate","Silk","EdgeBite"})
            samples.Add(sample,GD.Load<AudioStream>($"res://Audio/{sample}.wav"));
        // Peak protection for overlapping chord hits, never touch system audio.
        AudioServer.AddBusEffect(0,new AudioEffectHardLimiter {CeilingDb=-1.2f,Release=.083f});
    }

    public void Scene(int index)
    {
        int prior=scene;
        scene=index;
        resolved=false;
        Pause(false);
        foreach(var v in voices) v.Stop();
        voice.Stop();
        last.Clear();
        cast=frame=hits=0;
        contactAt=-90;
        if (index!=prior || index!=0)
        {
            levels[index]=0;
            score[index].VolumeDb=-80;
            score[index].Play();
        }
        if (index==1) Note(prior==3 ? "BossGate" : "Mirror",prior==3 ? -10 : -12,prior==3 ? 1 : .78f);
        if (index==3) Note("GateOpen",-12);
    }

    public void Menu()=>Note("Chime",-16,1.15f);
    public void Pause(bool pause)
    {
        paused=pause;
        voice.StreamPaused=pause;
        foreach(var v in voices) if (v.Playing || v.StreamPaused) v.StreamPaused=pause;
    }

    public void Toggle()
    {
        Muted=!Muted;
        if (Muted) {foreach(var v in voices) v.Stop(); voice.Stop();}
        else Menu();
    }

    public override void _Process(double delta)
    {
        if (scene<0) return;
        float gain=paused || resolved ? -22 : scene==0 ? -16 : voice.Playing ? -11.6f : scene==3 ? -9.2f : -7.3f;
        for (int i=0;i<score.Length;i++)
        {
            var track=score[i];
            if (scene!=i && !track.Playing) continue;
            float goal=scene==i ? Mathf.DbToLinear(gain) : 0;
            levels[i]=Mathf.MoveToward(levels[i],goal,(float)delta*(i==scene ? 1.24f : .96f));
            track.VolumeDb=Muted || levels[i]<=.0001f ? -80 : Mathf.LinearToDb(levels[i]);
            if (scene!=i && levels[i]<=0) track.Stop();
        }
    }

    private void Call(string sample)
    {
        if (Muted) return;
        voice.Stream=samples[sample];
        voice.VolumeDb=-6.7f;
        voice.Play();
    }

    private void Note(string sample,float gain,float pitch=1,int gap=0)
    {
        if (Muted) return;
        if (gap>0 && last.TryGetValue(sample,out int when) && frame-when<gap) return;
        last[sample]=frame;
        var v=voices[cursor++%voices.Length];
        v.Stream=samples[sample];
        v.PitchScale=pitch;
        v.VolumeDb=gain;
        v.Play();
    }

    public void Play(Effect fx,Hero hero,int tick)
    {
        frame=tick;
        float tone=hero switch {Hero.CenJi=>.94f,Hero.Redwing=>1f,_=>1.08f};
        bool fox=hero==Hero.NineTail;
        bool blade=hero==Hero.Redwing;
        switch(fx.Kind)
        {
            case Cue.Store:
                Note("Chime",-19,fx.Value switch {1=>.94f,2=>1.18f,_=>1.41f});
                break;
            case Cue.Unseal:
                Note(fox ? "Lotus" : blade ? "Butterfly" : "BreakFrost",-14f,1.24f-.09f*fx.Value);
                Note("Release",-16,1.39f);
                break;
            case Cue.Resonate: Note("Wisp",-19,1.33f,12);break;
            case Cue.Attune: Note("Mirror",-14,1.16f);break;
            case Cue.Ascend: Note("Oath",-14,1.29f);break;
            case Cue.Prime: Note("Silk",-21,.92f,14);break;
            case Cue.Burst: Note("Impact",-17,1.17f,12);break;
            case Cue.Cut:
                float pitch=fx.Value switch {2=>1.064f,3=>1.129f,4=>.874f,_=>.978f};
                Note(fox ? "DrawFox" : blade ? "DrawBlade" : "DrawSilk",fx.Value==4 ? -15.3f : -17.1f,pitch);
                break;
            case Cue.Foxfire:
                if (!fox) Note("Wisp",-23,1.15f,8);
                break;
            case Cue.Hit:
                if (fx.Source==Skill.None)
                {
                    Note("OrbBite",-19,1.31f,6);
                    break;
                }
                if (frame-contactAt<3) break;
                contactAt=frame;
                bool heavy=fx.Radius>.6f;
                float accent=1+.023f*((hits++*3)%5-2);
                Note(fox ? "OrbBite" : blade ? hits%2==0 ? "EdgeBite" : "BladeBite" : "CaneBite",heavy ? -12.8f : -14.2f,
                    accent*(heavy ? .87f : 1),3);
                if (heavy || fx.Value>=135)
                    Note("FinishHit",fx.Value>=155 ? -13.4f : -15.5f,accent*tone,8);
                break;
            case Cue.Block: Note("CrackGuard",-13,1.24f,4);break;
            case Cue.Hurt:
                if (last.GetValueOrDefault("CrackGuard",-1)!=frame) Note("BodyHit",-9.3f,fx.Value>=14 ? .88f : 1.06f);
                break;
            case Cue.Ring:
                if (fx.Value==0)
                {
                    Note("Oath",-10,tone);
                    Note(fox ? "Lotus" : blade ? "Butterfly" : "BreakFrost",-16,tone*.88f);
                }
                else if (!fox || fx.Value%2==0) Note(fox?"DrawFox":blade?"DrawBlade":"BreakFrost",-20f,.94f+fx.Value*.053f,7);
                break;
            case Cue.Seal: Note("DrawFox",-19,1.19f-fx.Value*.071f);break;
            case Cue.Frost: Note(fox ? "Lotus" : blade ? "Butterfly" : "BreakFrost",-10.6f);break;
            case Cue.Dash: Note("CutThrough",fx.Value>0 ? -10 : -12,tone);break;
            case Cue.Return: Note("CutThrough",-12,tone*.79f); Note("Glide",-17,1.23f);break;
            case Cue.Dodge: Note("Glide",-13,tone);break;
            case Cue.Guard: Note("Chime",-19,.67f);break;
            case Cue.Graze: case Cue.Evade: Note("Chime",-22,1.47f,9);break;
            case Cue.Charge: Note("Chime",-16,1.22f);break;
            case Cue.Perfect: Note("FocusParry",-7.8f);break;
            case Cue.Shatter:
                Note("CrackGuard",fx.Actor<0 ? -10.4f : -15,.92f,13);
                if(fx.Actor<0) Note("Crack",-13.4f,.82f);
                break;
            case Cue.Signal: Note("RushWind",-19,fx.Value==(int)Intent.Slam ? .72f : 1.19f,17);break;
            case Cue.Swoop: Note("Gale",-17,fx.Value==(int)Intent.Cleave ? .76f : 1.12f);break;
            case Cue.Barrage: Note("Wisp",-16,.89f);break;
            case Cue.Crush: Note("Impact",-11,.68f);break;
            case Cue.Vanish: Note("Release",-14,.96f+fx.Actor*.034f,7);break;
            case Cue.Passage: Note("GateOpen",-12,fx.Value==1 ? 1.15f : .92f);break;
            // Keep all voice calls and attack accents from the previous fight.
            case Cue.Call: Call(fx.Value==(int)Pattern.Lance ? "RushCall" : "ThornCall");break;
            case Cue.Cataclysm: Note("Crush",-9,.81f); Note("Impact",-9,.63f);break;
            case Cue.BloodRing: Note("Gale",-14,.68f);break;
            case Cue.Lance: case Cue.Dive: Note("Impact",-8,fx.Kind==Cue.Dive ? .74f : 1.08f);break;
            case Cue.Awake: Note("Mirror",-10,.66f); if(scene==1) Call("MoonCall");break;
            case Cue.Windup:
                if (fx.Value==(int)Pattern.Spear) Call("SpearCall");
                else if (fx.Value==(int)Pattern.Rosette) Call("BatCall");
                else if (fx.Value==(int)Pattern.Spiral && cast++%2==0) Call("DarkLaugh");
                else Note("Omen",-16,57f/fx.Frames);
                break;
            case Cue.Volley: Note("Wisp",-19,.72f+fx.Value*.018f);break;
            case Cue.Victory: case Cue.Death:
                resolved=true;
                voice.Stop();
                Note(fx.Kind==Cue.Victory ? "Clear" : "Lost",-7);
                break;
        }
    }
}
