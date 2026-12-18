using Astral.Core;
using Godot;
using System.Collections.Generic;
using Map = Godot.BaseMaterial3D.TextureParam;
using V = System.Numerics.Vector2;

namespace Astral;

public partial class Arena : Node3D
{
    private sealed class Fighter
    {
        private static readonly string[] LoopClips = ["Idle", "Walk", "Run", "Guard"];
        private static readonly string[] ActionClips = ["Guard", "Dodge", "Slash1", "Slash2", "Slash3", "Slash4"];

        public readonly Node3D Model;
        public readonly AnimationPlayer Motion;
        public readonly AnimationTree Tree;
        public readonly AnimationNodeStateMachinePlayback Playback;
        public readonly SpringBoneSimulator3D? Spring;

        private string state = "Locomotion";
        private string locoLabel = "Idle";
        private float speedBlend;
        private string actionNode = "";

        public string ActiveClip => state == "Locomotion" ? locoLabel : state;

        public Fighter(Hero hero)
        {
            Model = GD.Load<PackedScene>($"res://Assets/{hero}Battle.glb").Instantiate<Node3D>();
            var filtered = new Dictionary<Texture2D, Texture2D>();
            foreach (var node in Model.FindChildren("*", "MeshInstance3D", true, false))
            {
                var mesh = ((MeshInstance3D)node).Mesh;
                for (int i = 0; i < mesh.GetSurfaceCount(); i++)
                {
                    if (mesh.SurfaceGetMaterial(i) is not StandardMaterial3D mat) continue;
                    // Keep the baked creases. The directional lights provide highlights.
                    mat.VertexColorUseAsAlbedo = true;
                    mat.MetallicSpecular = mat.Metallic > .25f ? .38f : .15f;
                    bool face = mat.ResourceName is "rose porcelain" or "face" or "face_porcelain";
                    mat.DisableReceiveShadows = face;
                    mat.EmissionEnergyMultiplier = face ? .72f : .32f;
                    foreach (var slot in new[] { Map.Albedo, Map.Emission, Map.Normal, Map.Roughness })
                    {
                        var tex = mat.GetTexture(slot);
                        if (tex == null) continue;
                        if (!filtered.TryGetValue(tex, out var result))
                        {
                            using var image = tex.GetImage();
                            result = tex;
                            if (!image.HasMipmaps() && image.GenerateMipmaps(slot == Map.Normal) == Error.Ok)
                                result = ImageTexture.CreateFromImage(image);
                            filtered.Add(tex, result);
                        }
                        mat.SetTexture(slot, result);
                    }
                }
            }

            Motion = (AnimationPlayer)Model.FindChildren("*", "AnimationPlayer", true, false)[0];
            foreach (string name in LoopClips)
            {
                if (Motion.HasAnimation(name))
                    Motion.GetAnimation(name).LoopMode = Animation.LoopModeEnum.Linear;
            }

            Tree = BuildAnimationTree(Motion);
            Model.AddChild(Tree);
            Tree.AnimPlayer = Tree.GetPathTo(Motion);
            Tree.Active = true;
            Playback = (AnimationNodeStateMachinePlayback)Tree.Get("parameters/state_machine/playback");

            var skeletons = Model.FindChildren("*", "Skeleton3D", true, false);
            if (skeletons.Count > 0 && skeletons[0] is Skeleton3D skeleton)
                Spring = AttachSpringPhysics(skeleton, hero);
        }

        private static AnimationTree BuildAnimationTree(AnimationPlayer player)
        {
            // 1D BlendSpace for silky Idle <-> Walk <-> Run velocity blending with cycle sync.
            var locomotion = new AnimationNodeBlendSpace1D
            {
                MinSpace = 0f,
                MaxSpace = 1f,
                BlendMode = AnimationNodeBlendSpace1D.BlendModeEnum.Interpolated,
                SyncMode = AnimationNodeBlendSpace1D.SyncModeEnum.CyclicMutable,
            };
            locomotion.AddBlendPoint(new AnimationNodeAnimation { Animation = "Idle" }, 0f);
            locomotion.AddBlendPoint(new AnimationNodeAnimation { Animation = "Walk" }, 0.35f);
            locomotion.AddBlendPoint(new AnimationNodeAnimation { Animation = "Run" }, 1f);

            var sm = new AnimationNodeStateMachine();
            sm.AddNode("Locomotion", locomotion);
            var actions = new List<string>();
            foreach (string clip in ActionClips)
            {
                if (!player.HasAnimation(clip)) continue;
                // Godot rejects edges from a state to itself. Alternate two players of
                // the same take on repeated cues so the outgoing pose can fade out.
                foreach (string node in clip == "Guard" ? new[] { clip } : new[] { clip, clip + "Repeat" })
                {
                    // Only scale the take. Scaling the whole graph also shortens its fades.
                    var take = new AnimationNodeBlendTree();
                    take.AddNode("clip", new AnimationNodeAnimation { Animation = clip });
                    take.AddNode("rate", new AnimationNodeTimeScale());
                    take.ConnectNode("rate", 0, "clip");
                    take.ConnectNode("output", 0, "rate");
                    sm.AddNode(node, take);
                    actions.Add(node);
                }
            }

            static AnimationNodeStateMachineTransition Xfade(float seconds, bool auto = false) => new()
            {
                XfadeTime = seconds,
                Reset = true,
                SwitchMode = AnimationNodeStateMachineTransition.SwitchModeEnum.Immediate,
                AdvanceMode = auto
                    ? AnimationNodeStateMachineTransition.AdvanceModeEnum.Auto
                    : AnimationNodeStateMachineTransition.AdvanceModeEnum.Enabled,
            };

            sm.AddTransition("Start", "Locomotion", Xfade(0f, auto: true));
            foreach (string clip in actions)
            {
                // Snappy entry (60ms) into attacks/dodge/guard, cushioned recovery (190ms) back to Locomotion.
                sm.AddTransition("Locomotion", clip, Xfade(0.06f));
                sm.AddTransition(clip, "Locomotion", Xfade(0.19f));
                foreach (string other in actions)
                {
                    if (other == clip) continue;
                    sm.AddTransition(clip, other, Xfade(0.07f));
                }
            }

            var root = new AnimationNodeBlendTree();
            root.AddNode("state_machine", sm);
            root.AddNode("time_scale", new AnimationNodeTimeScale());
            root.ConnectNode("time_scale", 0, "state_machine");
            root.ConnectNode("output", 0, "time_scale");

            return new AnimationTree
            {
                Name = "AnimTree",
                TreeRoot = root,
            };
        }

        private static SpringBoneSimulator3D AttachSpringPhysics(Skeleton3D skeleton, Hero hero)
        {
            var sim = new SpringBoneSimulator3D
            {
                Name = "SpringPhysics",
                ExternalForce = new Vector3(0f, -0.06f, 0.04f),
            };
            skeleton.AddChild(sim);

            void AddSphere(string bone, float radius, Vector3 offset)
            {
                if (skeleton.FindBone(bone) < 0) return;
                sim.AddChild(new SpringBoneCollisionSphere3D
                {
                    BoneName = bone,
                    Radius = radius,
                    PositionOffset = offset,
                });
            }

            void AddCapsule(string bone, float radius, float height, Vector3 offset)
            {
                if (skeleton.FindBone(bone) < 0) return;
                sim.AddChild(new SpringBoneCollisionCapsule3D
                {
                    BoneName = bone,
                    Radius = radius,
                    Height = height,
                    PositionOffset = offset,
                });
            }

            // Core body colliders prevent hair, sleeves, skirts, ribbons & fox tail from penetrating torso/legs.
            AddSphere("Head", 0.115f, new Vector3(0f, 0.09f, 0f));
            AddCapsule("Chest", 0.135f, 0.34f, new Vector3(0f, 0.08f, 0f));
            AddCapsule("Hips", 0.145f, 0.30f, new Vector3(0f, 0.04f, 0.02f));
            AddCapsule("ThighL", 0.078f, 0.44f, new Vector3(0f, 0.22f, 0f));
            AddCapsule("ThighR", 0.078f, 0.44f, new Vector3(0f, 0.22f, 0f));

            var chains = new List<(string root, string end, float stiff, float drag, float grav, float rad, float extLen)>();
            switch (hero)
            {
                case Hero.CenJi:
                    chains.Add(("Hair", "Ends", 0.95f, 0.34f, 0.22f, 0.035f, 0.24f));
                    chains.Add(("Braid", "Tassel", 1.15f, 0.38f, 0.24f, 0.022f, 0.14f));
                    chains.Add(("Sleeve", "Sleeve", 1.05f, 0.40f, 0.18f, 0.030f, 0.22f));
                    chains.Add(("TrainL", "HemL", 0.85f, 0.36f, 0.20f, 0.032f, 0.28f));
                    chains.Add(("TrainR", "HemR", 0.85f, 0.36f, 0.20f, 0.032f, 0.28f));
                    break;
                case Hero.Redwing:
                    chains.Add(("Hair", "Ends", 0.95f, 0.34f, 0.22f, 0.035f, 0.26f));
                    chains.Add(("SkirtL", "SkirtL", 1.25f, 0.44f, 0.18f, 0.028f, 0.22f));
                    chains.Add(("SkirtR", "SkirtR", 1.25f, 0.44f, 0.18f, 0.028f, 0.22f));
                    chains.Add(("SkirtB", "SkirtB", 1.15f, 0.42f, 0.18f, 0.028f, 0.22f));
                    break;
                case Hero.NineTail:
                    chains.Add(("HairL", "HairEndL", 0.90f, 0.34f, 0.20f, 0.036f, 0.22f));
                    chains.Add(("HairR", "HairEndR", 0.90f, 0.34f, 0.20f, 0.036f, 0.22f));
                    chains.Add(("SleeveL", "SleeveEndL", 0.82f, 0.38f, 0.16f, 0.034f, 0.22f));
                    chains.Add(("SleeveR", "SleeveEndR", 0.82f, 0.38f, 0.16f, 0.034f, 0.22f));
                    chains.Add(("RibbonL", "RibbonEndL", 0.72f, 0.30f, 0.15f, 0.028f, 0.32f));
                    chains.Add(("RibbonR", "RibbonEndR", 0.72f, 0.30f, 0.15f, 0.028f, 0.32f));
                    chains.Add(("Tail01", "Tail04", 0.78f, 0.32f, 0.06f, 0.068f, 0.18f));
                    break;
            }

            var valid = new List<(string root, string end, float stiff, float drag, float grav, float rad, float extLen)>();
            foreach (var c in chains)
            {
                if (skeleton.FindBone(c.root) >= 0 && skeleton.FindBone(c.end) >= 0)
                    valid.Add(c);
            }

            sim.SettingCount = valid.Count;
            for (int i = 0; i < valid.Count; i++)
            {
                var c = valid[i];
                sim.SetRootBoneName(i, c.root);
                sim.SetEndBoneName(i, c.end);
                sim.SetExtendEndBone(i, true);
                sim.SetEndBoneLength(i, c.extLen);
                sim.SetStiffness(i, c.stiff);
                sim.SetDrag(i, c.drag);
                sim.SetGravity(i, c.grav);
                sim.SetRadius(i, c.rad);
                sim.SetEnableAllChildCollisions(i, true);
            }
            return sim;
        }

        public void SetPaused(bool paused)
        {
            Tree.Set("parameters/time_scale/scale", paused ? 0f : 1f);
        }

        public void ResetToIdle()
        {
            state = "Locomotion";
            locoLabel = "Idle";
            speedBlend = 0f;
            actionNode = "";
            Tree.Set("parameters/time_scale/scale", 1f);
            Tree.Set("parameters/state_machine/Locomotion/blend_position", 0f);
            Playback.Start("Locomotion", true);
            Spring?.Reset();
        }

        public void UpdateLocomotion(bool moving, bool walk)
        {
            float target = !moving ? 0f : walk ? 0.35f : 1f;
            locoLabel = !moving ? "Idle" : walk ? "Walk" : "Run";
            // Responsive yet smooth speed damping so Idle <-> Walk <-> Run blends seamlessly.
            speedBlend = Mathf.MoveToward(speedBlend, target, target > speedBlend ? 0.16f : 0.12f);
            Tree.Set("parameters/state_machine/Locomotion/blend_position", speedBlend);
            if (state != "Locomotion")
            {
                state = "Locomotion";
                actionNode = "";
                Playback.Travel("Locomotion");
            }
        }

        public void Trigger(string clip, bool restart = false, float speed = 1f)
        {
            if (!Motion.HasAnimation(clip)) return;
            if (state == clip && !restart) return;
            actionNode = restart && clip != "Guard" && actionNode == clip ? clip + "Repeat" : clip;
            state = clip;
            Tree.Set($"parameters/state_machine/{actionNode}/rate/scale", speed);
            Playback.Travel(actionNode);
        }

        public float MoveBlend => speedBlend;
    }

    public static StandardMaterial3D Paint(Color c, float glow = 0) => new()
    {
        AlbedoColor = c, Roughness = .52f, EmissionEnabled = glow > 0, Emission = c, EmissionEnergyMultiplier = glow
    };

    private readonly Camera3D camera = new() { Current = true, Far = 110 };
    private readonly CameraAttributesPractical portraitLens = new()
    {
        DofBlurFarEnabled = true, DofBlurFarDistance = 5.1f, DofBlurFarTransition = 9, DofBlurAmount = .046f
    };
    private readonly OmniLight3D fill = new()
    {
        Position = new(.22f, 1.78f, 1.26f), LightColor = new("ffdfc9"),
        LightEnergy = 1.18f, LightSpecular = .12f, OmniRange = 2.15f
    };
    private readonly Effects fx = new();
    private readonly Node3D field = new();
    private readonly Hud hud = new();
    private readonly Fighter[] cast = new Fighter[System.Enum.GetValues<Hero>().Length];
    private readonly Node3D[] beacons = new Node3D[6];
    private Fighter Actor => cast[(int)Duel.Character];
    private Skill request;
    private int actionUntil;
    private float zoom = 1f;
    private float visualYaw, visualBank;
    private bool dragging, waitRelease;
    internal Duel Duel { get; private set; } = new(true);
    internal bool Choosing { get; private set; } = true;
    internal bool Paused { get; private set; }
    internal bool Finished => Duel.Health == 0 || Duel.Won;
    internal string CurrentClip => Actor.ActiveClip;
#if DEBUG
    internal AnimationNodeStateMachinePlayback MotionPlayback => Actor.Playback;
#endif
    internal Vector2 TargetLabel(int i) => camera.UnprojectPosition(
        beacons[i].Position + Vector3.Up * (Duel.Targets[i].Boss ? 2.47f : 1.33f));

    public override void _Ready()
    {
        AddChild(new Court());
        AddChild(camera);
        AddChild(fill);
        AddChild(fx);
        AddChild(field);
        for (int i = 0; i < beacons.Length; i++)
        {
            beacons[i] = Court.Beacon(Duel.Targets[i].Boss);
            field.AddChild(beacons[i]);
        }
        foreach (Hero hero in System.Enum.GetValues<Hero>())
        {
            var fighter = cast[(int)hero] = new Fighter(hero);
            AddChild(fighter.Model);
        }
        var layer = new CanvasLayer();
        AddChild(layer);
        hud.Arena = this;
        layer.AddChild(hud);
        Choose(Hero.CenJi);
#if DEBUG
        if (System.Array.IndexOf(OS.GetCmdlineUserArgs(), "--verify-court") >= 0)
            AddChild(new CourtCheck());
#endif
    }

    private void Choose(Hero hero)
    {
        Choosing = true;
        dragging = false;
        Reset(hero);
        camera.Attributes = portraitLens;
        camera.Fov = 30;
        camera.Position = new(-.84f, .90f, 4.74f);
        camera.LookAt(new(-.84f, .96f, 0));
        Actor.Model.Rotation = new(0, -.19f, 0);
        hud.QueueRedraw();
    }

    private void Begin()
    {
        Choosing = dragging = false;
        Reset(Duel.Character);
        camera.Attributes = null;
        camera.Fov = 38;
        Sync(false, false, snapFacing: true);
    }

    private void Reset(Hero hero)
    {
        Duel.Emitted -= OnCue;
        Duel = new Duel(true, hero);
        Duel.Emitted += OnCue;
        request = Skill.None;
        actionUntil = 0;
        Paused = false;
        visualYaw = Mathf.Atan2(Duel.Facing.X, Duel.Facing.Y);
        visualBank = 0f;
        waitRelease = Input.IsMouseButtonPressed(MouseButton.Left);
        fill.Visible = Choosing;
        field.Visible = !Choosing;
        fx.Clear();
        fx.Accent = hero switch
        {
            Hero.CenJi => new("69e3ff"),
            Hero.Redwing => new("ff729e"),
            _ => new("f2a8ff"),
        };
        foreach (var f in cast)
        {
            bool active = f == Actor;
            f.Model.Visible = active;
            f.Tree.Active = active;
        }
        Actor.Model.Position = Vector3.Zero;
        Actor.ResetToIdle();
        hud.QueueRedraw();
    }

    public override void _Notification(int what)
    {
        if (what != NotificationApplicationFocusOut || !IsNodeReady()) return;
        dragging = false;
        if (!Choosing && !Finished) Pause(true);
    }

    private void Pause(bool paused)
    {
        Paused = paused;
        request = Skill.None;
        Actor.SetPaused(paused);
        hud.QueueRedraw();
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (Choosing)
        {
            if (e is InputEventKey { Pressed: true, Echo: false } key)
            {
                int count = cast.Length;
                int cur = (int)Duel.Character;
                switch (key.Keycode)
                {
                    case Key.Key1: Choose(Hero.CenJi); break;
                    case Key.Key2: Choose(Hero.Redwing); break;
                    case Key.Key3: Choose(Hero.NineTail); break;
                    case Key.A:
                    case Key.Left:
                    case Key.Up:
                        Choose((Hero)((cur + count - 1) % count));
                        break;
                    case Key.D:
                    case Key.Right:
                    case Key.Down:
                        Choose((Hero)((cur + 1) % count));
                        break;
                    case Key.Enter:
                    case Key.Space:
                        Begin();
                        break;
                }
            }
            if (e is InputEventMouseButton { ButtonIndex: MouseButton.Left } button)
            {
                dragging = false;
                if (!button.Pressed) return;
                switch (hud.Hit(button.Position))
                {
                    case 0: Choose(Hero.CenJi); break;
                    case 1: Choose(Hero.Redwing); break;
                    case 2: Choose(Hero.NineTail); break;
                    case 3: Begin(); break;
                    default: dragging = true; break;
                }
            }
            if (e is InputEventMouseMotion mouse)
            {
                if (dragging) Actor.Model.RotateY(mouse.Relative.X * .012f);
                hud.Hover(mouse.Position);
            }
            return;
        }
        if (e is InputEventKey { Pressed: true, Echo: false } k)
        {
            if (k.Keycode == Key.Tab) { Choose(Duel.Character); return; }
            if (k.Keycode == Key.Enter) { Begin(); return; }
            if (k.Keycode == Key.Escape && !Finished) { Pause(!Paused); return; }
            if (Paused || Finished) return;
            request = k.Keycode switch
            {
                Key.Q => Skill.Dash, Key.E => Skill.Guard, Key.F => Skill.Frost,
                Key.R => Skill.Egret, Key.Space => Skill.Dodge, Key.J => Skill.Cut, _ => request
            };
        }
        if (!Paused && !Finished && e is InputEventMouseButton { Pressed: true } wheel)
        {
            int step = wheel.ButtonIndex switch { MouseButton.WheelUp => -1, MouseButton.WheelDown => 1, _ => 0 };
            zoom = Mathf.Clamp(zoom + .1f * step, .65f, 1.25f);
        }
        if (e is InputEventMouseButton { ButtonIndex: MouseButton.Left } b)
        {
            if (!b.Pressed) waitRelease = false;
            else if (!Paused && !Finished && !waitRelease) request = Skill.Cut;
        }
    }

    public override void _PhysicsProcess(double delta)
    {
        if (Choosing || Paused || Finished) return;
        int Down(Key key) => Input.IsPhysicalKeyPressed(key) ? 1 : 0;
        V move = new(Down(Key.D) - Down(Key.A), Down(Key.S) - Down(Key.W));
        bool walk = Input.IsKeyPressed(Key.Shift);
        bool auto = Input.IsPhysicalKeyPressed(Key.J);
        if (!Input.IsMouseButtonPressed(MouseButton.Left)) waitRelease = false;
        if (request == Skill.None && (auto || (!waitRelease && Input.IsMouseButtonPressed(MouseButton.Left))))
            request = Skill.Cut;

        var mouse = GetViewport().GetMousePosition();
        var p = new Plane(Vector3.Up, 0).IntersectsRay(camera.ProjectRayOrigin(mouse), camera.ProjectRayNormal(mouse));
        var aim = p.HasValue ? new V(p.Value.X, p.Value.Z) - Duel.Position : Duel.Facing;
        if (auto && request == Skill.Cut)
        {
            float best = float.MaxValue;
            foreach (var t in Duel.Targets)
            {
                var to = t.Position - Duel.Position;
                if (t.Health <= 0 || to.LengthSquared() >= best) continue;
                best = to.LengthSquared();
                aim = to;
            }
        }
        else if (move != V.Zero && request is Skill.None or Skill.Dodge) aim = move;
        fx.Tick(Duel.Frame + 1);
        var previous = Duel.Position;
        Duel.Step(new(move, aim, request, walk));
        request = Skill.None;
        Sync(move != V.Zero && V.DistanceSquared(previous, Duel.Position) > .000001f, walk);
    }

    private void OnCue(Effect cue)
    {
        fx.Play(cue);
        if (cue.Kind == Cue.Cut)
        {
            int stage = Mathf.Clamp(Duel.Chain, 1, 4);
            string clip = $"Slash{stage}";
            int frames = Duel.CutFrames;
            // Allow full follow-through recovery when player stops tapping, while keeping combo cadence snappy.
            actionUntil = Duel.Frame + frames + (stage == 4 ? 10 : 6);
            float clipLen = Actor.Motion.HasAnimation(clip) ? (float)Actor.Motion.GetAnimation(clip).Length : 0.6f;
            float speed = Mathf.Clamp(clipLen / (frames / 60f) * 0.72f, 1.15f, 2.35f);
            Actor.Trigger(clip, restart: true, speed: speed);
        }
        else if (cue.Kind is Cue.Frost or Cue.Ring or Cue.Dash)
        {
            string clip = cue.Kind == Cue.Dash ? "Slash3" : cue.Kind == Cue.Frost ? "Slash2" : "Slash4";
            actionUntil = Duel.Frame + 22;
            Actor.Trigger(clip, restart: true, speed: 1.55f);
        }
        else if (cue.Kind == Cue.Dodge)
        {
            actionUntil = Duel.Frame + 23;
            Actor.Trigger("Dodge", restart: true, speed: 1.85f);
        }
        else if (cue.Kind == Cue.Guard)
        {
            actionUntil = 0;
            Actor.Trigger("Guard", restart: false, speed: 1f);
        }
    }

    private void Sync(bool moving, bool walk, bool snapFacing = false)
    {
        var pos = Duel.Position;
        Actor.Model.Position = new(pos.X, 0, pos.Y);

        // Smooth visual rotation + run turning bank (~8.5 deg cap) without delaying Duel.Facing.
        float targetYaw = Mathf.Atan2(Duel.Facing.X, Duel.Facing.Y);
        if (snapFacing)
        {
            visualYaw = targetYaw;
            visualBank = 0f;
        }
        else
        {
            float turnDiff = Mathf.AngleDifference(visualYaw, targetYaw);
            visualYaw = Mathf.LerpAngle(visualYaw, targetYaw, Duel.Frame < actionUntil ? 0.42f : 0.26f);
            float targetBank = moving && !walk && Duel.Frame >= actionUntil
                ? Mathf.Clamp(-turnDiff * 0.40f * Actor.MoveBlend, -0.145f, 0.145f)
                : 0f;
            visualBank = Mathf.Lerp(visualBank, targetBank, 0.20f);
        }
        Actor.Model.Rotation = new(0, visualYaw, visualBank);

        if (Duel.Guarding) Actor.Trigger("Guard");
        else if (Duel.Frame >= actionUntil) Actor.UpdateLocomotion(moving, walk);

        var focus = Actor.Model.Position * .74f + Vector3.Up * .46f;
        camera.Position = focus + new Vector3(0, 11.6f, 8.9f) * zoom;
        camera.LookAt(focus);
        for (int i = 0; i < beacons.Length; i++)
        {
            var t = Duel.Targets[i];
            var n = beacons[i];
            n.Position = new(t.Position.X, 0, t.Position.Y);
            n.Visible = t.Health > 0;
            n.Rotation = new(0, Duel.Frame * .009f, 0);
        }
        if (Finished)
        {
            fx.Clear();
            Actor.SetPaused(true);
        }
        hud.QueueRedraw();
    }
}
