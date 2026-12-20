using Astral.Core;
using Godot;

namespace Astral;

public partial class Arena
{
    private Recoil hitBody,hitWeapon;
    private Vector3 attackDir,kick,followVelocity;
    private float cameraSpeed;
    private int blockedAt=-100,impulseAt=-100;
    internal int HurtTick { get; private set; }=-100;

    private void ClearReactions()
    {
        hitBody=hitWeapon=default;
        blockedAt=HurtTick=impulseAt=-100;
        shake=cameraSpeed=0;
        followVelocity=kick=Vector3.Zero;
    }

    private void EnterRoom()
    {
        ClearReactions();
        actionUntil=lockEnd=IntroAge=0;
        normalCut=redwingCut=false;
        specialAt=-100;
        Actor.ResetToIdle();
        Actor.HideEchoes();
        watch.Reset();
        scarlet.Reset(!Duel.InWaves);
        magic.Reset(true);
        hud.Reset();
        if (Duel.InWaves) return;
        BossUnlocked=true;
        sceneIndex=1;
        court.SetAct(1);
        sound.Scene(1);
    }

    private void Feedback(Effect e)
    {
        // Contact on one target never freezes other actors, the camera, inputs
        // or projectiles. Both impulses are weighted by the actual strike.
        var delta=e.To-e.From;
        var heading=new Vector3(delta.X,0,delta.Y).Normalized();
        void CameraKick(float magnitude)
        {
            if (Duel.Frame-impulseAt<6 && magnitude<=shake) return;
            impulseAt=Duel.Frame;
            shake=magnitude;
            var axis=heading.LengthSquared()<.01f ? Vector3.Back : heading;
            kick=(axis+Vector3.Up*.35f).Normalized();
        }
        switch(e.Kind)
        {
            case Cue.Hit:
                if (Duel.InWaves) watch.Hit(e,Duel.Frame);
                else scarlet.Hit(e,Duel.Frame);
                if (e.Source is Skill.Cut or Skill.Frost or Skill.Guard)
                    hitWeapon.Strike(Duel.Frame,delta,e.Radius>.6f ? .95f : .59f,11);
                if (e.Radius>.6f) CameraKick(e.Value>=155 ? .053f : .032f);
                if (e.Radius>.6f && (Duel.Character!=Hero.NineTail || e.Source==Skill.Guard))
                    Actor.Strike(Duel.Frame,e.Source,e.Source==Skill.Guard || e.Value>=170);
                break;
            case Cue.Block:
                blockedAt=Duel.Frame;
                attackDir=-heading;
                hitBody.Strike(Duel.Frame,-delta,.35f,11);
                break;
            case Cue.Hurt:
                if (blockedAt==Duel.Frame) break;
                attackDir=-heading;
                HurtTick=Duel.Frame;
                hitBody.Strike(Duel.Frame,-delta,Mathf.Clamp(.47f+e.Value*.025f,.61f,1.13f),e.Value>=14 ? 21 : 15);
                CameraKick(e.Value>=14 ? .10f : .055f);
                break;
            case Cue.Unseal: CameraKick(.048f); break;
            case Cue.Shatter: CameraKick(Duel.InWaves ? .043f : .104f); break;
            case Cue.Perfect: CameraKick(.087f); break;
            case Cue.Dive: case Cue.Crush: CameraKick(.066f); break;
            case Cue.Lance: CameraKick(.048f); break;
            case Cue.Cataclysm: CameraKick(.132f); break;
            case Cue.Victory: case Cue.Death: case Cue.Awake:
                shake=0;
                break;
        }
    }

    private void SyncChallenge(bool snap)
    {
        var p=Actor.Model.Position;
        var focus=Duel.Closest(Duel.Position);
        var target=focus?.Position ?? Duel.Position;
        var b=new Vector3(target.X,0,target.Y);
        float t=Duel.Frame-specialAt;
        if (t is >= 0 and < 35 && !normalCut)
        {
            float w=Mathf.Sin(Mathf.Pi*Mathf.Clamp(t/15f,0,1));
            if (special==Cue.Dash) Actor.Model.Rotation+=new Vector3(.22f*w,0,-.13f*w);
            if (special==Cue.Ring && Duel.Character!=Hero.CenJi)
            {
                float u=Mathf.SmoothStep(0,1,t/35f);
                float rise=Mathf.Sin(u*Mathf.Pi);
                Actor.Model.Position+=Vector3.Up*rise*(Duel.Character==Hero.NineTail ? .51f : .22f);
                Actor.Model.Rotation+=new Vector3(-.07f*rise,u*Mathf.Tau,.11f*rise);
            }
        }
        hitBody.Apply(Actor.Model,Duel.Frame,.086f,.114f,.78f);
        Actor.ApplyContact(Duel.Frame);
        Actor.Response.Drive(hitBody.Impulse(Duel.Frame),attackDir,hitWeapon.Impulse(Duel.Frame));
        Actor.Glow(hitBody.Flash(Duel.Frame),blockedAt>=HurtTick);

        // Frame the group independently of lock-on. Switching the nearest
        // enemy during a dash should never throw the camera across the arena.
        Vector3 lo=p,hi=p;
        foreach (var foe in Duel.Targets)
        {
            if (foe.Health<=0 && Duel.InWaves) continue;
            lo.X=Mathf.Min(lo.X,foe.Position.X); hi.X=Mathf.Max(hi.X,foe.Position.X);
            lo.Z=Mathf.Min(lo.Z,foe.Position.Y); hi.Z=Mathf.Max(hi.Z,foe.Position.Y);
        }
        var mid=(lo+hi)*.5f;
        var goal=p.Lerp(mid,Duel.InWaves ? .72f : .85f)+Vector3.Up*(Duel.InWaves ? .62f : .91f);
        float spread=Mathf.Max((hi.X-lo.X)*.69f,hi.Z-lo.Z);
        float distance=Mathf.Max(zoom*(Duel.InWaves ? .903f : .785f),.49f+spread*(Duel.InWaves ? .094f : .112f));
        float entry=1-Mathf.SmoothStep(2,90,IntroAge);
        distance+=entry*(Duel.InWaves ? .095f : .104f);
        // Leave an extra margin for the moving silhouette of the spirit.
        float reveal=1-Mathf.SmoothStep(49,89,t);
        if (special==Cue.Ring && t>=0 && reveal>0)
            distance+=Mathf.Max(0,(Duel.Character==Hero.CenJi ? 1.052f : .932f)-distance)*reveal;
        if (!Duel.InWaves && Duel.Move==Pattern.Spear)
            distance+=.16f*Mathf.SmoothStep(0,36,Duel.MoveTick)*Mathf.SmoothStep(0,45,Duel.MoveLength-Duel.MoveTick);
        if (snap)
        {
            followVelocity=Vector3.Zero;
            cameraSpeed=0;
            focusPoint=goal;
            cameraDistance=distance;
        }
        else
        {
            // Critically damped response at the fixed 60 Hz combat tick.
            followVelocity=.58f*followVelocity+(goal-focusPoint)*.065f;
            focusPoint+=followVelocity;
            cameraSpeed=.65f*cameraSpeed+(distance-cameraDistance)*(distance>cameraDistance ? .058f : .029f);
            cameraDistance+=cameraSpeed;
        }
        var age=Duel.Frame-impulseAt;
        var jitter=age>=14 ? Vector3.Zero : kick*(shake*Mathf.Sin((age+1)*.83f)*Mathf.Exp(-age*.236f));
        camera.Position=focusPoint+new Vector3(0,8.74f-entry*2.15f,10.88f+entry*1.42f)*cameraDistance+jitter;
        camera.LookAt(focusPoint+jitter*.83f);
        if (snap) camera.ResetPhysicsInterpolation();
        Vector2 overlap=camera.UnprojectPosition(p+Vector3.Up*.92f)-camera.UnprojectPosition(b+Vector3.Up*1.38f);
        bool obscured=focus!=null && overlap.LengthSquared()<154f*154f && p.Z<b.Z+.37f;
        Actor.Echo(this,Duel,obscured,fx.Accent);
        if (Duel.InWaves) watch.Sync(Duel);
        else scarlet.Sync(Duel);
        if (snap)
        {
            Actor.Model.ResetPhysicsInterpolation();
            watch.ResetPhysicsInterpolation();
            scarlet.ResetPhysicsInterpolation();
        }
        magic.Present(Duel,fx.Accent);
        if (Duel.AwaitingChoice || Finished)
        {
            Highlight=0;
            actionUntil=lockEnd=0;
            normalCut=redwingCut=false;
            specialAt=-100;
            Actor.Trail?.SetTick(-1,0);
            Actor.HideEchoes();
            Actor.ResetToIdle();
            Actor.SetPaused(Duel.AwaitingChoice);
            scarlet.Pause(Duel.AwaitingChoice);
            if (Duel.AwaitingChoice)
            {
                CancelPointer();
                magic.Reset(true);
            }
            if (Duel.Health==0) Actor.SetPaused(true);
        }
    }
}
