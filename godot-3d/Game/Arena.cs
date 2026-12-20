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
        private readonly MeshInstance3D detail;
        private readonly MeshInstance3D field;
        public readonly AnimationPlayer Motion;
        public readonly AnimationTree Tree;
        public readonly AnimationNodeStateMachinePlayback Playback;
        public readonly SpringBoneSimulator3D? Spring;
        public readonly RedwingTrail? Trail;
        public readonly Parasol? Canopy;
        public readonly ImpactPose Response = new();
        private readonly ShaderMaterial contactLight = new() { Shader=GD.Load<Shader>("res://Effects/ContactLight.gdshader") };
        private bool glowing;
        public void Glow(float energy,bool blocked)
        {
            bool lit=energy>.005f;
            if (lit!=glowing) contactLight.SetShaderParameter("pulse",lit ? energy : 0f);
            glowing=lit;
            if (!lit) return;
            contactLight.SetShaderParameter("pulse",energy);
            contactLight.SetShaderParameter("tint",blocked ? new Color("70dcff") : new Color("ff6952"));
        }
        private EchoRig? echoes;
        public void Echo(Node3D parent, Duel d, bool behind, Color accent)
        {
            if (Spring?.GetParent() is not Skeleton3D skeleton) return;
            echoes ??= new EchoRig(parent, skeleton, field, accent);
            echoes.Update(d, behind);
        }
        public void HideEchoes() => echoes?.Clear();

        private string state = "Locomotion";
        private string locoLabel = "Idle";
        private readonly bool movingCuts;
        private float speedBlend;
        private float strideWeight;
        private string actionNode = "";
        private ContactBeat beat;
        private float authoredSpeed=1, contactRate=1;
        public void Strike(int tick,Skill skill,bool hard) => beat.Strike(tick,skill,hard);

        public void ApplyContact(int tick)
        {
            if (actionNode=="") return;
            float scale=beat.Rate(tick);
            if (scale==contactRate) return;
            contactRate=scale;
            Tree.Set($"parameters/state_machine/{actionNode}/rate/scale",authoredSpeed*scale);
        }

        public string ActiveClip => state == "Locomotion" ? locoLabel : state;

        public Fighter(Hero hero)
        {
            Model = GD.Load<PackedScene>($"res://Assets/{hero}Battle.glb").Instantiate<Node3D>();
            // Siblings share a skin, animation tree and textures. Switch only at the menu boundary.
            detail = (MeshInstance3D)Model.FindChild($"{hero}Battle", true, false);
            field = (MeshInstance3D)Model.FindChild($"{hero}Field", true, false);
            field.MaterialOverlay=detail.MaterialOverlay=contactLight;
            contactLight.SetShaderParameter("edge",hero switch {
                Hero.CenJi=>new Color("adcfff"), Hero.Redwing=>new Color("df98d5"), _=>new Color("ffcccf") });
            ShowDetail(true);
            var configured = new HashSet<StandardMaterial3D>();
            var filtered = new Dictionary<Texture2D, Texture2D>();
            foreach (var node in Model.FindChildren("*", "MeshInstance3D", true, false))
            {
                var mesh = ((MeshInstance3D)node).Mesh;
                for (int i = 0; i < mesh.GetSurfaceCount(); i++)
                {
                    if (mesh.SurfaceGetMaterial(i) is not StandardMaterial3D mat || !configured.Add(mat)) continue;
                    // Keep the baked creases. The directional lights provide highlights.
                    mat.VertexColorUseAsAlbedo = true;
                    mat.MetallicSpecular = mat.Metallic > .25f ? .38f : .15f;
                    bool face = CelSurface.Zone(hero,mat.ResourceName)==CelZone.Face;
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

            var illustrator=new Illustrator(hero);
            illustrator.Dress(detail);
            illustrator.Dress(field);
            Motion = (AnimationPlayer)Model.FindChildren("*", "AnimationPlayer", true, false)[0];
            foreach (string name in LoopClips)
            {
                if (Motion.HasAnimation(name))
                    Motion.GetAnimation(name).LoopMode = Animation.LoopModeEnum.Linear;
            }

            movingCuts = true;
            Tree = BuildAnimationTree(Motion, movingCuts);
            Model.AddChild(Tree);
            Tree.AnimPlayer = Tree.GetPathTo(Motion);
            Tree.Active = true;
            Playback = (AnimationNodeStateMachinePlayback)Tree.Get("parameters/state_machine/playback");

            var skeletons = Model.FindChildren("*", "Skeleton3D", true, false);
            if (skeletons.Count > 0 && skeletons[0] is Skeleton3D skeleton)
            {
                skeleton.AddChild(Response);
                Spring = AttachSpringPhysics(skeleton, hero);
                if (hero == Hero.Redwing) Trail = new RedwingTrail(skeleton);
                if (hero == Hero.CenJi) Canopy = new Parasol(skeleton);
            }
        }

        private static AnimationNodeBlendSpace1D Locomotion()
        {
            // 1D BlendSpace for silky Idle <-> Walk <-> Run velocity blending with cycle sync.
            var locomotion = new AnimationNodeBlendSpace1D
            {
                MinSpace = 0f,
                MaxSpace = 1f,
                BlendMode = AnimationNodeBlendSpace1D.BlendModeEnum.Interpolated,
                SyncMode = AnimationNodeBlendSpace1D.SyncModeEnum.CyclicMutable,
            };
            locomotion.AddBlendPoint(new AnimationNodeAnimation { Animation = "Idle" }, 0f, -1, "Idle");
            locomotion.AddBlendPoint(new AnimationNodeAnimation { Animation = "Walk" }, 0.35f, -1, "Walk");
            locomotion.AddBlendPoint(new AnimationNodeAnimation { Animation = "Run" }, 1f, -1, "Run");

            return locomotion;
        }

        private static AnimationTree BuildAnimationTree(AnimationPlayer player, bool movingCuts)
        {
            var sm = new AnimationNodeStateMachine();
            sm.AddNode("Locomotion", Locomotion());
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
                // Two ticks leave the opening sweep visible at the start of the cut.
                bool cut = movingCuts && clip.StartsWith("Slash", System.StringComparison.Ordinal);
                sm.AddTransition("Locomotion", clip, Xfade(cut ? 2f / Duel.Hz : 0.06f));
                sm.AddTransition(clip, "Locomotion", Xfade(cut ? 5f / Duel.Hz : 0.19f));
                foreach (string other in actions)
                {
                    if (other == clip) continue;
                    bool toCut = movingCuts && other.StartsWith("Slash", System.StringComparison.Ordinal);
                    sm.AddTransition(clip, other, Xfade(toCut ? 2f / Duel.Hz : 0.07f));
                }
            }

            var root = new AnimationNodeBlendTree();
            root.AddNode("state_machine", sm);
            root.AddNode("time_scale", new AnimationNodeTimeScale());
            string output = "state_machine";
            if (movingCuts)
            {
                // Keep one independent gait clock running through all four cuts.
                // Derive paths from the imported tracks, including the skeleton prefix.
                var legs = new AnimationNodeBlend2 { FilterEnabled = true, Sync = true };
                var run = player.GetAnimation("Run");
                for (int i = 0; i < run.GetTrackCount(); i++)
                {
                    var path = run.TrackGetPath(i);
                    if (path.GetSubNameCount() == 0) continue;
                    string bone = path.GetSubName(0).ToString();
                    if (bone is "Hips" or "ThighR" or "ThighL" or "ShinR" or "ShinL" or
                        "FootR" or "FootL" or "ToeR" or "ToeL" or "SkirtF" or "SkirtB" or "SkirtL" or "SkirtR")
                        legs.SetFilterPath(path, true);
                }
                root.AddNode("stride", Locomotion());
                root.AddNode("legs", legs);
                root.ConnectNode("legs", 0, output);
                root.ConnectNode("legs", 1, "stride");
                output = "legs";
            }
            root.ConnectNode("time_scale", 0, output);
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

        public void ShowDetail(bool choosing)
        {
            detail.Visible = choosing;
            field.Visible = !choosing;
        }

#if DEBUG
        public bool CorrectMesh(bool choosing) =>
            detail.IsVisibleInTree() == choosing && field.IsVisibleInTree() != choosing;
#endif

        public void SetPaused(bool paused)
        {
            Tree.Set("parameters/time_scale/scale", paused ? 0f : 1f);
        }

        public void ResetToIdle()
        {
            Response.Drive(0,Vector3.Zero,0);
            Glow(0,false);
            state = "Locomotion";
            locoLabel = "Idle";
            speedBlend = strideWeight = 0f;
            if (movingCuts)
            {
                Tree.Set("parameters/stride/blend_position", 0f);
                Tree.Set("parameters/legs/blend_amount", 0f);
            }
            actionNode = "";
            beat=default;
            Tree.Set("parameters/time_scale/scale", 1f);
            Tree.Set("parameters/state_machine/Locomotion/blend_position", 0f);
            Playback.Start("Locomotion", true);
            Spring?.Reset();
            Trail?.SetTick(-1, 0);
            Canopy?.Reset();
        }

        public void UpdateMotion(bool moving, bool walk, bool action, bool normalCut)
        {
            if (action && !movingCuts) return;
            float target = !moving ? 0f : walk ? 0.35f : 1f;
            locoLabel = !moving ? "Idle" : walk ? "Walk" : "Run";
            // Responsive yet smooth speed damping so Idle <-> Walk <-> Run blends seamlessly.
            speedBlend = Mathf.MoveToward(speedBlend, target, target > speedBlend ? 0.16f : 0.12f);
            Tree.Set("parameters/state_machine/Locomotion/blend_position", speedBlend);
            if (movingCuts)
            {
                bool stride = moving && (!action || normalCut);
                strideWeight = Mathf.MoveToward(strideWeight, stride ? 1f : 0f, 1f / 3);
                Tree.Set("parameters/stride/blend_position", speedBlend);
                Tree.Set("parameters/legs/blend_amount", strideWeight);
            }
            if (action) return;
            if (state != "Locomotion")
            {
                state = "Locomotion";
                actionNode = "";
                Playback.Travel("Locomotion");
            }
        }

        public void Trigger(string clip, bool restart = false, float speed = 1f,Skill source=Skill.None)
        {
            if (!Motion.HasAnimation(clip)) return;
            if (state == clip && !restart) return;
            actionNode = restart && clip != "Guard" && actionNode == clip ? clip + "Repeat" : clip;
            state = clip;
            beat.Begin(source);
            contactRate=1;
            authoredSpeed=speed;
            Tree.Set($"parameters/state_machine/{actionNode}/rate/scale", speed);
            Playback.Travel(actionNode);
        }

        public float MoveBlend => speedBlend;
        public float StrideWeight => strideWeight;
    }

    public static StandardMaterial3D Paint(Color c, float glow = 0) => new()
    {
        AlbedoColor = c, Roughness = .52f, EmissionEnabled = glow > 0, Emission = c, EmissionEnergyMultiplier = glow
    };

    private readonly Camera3D camera = new() { Current = true, Near=.18f, Far = 110 };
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
    private readonly ScarletStage scarlet = new();
    private readonly WatchStage watch = new();
    private readonly CombatVfx magic = new();
    private readonly Resonance sound = new();
    private readonly Court court = new();
    private readonly Node3D field = new();
    private readonly Hud hud = new();
    private readonly Fighter[] cast = new Fighter[System.Enum.GetValues<Hero>().Length];
    private readonly Node3D[] beacons = new Node3D[6];
    private Fighter Actor => cast[(int)Duel.Character];
    private Skill request;
    private int actionUntil;
    private bool redwingCut;
    private float cutYaw;
    private float zoom = 1f;
    private float visualYaw, visualBank;
    private bool dragging, waitRelease;
    private int lockEnd, finale, specialAt;
    private int sceneIndex;
    private bool resumeBoss;
    internal bool BossUnlocked { get; private set; }
    internal bool CheckpointPlan => resumeBoss;
    private float shake;
    private Vector3 focusPoint;
    private float cameraDistance;
    private Crest inscription;
    private bool normalCut, focusLock = true;
    private Cue special;
    internal bool Planning { get; private set; }
    internal bool Drafting => Planning || Duel.AwaitingChoice;
    internal int Highlight { get; private set; }
    internal bool Muted => sound.Muted;
    internal bool FocusLock => focusLock;
    internal bool Detailed { get; private set; }
    internal int Finale => finale;
    internal Vector2 Screen(V at, float height = 0) => camera.UnprojectPosition(new(at.X, height, at.Y));
    internal int IntroAge { get; private set; }
    internal Duel Duel { get; private set; } = new(true);
    internal bool Choosing { get; private set; } = true;
    internal bool Paused { get; private set; }
    internal bool Finished => Duel.Health == 0 || Duel.Won;
    internal string CurrentClip => Actor.ActiveClip;
#if DEBUG
    internal bool CorrectMesh => Actor.CorrectMesh(Choosing || Duel.Challenge);
    internal float PreviewYaw => Actor.Model.Rotation.Y;
    internal AnimationNodeStateMachinePlayback MotionPlayback => Actor.Playback;
    internal float MovingCutWeight => Actor.StrideWeight;
    internal bool BladeLightVisible => Actor.Trail?.Visible == true;
    internal string ScarletClip => scarlet.Clip;
    internal bool MusicPlaying => sound.Playing;
    internal int MusicIndex => sound.Act;
#endif
    internal Vector2 TargetLabel(int i) => camera.UnprojectPosition(
        beacons[i].Position + Vector3.Up * (Duel.Targets[i].Boss ? 2.47f : 1.33f));

    public override void _Ready()
    {
        AddChild(court);
        AddChild(camera);
        AddChild(fill);
        AddChild(fx);
        AddChild(field);
        AddChild(scarlet);
        AddChild(watch);
        AddChild(magic);
        AddChild(sound);
        LoadPreferences();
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
        foreach(var flag in OS.GetCmdlineUserArgs())
            if (flag.StartsWith("--glass=")) CallDeferred(nameof(GlassPlate),flag.Substring(8));
        if (System.Array.IndexOf(OS.GetCmdlineUserArgs(), "--verify-court") >= 0)
            AddChild(new CourtCheck());
        if (System.Array.IndexOf(OS.GetCmdlineUserArgs(), "--verify-scarlet") >= 0)
            AddChild(new ScarletCheck());
#endif
    }

    private void Choose(Hero hero)
    {
        resumeBoss=false;
        Planning = false;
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

    private void Plan(bool checkpoint=false)
    {
        resumeBoss=checkpoint;
        Choosing = dragging = false;
        Planning = true;
        Highlight = (int)inscription;
        Reset(Duel.Character, true);
        camera.Attributes = portraitLens;
        camera.Fov = 30;
        camera.Position = new(-1.37f, 1.54f, 3.93f);
        camera.LookAt(new(-1.37f, 1.23f, -2.45f));
        Actor.Model.Visible = false;
        scarlet.Preview();
        sound.Menu();
    }

    private void Pick(int index)
    {
        if (index is < 0 or > 2) return;
        if (Planning)
        {
            inscription = (Crest)index;
            Begin(true,resumeBoss);
        }
        else if (Duel.ChooseRelic(index))
        {
            CancelPointer();
            Actor.SetPaused(false);
            scarlet.Pause(false);
            request=Skill.None;
            waitRelease=Input.IsMouseButtonPressed(MouseButton.Left);
            Sync(false,false);
        }
        else if (Duel.ChooseBoon((Boon)(index + 1)))
        {
            Actor.SetPaused(false);
            scarlet.Pause(false);
            request = Skill.None;
            waitRelease = Input.IsMouseButtonPressed(MouseButton.Left);
            sceneIndex=2;
            court.SetAct(2);
            sound.Scene(2);
            Sync(false, false, true);
        }
    }

    private void RedrawRelics()
    {
        if (!Duel.Redraw()) return;
        Highlight=0;
        sound.Menu();
    }

    private void Begin(bool challenge,bool checkpoint=false)
    {
        Planning = Choosing = dragging = false;
        Reset(Duel.Character, challenge, checkpoint);
        camera.Attributes = null;
        camera.Fov = 38;
        Sync(false, false, snapFacing: true);
    }

    private void Reset(Hero hero, bool challenge = false,bool checkpoint=false)
    {
        CancelPointer();
        Duel.Emitted -= OnCue;
        // Enter retries the same build. A fresh crest chosen from the
        // planning screen starts a new reward draw even at the checkpoint.
        var retained=Duel.Character==hero && Duel.Inscription==inscription ? Duel.Equipped : Relic.None;
        int seed=debugDriver ? 0 : System.Random.Shared.Next();
        Duel = !challenge ? new Duel(true,hero) : Planning ? Duel.Scarlet(hero,inscription) :
            checkpoint ? Duel.Checkpoint(hero,inscription,retained,seed) : Duel.Campaign(hero,inscription,seed);
        Duel.Emitted += OnCue;
        request = Skill.None;
        actionUntil = lockEnd = finale = IntroAge = 0;
        specialAt = -100;
        ClearReactions();
        redwingCut = normalCut = false;
        Paused = false;
        visualYaw = Mathf.Atan2(Duel.Facing.X, Duel.Facing.Y);
        visualBank = 0f;
        waitRelease = Input.IsMouseButtonPressed(MouseButton.Left);
        fill.Visible = Choosing;
        field.Visible = !Choosing && !challenge;
        fx.Clear();
        watch.Reset();
        scarlet.Reset(challenge && !Duel.InWaves);
        magic.Reset(challenge && !Planning);
        sceneIndex=challenge && !Planning ? Duel.InWaves ? 3 : 1 : 0;
        court.SetAct(Planning ? 1 : sceneIndex);
        sound.Scene(sceneIndex);
        hud.Reset();
        fx.Accent = hero switch
        {
            Hero.CenJi => new("69e3ff"),
            Hero.Redwing => new("ff729e"),
            _ => new("f2a8ff"),
        };
        foreach (var f in cast)
        {
            f.HideEchoes();
            bool active = f == Actor;
            f.Model.Visible = active;
            f.Tree.Active = active;
        }
        Actor.ShowDetail(Choosing || challenge);
        Actor.Model.Position = Vector3.Zero;
        Actor.ResetToIdle();
        hud.QueueRedraw();
    }

    public override void _Notification(int what)
    {
        if (what != NotificationApplicationFocusOut || !IsNodeReady()) return;
        dragging = false;
#if DEBUG
        if (System.Array.Exists(OS.GetCmdlineUserArgs(), arg => arg.StartsWith("--glass="))) return;
        // Scripted input and movie capture run unattended. Live play still
        // pauses as soon as the player switches out of the window.
        if (System.Array.Exists(OS.GetCmdlineUserArgs(), arg => arg is "--verify-scarlet" or "--verify-court")) return;
#endif
        if (!Choosing && !Drafting && !Finished) Pause(true);
    }

    private void Pause(bool paused)
    {
        CancelPointer();
        Paused = paused;
        request = Skill.None;
        Actor.SetPaused(paused);
        scarlet.Pause(paused);
        sound.Pause(paused);
        magic.Frozen=paused;
        hud.QueueRedraw();
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (SystemKey(e)) return;
        if (e is InputEventKey { Pressed: true, Echo: false, Keycode: Key.M })
        {
            sound.Toggle();
            hud.QueueRedraw();
            return;
        }
        if (Drafting)
        {
            if (e is InputEventKey { Pressed: true, Echo: false } select)
            {
                switch (select.Keycode)
                {
                    case Key.Tab: Choose(Duel.Character); break;
                    case Key.Escape when Planning: Choose(Duel.Character); break;
                    case Key.P when Planning && BossUnlocked: resumeBoss=!resumeBoss; sound.Menu(); break;
                    case Key.V when Duel.AwaitingRelic: RedrawRelics(); break;
                    case Key.Key1: Pick(0); break;
                    case Key.Key2: Pick(1); break;
                    case Key.Key3: Pick(2); break;
                    case Key.Left: case Key.A: case Key.Up: Highlight = (Highlight + 2) % 3; break;
                    case Key.Right: case Key.D: case Key.Down: Highlight = (Highlight + 1) % 3; break;
                    // A late dodge input must not accept a mid-fight reward.
                    case Key.Enter: case Key.Space when Planning: Pick(Highlight); break;
                }
            }
            else if (e is InputEventMouseMotion hover)
            {
                int index = hud.DraftHit(hover.Position);
                if (index >= 0) Highlight = index;
            }
            else if (e is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true } selectCard)
            {
                if (Duel.AwaitingRelic && Hud.RedrawBox.HasPoint(selectCard.Position)) RedrawRelics();
                else Pick(hud.DraftHit(selectCard.Position));
            }
            hud.QueueRedraw();
            return;
        }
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
                        Plan();
                        break;
                    case Key.T: Begin(false); break;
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
                    case 3: Plan(); break;
                    case 4: Begin(false); break;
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
            if (k.Keycode == Key.Enter) { Begin(Duel.Challenge,Duel.Challenge && !Duel.InWaves); return; }
            if (k.Keycode == Key.B && Duel.Challenge && (Paused || Finished)) { Plan(!Duel.InWaves); return; }
            if (k.Keycode == Key.L && Duel.Challenge) { focusLock = !focusLock; hud.QueueRedraw(); return; }
            if (k.Keycode == Key.H && Duel.Challenge) { Detailed=!Detailed; hud.QueueRedraw(); return; }
            if (k.Keycode == Key.Escape && !Finished) { Pause(!Paused); return; }
            if (Paused || Finished) return;
            var next = k.Keycode switch
            {
                Key.Q => Skill.Dash, Key.Ctrl => Skill.Guard,
                Key.W when CursorDrive => Skill.Frost, Key.F when !CursorDrive => Skill.Frost,
                Key.R => Skill.Egret, Key.Space => Skill.Dodge, Key.J => Skill.Cut, _ => Skill.None
            };
            if (next != Skill.None && (request == Skill.None || next != Skill.Cut)) request = next;
        }
        if (!Paused && !Finished && e is InputEventMouseButton { Pressed: true } wheel)
        {
            int step = wheel.ButtonIndex switch { MouseButton.WheelUp => -1, MouseButton.WheelDown => 1, _ => 0 };
            zoom = Mathf.Clamp(zoom + .1f * step, .65f, 1.25f);
        }
        if (e is InputEventMouseButton { ButtonIndex:MouseButton.Right } guard)
        {
            mouseBrace=guard.Pressed && !Paused && !Finished && !Duel.Passing;
            if (mouseBrace) { request=Skill.Guard; clickToWalk=false; pursuit=null; }
        }
        if (e is InputEventMouseButton { ButtonIndex:MouseButton.Left } b)
        {
            if (!b.Pressed) { waitRelease=false; pointerDown=false; }
            else if (!Paused && !Finished && !waitRelease && !Duel.Passing) LeftPress(b.Position);
        }
    }

    public override void _PhysicsProcess(double delta)
    {
        if (toastTicks>0) {toastTicks--;hud.QueueRedraw();}
        if (Choosing || Paused) return;
        if (Planning) { scarlet.Preview(); return; }
        if (Duel.AwaitingChoice) return;
        if (Finished)
        {
            if (Duel.Challenge && finale < 110)
            {
                finale++;
                if (!Duel.InWaves) scarlet.Finish(Duel, finale);
                magic.Present(Duel, fx.Accent, finale);
                hud.QueueRedraw();
            }
            return;
        }
        IntroAge++;
        int Down(Key key) => Input.IsPhysicalKeyPressed(key) ? 1 : 0;
        V move=new(Down(Key.Right)-Down(Key.Left),Down(Key.Down)-Down(Key.Up));
        if (!CursorDrive) move+=new V(Down(Key.D)-Down(Key.A),Down(Key.S)-Down(Key.W));
        bool walk = Input.IsKeyPressed(Key.Shift);
        bool auto = Input.IsPhysicalKeyPressed(Key.J);
        bool left=Input.IsMouseButtonPressed(MouseButton.Left);
        if (!left) {waitRelease=false;pointerDown=false;}
        if (request==Skill.None && (auto || (!CursorDrive && !waitRelease && left)))
            request = Skill.Cut;

        var mouse = GetViewport().GetMousePosition();
        var p = new Plane(Vector3.Up, 0).IntersectsRay(camera.ProjectRayOrigin(mouse), camera.ProjectRayNormal(mouse));
        var aim = p.HasValue ? new V(p.Value.X, p.Value.Z) - Duel.Position : Duel.Facing;
        if (CursorDrive) DrivePointer(ref move,ref aim,auto);
        if (mouseBrace && focusLock && Duel.Challenge && request!=Skill.Dodge)
            aim=Duel.LockAim(Skill.Guard);
        else if (pursuit is { Health:>0 } && CursorDrive && request is Skill.Cut or Skill.Dash or Skill.Frost)
            aim=pursuit.Position-Duel.Position;
        else if (Duel.Challenge && (auto || focusLock) && request is not (Skill.None or Skill.Dodge))
            aim = Duel.LockAim(request);
        else if (auto && request == Skill.Cut)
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
        else if (Duel.Challenge && focusLock && (request==Skill.None || !CursorDrive && request==Skill.Dodge))
            aim = Duel.LockAim(request);
        fx.Tick(Duel.Frame + 1);
        var previous = Duel.Position;
        int room=Duel.Wave;
        Duel.Step(new(move,aim,request,walk,mouseBrace));
        request = Skill.None;
        bool changed=Duel.Wave!=room;
        if (changed) {CancelPointer();EnterRoom();}
        Sync(!changed && !Duel.Passing && move != V.Zero && V.DistanceSquared(previous, Duel.Position) > .000001f, walk, changed);
    }

    private void OnCue(Effect cue)
    {
        if (Duel.Challenge)
        {
            sound.Play(cue,Duel.Character,Duel.Frame);
            magic.Add(cue, Duel);
            hud.Notify(cue);
            Feedback(cue);
        }
        else
        {
            fx.Play(cue);
            if (cue.Kind is Cue.Cut or Cue.Frost or Cue.Ring or Cue.Dash or Cue.Dodge or Cue.Guard or Cue.Return or Cue.Counter)
                sound.Play(cue,Duel.Character,Duel.Frame);
        }
        if (cue.Kind == Cue.Cut)
        {
            int stage = Mathf.Clamp(Duel.Chain, 1, 4);
            string clip = $"Slash{stage}";
            int frames = Duel.CutFrames;
            redwingCut = Duel.Character == Hero.Redwing;
            normalCut = true;
            cutYaw = Mathf.Atan2(Duel.Facing.X, Duel.Facing.Y);
            float clipLen = (float)Actor.Motion.GetAnimation(clip).Length;
            // Redwing's last key is the next cut's first key. Reach it before
            // the next legal input, including the longer 4 -> 1 sheathing cut.
            float fullRate = clipLen * Duel.Hz / frames;
            actionUntil = Duel.Frame + frames + (redwingCut || Duel.Challenge ? 0 : stage == 4 ? 10 : 6);
            float speed = redwingCut || Duel.Challenge ? fullRate : Mathf.Clamp(fullRate * .72f, 1.15f, 2.35f);
            Actor.Trigger(clip, restart: true, speed: speed,source:Skill.Cut);
        }
        else if (cue.Kind is Cue.Frost or Cue.Ring or Cue.Dash or Cue.Perfect)
        {
            if (cue.Kind == Cue.Ring && cue.Value > 0) return;
            normalCut = redwingCut = false;
            special = cue.Kind;
            specialAt = Duel.Frame;
            string clip = cue.Kind switch { Cue.Dash => "Slash3", Cue.Frost => "Slash2", Cue.Perfect => "Slash1", _ => "Slash4" };
            int span = cue.Kind switch { Cue.Dash => 15, Cue.Ring => 35, Cue.Perfect => 14, _ => 22 };
            actionUntil = Duel.Frame + span;
            lockEnd = Duel.Frame + Mathf.Min(14, span);
            cutYaw = Mathf.Atan2(Duel.Facing.X, Duel.Facing.Y);
            var source=cue.Kind switch {Cue.Perfect=>Skill.Guard,Cue.Dash=>Skill.Dash,
                Cue.Frost=>Skill.Frost,_=>Skill.Egret};
            Actor.Trigger(clip, restart: true, speed: (float)Actor.Motion.GetAnimation(clip).Length * Duel.Hz / span,source:source);
        }
        else if (cue.Kind == Cue.Dodge)
        {
            normalCut = redwingCut = false;
            specialAt = -100;
            lockEnd = 0;
            actionUntil = Duel.Frame + 23;
            Actor.Trigger("Dodge", restart: true, speed: 1.85f);
        }
        else if (cue.Kind == Cue.Guard)
        {
            normalCut = redwingCut = false;
            specialAt = -100;
            lockEnd = 0;
            actionUntil = 0;
            Actor.Trigger("Guard", restart: false, speed: 1f);
        }
    }

    private void Sync(bool moving, bool walk, bool snapFacing = false)
    {
        var pos = Duel.Position;
        Actor.Model.Position = new(pos.X, 0, pos.Y);

        // Smooth visual rotation + run turning bank (~8.5 deg cap) without delaying Duel.Facing.
        // Movement can change Facing after the hit. Keep the visible arc on
        // the already emitted fan until another action takes over.
        bool cutting = normalCut && Duel.Frame < actionUntil;
        float targetYaw = cutting || Duel.Frame < lockEnd ? cutYaw : Mathf.Atan2(Duel.Facing.X, Duel.Facing.Y);
        if (snapFacing)
        {
            visualYaw = targetYaw;
            visualBank = 0f;
        }
        else
        {
            float turnDiff = Mathf.AngleDifference(visualYaw, targetYaw);
            visualYaw = Mathf.LerpAngle(visualYaw, targetYaw, cutting ? .63f : Duel.Frame < actionUntil ? .42f : .26f);
            float targetBank = moving && !walk && Duel.Frame >= actionUntil
                ? Mathf.Clamp(-turnDiff * 0.40f * Actor.MoveBlend, -0.145f, 0.145f)
                : 0f;
            visualBank = Mathf.Lerp(visualBank, targetBank, 0.20f);
        }
        Actor.Model.Rotation = new(0, visualYaw, visualBank);

        if (Duel.Guarding) Actor.Trigger("Guard");
        Actor.UpdateMotion(moving, walk, Duel.Guarding || Duel.Frame < actionUntil, cutting);
        Actor.Canopy?.Tick(Duel.Guarding && !Finished);

        Actor.Trail?.SetTick(redwingCut && cutting && !Finished ? Duel.CutFrames + Duel.Frame - actionUntil : -1, Duel.Chain);
        if (Duel.Challenge)
        {
            SyncChallenge(snapFacing);
            hud.QueueRedraw();
            return;
        }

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
