using Astral.Core;

namespace Astral;

// Visual only. Slow the striking take, never the physics clock, input, legs,
// dodge, enemies or missile travel. Repay the time within that same take.
internal struct ContactBeat
{
    private int began, hold;
    private Skill source;
    public void Begin(Skill next)
    {
        source=next;
        hold=0;
    }
    public void Strike(int frame, Skill hit, bool finisher)
    {
        if (source==Skill.None || hit!=source || hold>0 && frame-began<10) return;
        began=frame;
        hold=finisher ? 3 : 2;
    }
    public readonly float Rate(int frame)
    {
        int age=frame-began;
        if (age<0 || age>=hold*3) return 1;
        return age<hold ? .10f : 1.45f;
    }
}
