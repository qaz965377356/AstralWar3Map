#if DEBUG
using Godot;
using Astral.Core;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace Astral;

// Opt in with play.cmd -Verify. Exercise the viewport's real input dispatch,
// AnimationTree 4-hit combo, SpringBoneSimulator3D, forward renderer and 3-hero menu.
public partial class CourtCheck : Node
{
    private Arena arena = null!;
    private async Task Frames(int count)
    {
        for (int i = 0; i < count; i++) await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
    }
    private static void KeyEvent(Key key, bool down) =>
        Input.ParseInputEvent(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = down });
    private async Task Tap(Key key)
    {
        KeyEvent(key, true);
        await Frames(2);
        KeyEvent(key, false);
        await Frames(2);
    }
    private void Check(bool result, string label)
    {
        if (!arena.CorrectMesh)
            throw new InvalidOperationException($"Mesh selection: {arena.Duel.Character} choosing={arena.Choosing}");
        if (!result) throw new InvalidOperationException($"{label}: {arena.CurrentClip} chain={arena.Duel.Chain} frame={arena.Duel.Frame} paused={arena.Paused}");
        GD.Print("PASS ", label);
    }
    private void Shot(string name)
    {
        var view = GetViewport().GetTexture().GetImage();
        var path = ProjectSettings.GlobalizePath($"res://../Dist/{name}.png");
        if (view.SavePng(path) != Error.Ok) throw new InvalidOperationException(path);
    }
    private void Click(float x, float y, bool down)
    {
        GetViewport().PushInput(new InputEventMouseButton
        {
            ButtonIndex = MouseButton.Left, Position = new(x, y), Pressed = down
        }, true);
    }

    private async Task VerifyFourHitCombo(string tag)
    {
        var seen = new HashSet<string>();
        bool entered = false, chained = false;
        bool redwing = arena.Duel.Character == Hero.Redwing;
        bool strideSeen = false;
        var litStages = new HashSet<int>();
        if (redwing) KeyEvent(Key.D, true);
        KeyEvent(Key.J, true);
        for (int i = 0; i < arena.Duel.CutFrames * 4 + 4; i++)
        {
            await Frames(1);
            if (redwing && i == 8) KeyEvent(Key.D, false);
            // Read the mixer, not only the requested clip. A hard Start can
            // visit all four states without ever blending two poses.
            string playing = arena.MotionPlayback.GetCurrentNode().ToString();
            if (!playing.StartsWith("Slash", StringComparison.Ordinal)) continue;
            seen.Add(playing);
            if (redwing && arena.BladeLightVisible) litStages.Add(arena.Duel.Chain);
            if (redwing && i < 8 && arena.MovingCutWeight > .9f) strideSeen = true;
            string from = arena.MotionPlayback.GetFadingFromNode().ToString();
            entered |= from == "Locomotion";
            chained |= from.StartsWith("Slash", StringComparison.Ordinal) && from != playing;
        }
        KeyEvent(Key.J, false);
        Check(seen.Contains("Slash1") && seen.Contains("Slash2") &&
              seen.Contains("Slash3") && seen.Contains("Slash4"),
              $"{tag} 4-hit combo ({string.Join(",", seen)})");
        if (redwing)
        {
            Check(strideSeen && arena.MovingCutWeight < .01f, "Redwing moving cut and planted follow-up");
            Check(litStages.SetEquals([1, 2, 3, 4]), "blade light on each Redwing cut");
        }
        Check(entered && chained, $"{tag} crossfades into and between attacks");
    }

    public override async void _Ready()
    {
        try
        {
            arena = (Arena)GetParent();
            await Frames(32);
            Check(arena.Choosing && arena.Duel.Frame == 0 && arena.CurrentClip == "Idle", "menu idle");
            Shot("CenJi");

            // Select Redwing via card 2
            Click(240, 440, true);
            Click(240, 440, false);
            await Frames(16);
            Check(arena.Duel.Character == Hero.Redwing && arena.Choosing, "click Redwing");
            Shot("Redwing");

            // Select NineTail via card 3 and drag-rotate turntable
            Click(240, 550, true);
            Click(240, 550, false);
            await Frames(16);
            Check(arena.Duel.Character == Hero.NineTail && arena.Choosing, "click NineTail");
            Shot("NineTail");
            Click(990, 430, true);
            GetViewport().PushInput(new InputEventMouseMotion { Position = new(1240, 430), Relative = new(250, 0) }, true);
            Click(1240, 430, false);
            await Frames(10);
            Shot("NineTailBack");

            // Enter court as NineTail and test Walk, Run, 4-hit combo, Dodge, Guard
            Click(169, 716, true);
            Click(169, 716, false);
            await Frames(12);
            Check(!arena.Choosing && arena.Duel.Frame > 0 && arena.CurrentClip == "Idle", "enter court NineTail");
            KeyEvent(Key.A, true);
            await Frames(15);
            KeyEvent(Key.A, false);
            Check(arena.Duel.Position.X < -.4f && arena.CurrentClip == "Run", "NineTail run");
            await Tap(Key.Enter);
            await VerifyFourHitCombo("NineTail");
            Shot("NineTailSlash");
            await Tap(Key.Space);
            Check(arena.CurrentClip == "Dodge", "NineTail dodge");
            await Tap(Key.Ctrl);
            Check(arena.Duel.Guarding && arena.CurrentClip == "Guard", "NineTail guard");

            // Switch to Redwing via Tab + 2 and test combo, run, pause
            await Tap(Key.Tab);
            await Tap(Key.Key2);
            await Tap(Key.T);
            Click(720, 286, true);
            Click(720, 286, false);
            await Frames(4);
            Check(arena.CurrentClip == "Slash1", "left button Slash1");
            await Tap(Key.Enter);
            KeyEvent(Key.A, true);
            await Frames(15);
            KeyEvent(Key.A, false);
            Check(arena.Duel.Position.X < -.4f && arena.CurrentClip == "Run", "Redwing run");
            Shot("Run");
            await VerifyFourHitCombo("Redwing");
            Shot("Slash");
            Check(arena.Duel.Targets[2].Health < 180 || arena.Duel.Targets[3].Health < 180, "Redwing damage");
            await Tap(Key.Space);
            Check(arena.CurrentClip == "Dodge" && !arena.BladeLightVisible, "Redwing dodge clears blade light");
            await Tap(Key.Escape);
            int frozen = arena.Duel.Frame;
            await Frames(9);
            Check(arena.Paused && arena.Duel.Frame == frozen, "pause");

            // Switch to CenJi via Tab + 1 and test walk, 4-hit combo, guard, reset, skills, victory
            await Tap(Key.Tab);
            await Tap(Key.Key1);
            Check(arena.Choosing && arena.Duel.Character == Hero.CenJi && !arena.Paused, "reselect CenJi");
            await Tap(Key.T);
            KeyEvent(Key.Shift, true);
            KeyEvent(Key.S, true);
            await Frames(18);
            Check(arena.CurrentClip == "Walk" && arena.Duel.Position.Y > 0, "CenJi walk");
            KeyEvent(Key.S, false);
            KeyEvent(Key.Shift, false);
            await Tap(Key.Enter);
            await VerifyFourHitCombo("CenJi");
            Check(arena.Duel.Targets[3].Health < 180, "CenJi attack");
            Shot("CenJiSlash");
            await Tap(Key.Ctrl);
            Check(arena.Duel.Guarding && arena.CurrentClip == "Guard", "CenJi guard");
            await Frames(122);
            Shot("Warning");
            await Tap(Key.Enter);
            Check(arena.Duel.Frame < 15 && arena.Duel.Health == 100 && arena.Duel.Targets[3].Health == 180, "reset");
            await Tap(Key.R);
            await Frames(56);
            Check(arena.Duel.Targets[3].Health == 0, "three pulses");
            await Tap(Key.Tab);
            await Tap(Key.Key2);
            await Tap(Key.T);
            KeyEvent(Key.D, true);
            // The court grew from 9 to 12.6 m. Keep pushing against the
            // actual boundary while locomotion blends to idle.
            for (int tick=0; tick<4*Duel.Hz && arena.Duel.Position.Length()<Duel.Limit-.001f; tick++)
                await Frames(1);
            await Frames(12);
            KeyEvent(Key.D, false);
            Check(Mathf.IsEqualApprox(arena.Duel.Position.Length(), Duel.Limit), "boundary clamp");
            Check(arena.CurrentClip == "Idle", "stop at edge");
            Shot("Boundary");
            await Tap(Key.Enter);
            await Tap(Key.Q);
            Check(arena.Duel.Position.Length() > 0 && arena.Duel.Cooldown(Skill.Dash) > 0, "dash and cooldown");
            await Tap(Key.F);
            Check(arena.Duel.Cooldown(Skill.Frost) > 0, "fan skill");
            await Tap(Key.Enter);
            await Tap(Key.R);
            KeyEvent(Key.W, true);
            await Frames(29);
            KeyEvent(Key.W, false);
            await Frames(20);
            KeyEvent(Key.J, true);
            // A 16-tick Redwing cycle deals 121 damage in 64 ticks. With only
            // the three initial pulses, the 1800 HP tower needs 53 swings.
            await Frames(896);
            KeyEvent(Key.J, false);
            Check(arena.Duel.Won && arena.Duel.Health > 0, "defeat all six");
            GD.Print("Last FPS sample (test limit 120): ", Engine.GetFramesPerSecond());
            Shot("Clear");
            await Tap(Key.Tab);
            Check(arena.Choosing && arena.Duel.Frame == 0, "return from victory");
            GD.Print("COURT VERIFIED");
            GetTree().Quit();
        }
        catch (Exception e)
        {
            GD.PushError(e.ToString());
            GetTree().Quit(1);
        }
    }
}
#endif
