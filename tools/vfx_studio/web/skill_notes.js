// Local editorial defaults from the supplied hero-design-v2.md. Never fetched at runtime.
// Entries describe the workbench recording, not proof of a successful in-game test.
const shunguang = "https://www.taptap.cn/moment/755027251367513696";
const late = "https://www.hanyo-yashahime.com/character/12/";
const claw = "https://www.ytv.co.jp/inuyasha/story/2000_story/02.html";
const whip = "https://www.onmyojiarena.tw/ld/ssw/index.html";
const rupture = "https://www.sunrise-inc.co.jp/yasya-kanketsu/onair/06.html";

const guides = {
  H007: {
    source: "逐风游侠 · 本图原创技能",
    q: ["穿透和落点开花", "沿直线贯穿，选点再开花。试装 wind_lance 时反转朝向并校准长度。", "核对走廊与落点圆的重叠处只命中一次。"],
    w: ["霜风箭雨", "在目标区域布下霜印，为裂箭提供连招目标。", "让同一批敌人分别留在和离开霜区，比较后续命中。"],
    e: ["逐风步", "起手加速，分裂箭最多命中三人，装填 4 / 5 / 6 发贯穿普攻。", "切到逐风步 → 贯穿普攻查看后续命中。"],
    ea: ["逐风步 → 贯穿普攻", "模拟一次原生普攻的前摇与飞行时间。主箭由游戏引擎结算，回放只记录技能与贯穿副伤。", "群靶检查近端、远端和侧方漏靶。主目标不重复受击。"],
    r: ["星陨万箭", "以箭雨表现范围爆发。", "验证高密度敌群下箭雨和伤害数字的可读性。"],
    wq: ["碎霜连招", "先 W 留霜，再 Q 贯穿。A 和 B 共享同一段 Lua 命中，B 可替换为 wind_lance。", "单靶、群靶和空放各测一次，核对碎霜次数和伤害。"],
  },
  H012: {
    source: "《绝区零》叶瞬光", urls: [shunguang],
    q: ["积蓄青溟剑势并进入明心境", "命中积两点剑势，满六点后再次施放可入境。", "检查满势前后的形态切换、面板图标和冷却。"],
    w: ["剑势连段的位移衔接", "瞬步双影夹击，接 Q 标记可满势并获得护盾。", "核对位移后原生冷却、双影方向和护盾触发。"],
    e: ["明心境内以飞光衔接剑势", "消耗剑势，延迟落剑。境内追加沿途贯穿并保持形态。", "比较境内外的落剑路径，核对满势返蓝。"],
    r: ["逐云惊霆入境，斩妄开天收招", "常态蓄满剑势并入境，境内三段重击后退境。两式共用冷却。", "核对收招窗口与原生冷却，拒绝重复触发。"],
    qwe: ["青溟剑势与飞光的衔接", "用 Q 标记，W 踏影，再 E 结算剑势。", "比较打空、换目标和满势时的伤害及返蓝。"],
    re: ["逐云惊霆衔接境内飞光", "用 R 入境，再 E 检查飞光贯穿与境内形态。", "确认飞光不提前退境，后续收招只结算一次。"],
  },
  H013: {
    source: "暮翼·鸦翎 · 本图原创技能。试装母版 T14-B，角色身份未确认",
    q: ["剪羽与回切", "近身扇扫后召回翼影，另斩沿途敌人。", "横移后检查回切路径，区分正面斩与召回斩。"],
    w: ["留翎穿身", "瞬步并在起点留下一枚持续四秒的翼影。", "核对原生冷却、留影位置和超时清理。"],
    e: ["合翼护身", "两秒内提供护盾和移速。", "检查护盾不盖住英雄轮廓，结束后移速还原。"],
    r: ["暮鸦归巢", "三翼先锁定位置，再合拢。中心区获得额外伤害。", "检查移动后锁定、三路交点和同一目标去重。"],
    wq: ["留翎、剪羽与回切", "W 穿身后 Q 召回，回切再次命中同一目标才回血。", "分别测试同一目标、换目标、横移和翼影超时。"],
  },
  H014: {
    source: "灯棋师·弥萝 · 本图原创技能。试装母版 T14-C，角色身份未确认",
    q: ["落子布阵", "目标点放置一枚灯偶，旧灯被替换。", "检查落点、灯偶朝向、持续时间与旧灯清理。"],
    w: ["以灯为心的十字光路", "按施法者与灯偶的连线定向，无灯时脚下补灯。", "绕灯走位，核对十字朝向和交点只命中一次。"],
    e: ["移灯重排阵位", "移动或补放灯偶，减速落点附近小怪。", "核对旧位置清理、减速范围与首领免疫。"],
    r: ["长明局连续照射", "三轮十字光路，每轮提前 0.2 秒锁定位置和方向。", "检查锁定后移灯不影响当前轮，双人灯阵彼此独立。"],
    qwr: ["落子、照局与长明局", "以同一灯位衔接一次 W 和三轮 R。", "核对锁定虚线、实际十字与命中数字，观察双人同屏亮度。"],
    qre: ["长明局首轮后移灯", "首轮落地后用 E 移灯，后两轮重新锁定。", "核对首轮位置与后续灯位，确认旧灯不再造成伤害。"],
  },
  H015: {
    source: "杀生丸 · 本图四技能改编",
    q: ["毒华爪近身爪击", "前方扇形撕裂，随后两次侵蚀。重复命中刷新持续时间。", "检查爪痕朝向、同目标刷新和空放计时。", [claw]],
    w: ["光鞭的指向横扫动作参考官方联动展示", "向前扇扫，每人只受一次伤害。随后接 Q 可提前触发侵蚀。", "横扫同距目标，核对命中顺序与光鞭弧线。", [whip]],
    e: ["风之伤 · 本图改编", "五道冰蓝风刃沿 48° 扇面推进，0.5 秒到达 760 码，每人只中一次。", "检查风刃和地痕同步。近、中、远靶 76、380、760 码，应在 0.05、0.25、0.50 秒命中。", []],
    r: ["获得爆碎牙后的持续破坏", "向前斩击后每隔 0.4 秒扩散一次，共三轮。同轮重叠不叠伤。", "核对收刀后的裂纹、扩散次数与多目标去重。", [late, rupture]],
    wqr: ["完结篇后期的光鞭、毒华爪与爆碎牙", "光鞭留痕，毒爪提前触发侵蚀，再接爆碎牙的持续崩坏。", "隐藏标注辨认三招，检查收刀后的侵蚀、崩坏与清理。", [late, whip, claw, rupture]],
  },
};

export function defaultNotes(rec) {
  const guide = guides[rec.heroId];
  const [theme, adaptation, pending, urls] = guide?.[rec.slot] || [];
  return {
    reference: [guide?.source || rec.heroName, theme || rec.skillName, ...(urls || guide?.urls || [])]
      .filter(Boolean).join("\n"),
    adaptation: adaptation || "以本图当前 Lua 的施放范围和命中时序为准。",
    pending: pending || "检查技能方向、实际命中、动作收尾和连续施放。",
    version: "1",
    license: "本地试装，未核准正式导入",
  };
}

export function notesFor(rec, saved) {
  const result = defaultNotes(rec);
  if (saved?.schema === "vfx-studio.fit/1" && saved.key === rec.heroId + ":" + rec.slot) {
    for (const key of Object.keys(result)) {
      if (typeof saved.notes?.[key] === "string") result[key] = saved.notes[key];
    }
  }
  return result;
}
