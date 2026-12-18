using Astral.Core;
using Godot;

namespace Astral;

public partial class Hud : Control
{
    public Arena Arena { get; set; } = null!;
    private static readonly Color Gold = new("efcc8f"), White = new("fff5dd"), Muted = new("b7c9d4");
    private static readonly Color Ink = new("101c2bf2");
    private readonly Font body = new SystemFont { FontNames = ["Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC"] };
    private readonly Font title = new SystemFont { FontNames = ["KaiTi", "STKaiti", "Songti SC", "SimSun"] };
    private readonly Font latin = new SystemFont { FontNames = ["Georgia", "Times New Roman"] };
    private readonly GradientTexture2D shade = new()
    {
        Width = 512,
        Height = 1,
        Gradient = new Gradient
        {
            Colors = [new("07101ffb"), new("0b192af2"), new("10233595"), new("14223600")],
            Offsets = [0, .43f, .73f, 1]
        }
    };
    private static readonly string[] Names = ["岑霁", "赤蝶刀使", "九尾狐仙"];
    private static readonly string[] Style = ["朱伞   ·   中距横扫", "长刀   ·   近身连斩", "灵袖   ·   仙狐游斗"];
    private static readonly string[][] Skills =
    [
        ["折枝", "掠雪", "听雪", "留冬", "千羽归霁"],
        ["连斩", "瞬切", "架刀", "引蝶", "绯蝶乱舞"],
        ["拂袖", "狐影", "灵幕", "樱岚", "九尾倾华"]
    ];
    private static readonly string[] Keys = ["左键", "Q", "E", "F", "R", "空格"];
    private static readonly Skill[] Codes = [Skill.Cut, Skill.Dash, Skill.Guard, Skill.Frost, Skill.Egret, Skill.Dodge];
    // Three stacked 96px hero cards + Enter Court button cleanly aligned within 1440x810.
    private static readonly Rect2[] Buttons =
    [
        new(108, 286, 414, 96),
        new(108, 394, 414, 96),
        new(108, 502, 414, 96),
        new(108, 622, 414, 64)
    ];
    private readonly Texture2D[] icons = new Texture2D[3];
    private int hover = -1;

    public override void _Ready()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Ignore;
        for (int i = 0; i < icons.Length; i++)
            icons[i] = GD.Load<Texture2D>($"res://Assets/{(Hero)i}Icon.png");
    }

    public int Hit(Vector2 p)
    {
        for (int i = 0; i < Buttons.Length; i++) if (Buttons[i].HasPoint(p)) return i;
        return -1;
    }

    public void Hover(Vector2 p)
    {
        int next = Hit(p);
        if (hover == next) return;
        hover = next;
        QueueRedraw();
    }

    private void Text(string s, float x, float y, int px, Color color, Font? face = null, float center = 0)
    {
        DrawString(face ?? body, new(x, y), s, center > 0 ? HorizontalAlignment.Center : HorizontalAlignment.Left,
            center > 0 ? center : -1, px, color);
    }

    private void Gem(Vector2 p, float r, Color c)
    {
        DrawColoredPolygon([p + Vector2.Up * r, p + Vector2.Right * r, p + Vector2.Down * r, p + Vector2.Left * r], c);
    }

    private void Star(Vector2 p, float r)
    {
        DrawArc(p, r * .67f, 0, Mathf.Tau, 48, Gold, 1.3f, true);
        for (int i = 0; i < 8; i++)
        {
            var v = Vector2.Up.Rotated(i * Mathf.Pi / 4);
            var w = v.Orthogonal();
            DrawColoredPolygon([p + v * r * (i % 2 == 0 ? 1.2f : .77f), p + w * r * .13f, p - w * r * .13f], Gold);
        }
    }

    public override void _Draw()
    {
        if (Arena.Choosing) DrawSelection();
        else DrawDuel();
    }

    private void DrawSelection()
    {
        DrawTextureRect(shade, new(0, 0, 888, 810), false);
        Star(new(128, 98), 22);
        Text("A S T R A L    S P I R E", 168, 105, 19, Gold, latin);
        DrawLine(new(412, 98), new(521, 98), new Color(Gold, .55f), 1);
        Gem(new(521, 98), 3, Gold);
        Text("星 穹 回 廊", 102, 196, 72, White, title);
        Text("选 择 角 色", 108, 258, 20, Gold);
        Text("月下演武场", 430, 258, 17, Muted);
        int selection = (int)Arena.Duel.Character;
        for (int i = 0; i < 3; i++)
        {
            bool on = selection == i;
            var b = Buttons[i];
            float x = b.Position.X, y = b.Position.Y, h = b.Size.Y;
            var line = on ? Gold : hover == i ? Muted : new("58687e");
            DrawRect(b, on ? new("34373df2") : hover == i ? new("23344bf2") : new("122036e0"));
            DrawRect(b, line, false, on ? 2 : 1);
            DrawRect(new(x + 2, y + 2, 102, h - 4), on ? new("947253") : new("354058"));
            DrawTextureRect(icons[i], new(x + 7, y + 2, 92, 92), false);
            DrawLine(new(x + 106, y + 3), new(x + 106, y + h - 3), line, 1);
            Text(Names[i], x + 132, y + 43, 30, on ? White : Muted, title);
            Text(Style[i], x + 133, y + 74, 16, on ? Gold : Muted);
            Text("0" + (i + 1), x + 362, y + 34, 17, line, latin);
            if (on)
            {
                DrawRect(new(x - 5, y + 8, 4, h - 16), Gold);
                Gem(new(x + 377, y + 66), 7, Gold);
                Gem(new(x + 377, y + 66), 3.5f, Ink);
            }
        }
        var go = Buttons[3];
        DrawRect(go, hover == 3 ? White : new Color("ecc78b"));
        DrawRect(go.Grow(-5), new("99713c"), false, 1);
        Text("进入演武场", go.Position.X, go.Position.Y + 42, 26, Ink, title, go.Size.X);
        foreach (float x in new[] { 147f, 483f }) Gem(new(x, go.Position.Y + 32), 4, Ink);
        Text("1 / 2 / 3  选择角色      Enter  进入", 108, 722, 16, Muted);
        DrawRect(new(885, 752, 211, 37), new("091422a3"));
        Text("按住左键拖动旋转", 885, 777, 16, White, null, 211);
    }

    private void DrawDuel()
    {
        var duel = Arena.Duel;
        int hero = (int)duel.Character;
        Color accent = hero switch
        {
            0 => new("8ae3e0"),
            1 => new("ff93ab"),
            _ => new("e9a9ff"),
        };
        for (int i = 0; i < duel.Targets.Count; i++)
        {
            var t = duel.Targets[i];
            if (t.Health == 0) continue;
            var p = Arena.TargetLabel(i);
            float w = t.Boss ? 114 : 54;
            DrawRect(new(p.X - w / 2 - 2, p.Y - 2, w + 4, 9), Ink);
            DrawRect(new(p.X - w / 2, p.Y, w * t.Health / t.MaxHealth, 5), t.Boss ? new("ffb676") : new("ff7084"));
        }
        DrawRect(new(26, 24, 321, 91), Ink);
        DrawTextureRect(icons[hero], new(28, 25, 89, 89), false);
        Text(Names[hero], 129, 58, 24, White, title);
        Text($"{duel.Health} / 100", 253, 57, 15, Muted);
        DrawRect(new(129, 70, 192, 8), new("394155"));
        if (duel.Health > 0) DrawRect(new(129, 70, 1.92f * duel.Health, 8), accent);
        for (int i = 0; i < 3; i++) Gem(new(137 + i * 24, 95), 6, i < duel.Snow ? Gold : new("536276"));
        int left = 0;
        foreach (var t in duel.Targets) if (t.Health > 0) left++;
        DrawRect(new(1104, 24, 310, 83), Ink);
        Text($"月下演武   ·   击破晶石    {6 - left} / 6", 1125, 56, 20, White);
        bool bolt = duel.Frame % 360 < 180;
        string hint = duel.Targets[0].Health <= 0 ? "攻击塔已击破" :
            bolt ? "下一击   雷击   ·   朝塔按 E 格挡" : "下一击   地裂   ·   离开红圈或闪避";
        Text(hint, 1125, 87, 16, Gold);
        DrawRect(new(1104, 107, 310, 36), new("101c2bcf"));
        Text("Tab  换人      Esc  暂停      Enter  重开", 1120, 131, 15, White);
        DrawRect(new(26, 713, 346, 72), Ink);
        Text("WASD 移动    Shift 慢走    滚轮缩放", 44, 742, 17, White);
        Text("鼠标瞄准  ·  按住左键连击或 J 自动瞄准", 44, 770, 16, Muted);
        for (int i = 0; i < 6; i++)
        {
            int cd = duel.Cooldown(Codes[i]);
            float x = 719 + i * 116;
            DrawRect(new(x, 713, 109, 72), Ink);
            DrawRect(new(x, 713, 109, 2), cd > 0 ? Muted : Gold);
            Text(Keys[i], x, 740, 17, Gold, null, 109);
            var s = i == 5 ? "闪避" : Skills[hero][i];
            Text(cd > 0 && i != 0 ? $"{cd / 60f:F1} 秒" : s, x, 771, 18, cd > 0 ? Muted : White, null, 109);
        }
        if (!Arena.Paused && !Arena.Finished) return;
        DrawRect(new(0, 0, 1440, 810), new("061226af"));
        Text(Arena.Paused ? "暂停" : duel.Won ? "演武完成" : "再试一次", 0, 401, 58, White, title, 1440);
        string help = Arena.Paused ? "Esc  继续       Tab  换人       Enter  重开" : "Enter  重开       Tab  换人";
        Text(help, 0, 463, 21, Gold, null, 1440);
    }
}
