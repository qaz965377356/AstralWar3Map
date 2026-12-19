using Godot;

namespace Astral;

// SkeletonModifier3D runs after authored clips and is restored by Skeleton3D.
// Inputs are offsets on the current pose, so an interrupted attack cannot leave
// a stale twist on idle or invalidate the animation state machine.
internal partial class ImpactPose : SkeletonModifier3D
{
    private int spine, chest, neck, right, left;
    private float body, weapon;
    private Vector3 knock;
    private bool bound;

    public void Drive(float lean,Vector3 direction,float contact)
    {
        body=lean;
        weapon=contact;
        knock=direction;
    }

    public override void _ProcessModificationWithDelta(double delta)
    {
        if (Mathf.Abs(body)+Mathf.Abs(weapon)<.001f) return;
        var sk=GetSkeleton();
        if (sk==null) return;
        if (!bound)
        {
            spine=sk.FindBone("Spine");
            chest=sk.FindBone("Chest");
            neck=sk.FindBone("Neck");
            right=sk.FindBone("ShoulderR");
            left=sk.FindBone("ShoulderL");
            bound=true;
        }
        var local=sk.GlobalBasis.Orthonormalized().Inverse();
        var pivot=local*Vector3.Up.Cross(knock);
        var twist=local*Vector3.Up;
        void Turn(int index,Vector3 axis,float angle)
        {
            if (index<0 || Mathf.Abs(angle)<.0001f || axis.LengthSquared()<.01f) return;
            var pose=sk.GetBoneGlobalPose(index);
            pose.Basis=new Basis(axis.Normalized(),angle)*pose.Basis;
            sk.SetBoneGlobalPose(index,pose);
        }
        Turn(spine,pivot,body*.135f);
        Turn(chest,pivot,body*.19f);
        Turn(chest,twist,body*.097f+weapon*.067f);
        Turn(neck,pivot,-body*.13f);
        Turn(right,twist,weapon*.16f+body*.16f);
        Turn(left,twist,-body*.21f);
    }
}
