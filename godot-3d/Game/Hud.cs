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
    private static readonly string[] Style = ["朱伞   ·   迎击破势", "长刀   ·   叠印连斩", "灵袖   ·   狐火游斗"];
    private static readonly string[][] Skills =
    [
        ["折枝", "掠雪", "听雪", "留冬", "千羽归霁"],
        ["连斩", "瞬切", "架刀", "引蝶", "绯蝶乱舞"],
        ["拂袖", "狐影", "灵幕", "樱岚", "九尾倾华"]
    ];
    private static readonly string[] PointerKeys=["左键","Q","右键","W","R","空格"];
    private static readonly string[] MoveKeys=["左键","Q","右键","F","R","空格"];
    private string[] Keys=>Arena.CursorDrive ? PointerKeys : MoveKeys;
    private string KeyText(string s)=>Arena.CursorDrive ? s.Replace("F ","W ") : s;
    private static readonly Skill[] Codes = [Skill.Cut, Skill.Dash, Skill.Guard, Skill.Frost, Skill.Egret, Skill.Dodge];
    // Three stacked 96px hero cards + Enter Court button cleanly aligned within 1440x810.
    private static readonly Rect2[] Buttons =
    [
        new(108, 286, 414, 96),
        new(108, 394, 414, 96),
        new(108, 502, 414, 96),
        new(108, 622, 414, 64),
        new(108, 699, 166, 40)
    ];
    private readonly Texture2D[] icons = new Texture2D[3];
    private int hover = -1;
    private float uiTime;
    public override void _Process(double delta)
    {
        uiTime+=(float)delta;
        if (Arena.Drafting || Arena.Choosing || Arena.Paused || Arena.Finished) QueueRedraw();
    }

    public override void _Ready()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Ignore;
        spellCard=GD.Load<Texture2D>("res://Assets/ScarletCard.png");
        moonCard=GD.Load<Texture2D>("res://Assets/MoonCard.png");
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
        if (r<.45f || c.A<.01f) return;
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
        else if (Arena.Drafting) DrawDraft();
        else if (Arena.Duel.Challenge) DrawChallenge();
        else DrawDuel();
        if (Arena.MessageTicks>0)
        {
            Facet(448,137,544,42,14,new("090c1ced"),Brass);
            Center(Arena.Toast,720,165,18,Paper,null,520);
        }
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
        Text("红月异变", 445, 258, 17, Muted);
        int selection = (int)Arena.Duel.Character;
        for (int i = 0; i < 3; i++)
        {
            bool on = selection == i;
            var b = Buttons[i];
            float x = b.Position.X, y = b.Position.Y, h = b.Size.Y;
            var line = on ? Gold : hover == i ? Muted : new("58687e");
            Facet(x,y,b.Size.X,h,15,on ? new("3c303df3") : hover==i ? new("23344bf2") : new("101a30e0"),line);
            HeroSeal(i,new(x+52,y+48));
            Thread(new(x+107,y+15),new(x+107,y+h-15),new Color(line,.67f));
            Text(Names[i], x + 132, y + 43, 30, on ? White : Muted, title);
            Text(Style[i], x + 133, y + 74, 16, on ? Gold : Muted);
            Text("0" + (i + 1), x + 362, y + 34, 17, line, latin);
            if (on)
            {
                FeatherPair(new(x-3,y+59),-1,28,Gold);
                Thread(new(x+24,y+3),new(x+389,y+3),new Color(Gold,.48f));
                Gem(new(x + 377, y + 66), 7+1.2f*Mathf.Sin(uiTime*3), Gold);
                Gem(new(x + 377, y + 66), 3.5f, Ink);
            }
        }
        var go = Buttons[3];
        Facet(go.Position.X,go.Position.Y,go.Size.X,go.Size.Y,15,hover==3 ? White : new("ecc78b"),Gold);
        Facet(go.Position.X+5,go.Position.Y+5,go.Size.X-10,go.Size.Y-10,12,new("ffffff00"),new("99713c"));
        Text("迎 战 红 月", go.Position.X, go.Position.Y + 42, 26, Ink, title, go.Size.X);
        foreach (float x in new[] { 147f, 483f }) Gem(new(x, go.Position.Y + 32), 4, Ink);
        Facet(108,699,166,40,9,hover==4 ? new("354052") : new("112032bd"),hover==4 ? Gold : new("8e7b5d"));
        Text("T   训练场",108,726,17,hover==4 ? Gold : White,null,166);
        Text("1 / 2 / 3  换人     Enter  进入", 302, 725, 16, Muted);
        Facet(1102,55,285,73,14,new("140f22dc"),new("cf9c78"));
        Gem(new(1102,91),5,Rose);
        Text("红月之夜    /    庭院与首领",1123,83,17,new("ffb3b1"));
        Text("蕾米莉亚  ·  斯卡蕾特",1121,114,23,White,title);
        Facet(885,752,211,37,13,new("091422bd"),new("cec09d69"));
        Text("按住左键拖动旋转", 885, 777, 16, White, null, 211);
        Text(Arena.CursorDrive ? "F2   鼠标移动  ·  Q W R" : "F2   WASD 移动  ·  Q F R",108,778,16,Gold);
        Text("F11   全屏",424,778,16,Muted);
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
            bolt ? "下一击   雷击   ·   朝塔按右键格挡" : "下一击   地裂   ·   离开红圈或闪避";
        Text(hint, 1125, 87, 16, Gold);
        DrawRect(new(1104, 107, 310, 36), new("101c2bcf"));
        Text("Tab  换人      Esc  暂停      Enter  重开", 1120, 131, 15, White);
        DrawRect(new(26, 713, 346, 72), Ink);
        Text(Arena.CursorDrive ? "左键移动与追击   右键格挡   F2 切换" : "WASD 移动   右键格挡   F2 切换",44,742,17,White);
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
