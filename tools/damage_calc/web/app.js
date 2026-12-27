let CATALOG = null;
const SELECTED_RELICS = new Set();
const SELECTED_BLESSINGS = new Set();
let CALC_TIMER = null;

function el(id) {
  return document.getElementById(id);
}

async function apiGet(url) {
  const res = await fetch(url);
  const data = await res.json();
  if (!data.ok) throw new Error(data.error || "API error");
  return data;
}

async function apiPost(url, payload) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!data.ok) throw new Error(data.error || "API error");
  return data;
}

function populateSelects() {
  const heroSel = el("heroId");
  heroSel.innerHTML = CATALOG.heroList
    .map((h) => `<option value="${h.id}">${h.id} ${h.name} (${h.roleLabel})</option>`)
    .join("");
  heroSel.value = "H008";

  const tierOpts = `<option value="0">无</option>` +
    CATALOG.equipTiers.map((t, i) => `<option value="${i + 1}">T${i + 1} ${t.name}</option>`).join("");
  ["eqWeapon", "eqArmor", "eqTrinket", "eqBoots"].forEach((id) => {
    el(id).innerHTML = tierOpts;
    el(id).value = "3";
  });

  el("difficulty").innerHTML = CATALOG.difficulties
    .map((d, i) => `<option value="${i + 1}">${d.name} (HP x${d.hpMult})</option>`)
    .join("");

  renderRelics();
  renderBlessings();
  renderHeroStateControls();
}

function renderRelics() {
  const box = el("relicPicker");
  box.innerHTML = CATALOG.relics
    .map((r) => {
      const active = SELECTED_RELICS.has(r.id) ? "active" : "";
      return `<span class="chip ${active}" data-relic="${r.id}" title="${r.desc}">${r.name}</span>`;
    })
    .join("");
  box.querySelectorAll(".chip").forEach((node) => {
    node.addEventListener("click", () => {
      const id = node.dataset.relic;
      if (SELECTED_RELICS.has(id)) SELECTED_RELICS.delete(id);
      else SELECTED_RELICS.add(id);
      node.classList.toggle("active");
      scheduleCalc();
    });
  });
}

function renderBlessings() {
  const heroId = el("heroId").value;
  const box = el("blessingPicker");
  box.scrollTop = 0;
  const visible = CATALOG.blessings.filter((b) => !b.hero || b.hero === heroId);
  box.innerHTML = visible
    .map((b) => {
      const active = SELECTED_BLESSINGS.has(b.id) ? "active" : "";
      return `<span class="chip ${active}" data-blessing="${b.id}" title="${b.desc}">${b.title}</span>`;
    })
    .join("");
  box.querySelectorAll(".chip").forEach((node) => {
    node.addEventListener("click", () => {
      const id = node.dataset.blessing;
      if (SELECTED_BLESSINGS.has(id)) SELECTED_BLESSINGS.delete(id);
      else SELECTED_BLESSINGS.add(id);
      node.classList.toggle("active");
      scheduleCalc();
    });
  });
}

function renderHeroStateControls() {
  const heroId = el("heroId").value;
  const box = el("heroStateBox");
  let html = "";
  if (heroId === "H005") {
    html = `<label style="flex-direction:row;align-items:center;"><input type="checkbox" id="hsDragon" checked /> 龙形态 (dragonForm)</label>`;
  } else if (heroId === "H008") {
    html = `<label>一剑开莲 Q 进度 (0~1)<input type="number" id="hsQi" min="0" max="1" value="1" /></label>`;
  } else if (heroId === "H009") {
    html = `<label>星辉层数 astralStacks (0~4)<input type="number" id="hsAstral" min="0" max="4" value="0" /></label>`;
  } else if (heroId === "H010") {
    html = `<label>灵感 Token (0~4)<input type="number" id="hsTokens" min="0" max="4" value="0" /></label>`;
  } else if (heroId === "H011") {
    html = `<label>岁华双印 (0~2)<input type="number" id="hsSeals" min="0" max="2" value="2" /></label>`;
  } else if (heroId === "H012") {
    html = `
      <label>青溟剑势 (0~6)<input type="number" id="hsForce" min="0" max="6" value="6" /></label>
      <label style="flex-direction:row;align-items:center;"><input type="checkbox" id="hsMindRealm" /> 已入明心境</label>
    `;
  } else if (heroId === "H020") {
    html = `
      <label style="flex-direction:row;align-items:center;"><input type="checkbox" id="hsCombo" /> Q 倒影合刃（侧向偏移 300 码）</label>
      <label style="flex-direction:row;align-items:center;"><input type="checkbox" id="hsParry" /> W 开伞 0.21 秒后受击</label>
      <label style="flex-direction:row;align-items:center;"><input type="checkbox" id="hsCatch" /> R 接雨（1.30 秒按 W，仅算 R）</label>
      <label>主目标距离<input type="number" id="hsDistance" min="1" max="1200" value="260" /></label>
      <label>紧邻目标总数 (1~10)<input type="number" id="hsTargets" min="1" max="10" value="1" /></label>
    `;
  } else if (["H007", "H013", "H014", "H015", "H016", "H017", "H018", "H019"].includes(heroId)) {
    const { opener, finisher } = CATALOG.heroes[heroId].combo;
    const combo = `${opener.toUpperCase()} → ${finisher.toUpperCase()}`;
    html = `<label style="flex-direction:row;align-items:center;"><input type="checkbox" id="hsCombo" /> ${combo} 起手已中，仅算收招</label>`;
    if (heroId === "H007") html += `<label style="flex-direction:row;align-items:center;"><input type="checkbox" id="hsWind" /> E 强化普攻（仅主目标）</label>`;
    else if (heroId === "H019") html += `
      <label>主目标星痕层数 (0~3)<input type="number" id="hsStars" min="0" max="3" value="3" /></label>
      <label>主目标距离<input type="number" id="hsDistance" min="1" max="1200" value="260" /></label>
      <label>紧邻目标总数 (1~10)<input type="number" id="hsTargets" min="1" max="10" value="1" /></label>
    `;
    else html += `
      <label>主目标距离<input type="number" id="hsDistance" min="1" max="1200" value="260" /></label>
      <label>紧邻目标总数 (1~10)<input type="number" id="hsTargets" min="1" max="10" value="1" /></label>
    `;
  }
  box.innerHTML = html;
  box.querySelectorAll("input").forEach((inp) => inp.addEventListener("change", scheduleCalc));
}

function collectPayload() {
  const hero = CATALOG.heroes[el("heroId").value];
  const floor = CATALOG.floors[Number(el("floor").value) - 1];
  const shield = el("bossPhaseShield");
  shield.disabled = el("targetKind").value !== "boss" || !floor?.boss?.phaseShieldPct;
  for (const option of el("slot").options) {
    const skill = hero.skills[option.value];
    if (!skill) continue;
    const name = el("hsMindRealm")?.checked && skill.realmName ? skill.realmName : skill.name;
    option.textContent = `${option.value.toUpperCase()} · ${name}`;
  }
  const slot = el("slot").value;
  const combo = el("hsCombo");
  if (combo) combo.disabled = slot !== hero.combo.finisher;
  if (el("hsParry")) el("hsParry").disabled = slot !== "w";
  if (el("hsCatch")) el("hsCatch").disabled = slot !== "r";
  const maxSlv = slot === "r" ? 3 : 5;
  const slvInp = el("skillLevel");
  slvInp.max = String(maxSlv);
  if (Number(slvInp.value) > maxSlv) slvInp.value = String(maxSlv);

  el("levelVal").textContent = el("level").value;
  el("skillLvVal").textContent = el("skillLevel").value;
  el("clearsVal").textContent = el("clears").value;
  el("floorVal").textContent = el("floor").value;
  el("targetHpPctVal").textContent = el("targetHpPct").value;
  el("heroHpPctVal").textContent = el("heroHpPct").value;

  const hs = {
    dragonForm: Boolean(el("hsDragon")?.checked),
    qiStacks: Number(el("hsQi")?.value || 0),
    astralStacks: Number(el("hsAstral")?.value || 0),
    dafeiyuTokens: Number(el("hsTokens")?.value || 0),
    seals: Number(el("hsSeals")?.value || 0),
    swordForce: Number(el("hsForce")?.value || 0),
    mindRealm: Boolean(el("hsMindRealm")?.checked),
    windArrow: slot === "auto" && Boolean(el("hsWind")?.checked),
    comboReady: Boolean(combo?.checked && !combo.disabled),
    starStacks: Number(el("hsStars")?.value || 0),
    rainParry: slot === "w" && Boolean(el("hsParry")?.checked),
    rainCatch: slot === "r" && Boolean(el("hsCatch")?.checked),
    teamDmgAmp: el("teamDmgAmp").checked,
    heroHpPct: Number(el("heroHpPct").value) / 100,
  };

  return {
    heroId: el("heroId").value,
    isAI: el("isAI").value === "true",
    level: Number(el("level").value),
    slot,
    skillLevel: Number(el("skillLevel").value),
    equip: {
      weapon: Number(el("eqWeapon").value),
      armor: Number(el("eqArmor").value),
      trinket: Number(el("eqTrinket").value),
      boots: Number(el("eqBoots").value),
    },
    relics: Array.from(SELECTED_RELICS),
    blessings: CATALOG.blessings
      .filter((b) => SELECTED_BLESSINGS.has(b.id) && (!b.hero || b.hero === hero.id))
      .map((b) => b.id),
    meta: { clears: Number(el("clears").value), talentHpLv: 0 },
    heroState: hs,
    target: {
      floor: Number(el("floor").value),
      difficulty: Number(el("difficulty").value),
      kind: el("targetKind").value,
      x: Number(el("hsDistance")?.value || 260),
      targetCount: Number(el("hsTargets")?.value || 1),
      attachedElement: el("attachedElement").value,
      hpPct: Number(el("targetHpPct").value) / 100,
      hawkeVuln: el("hawkeVuln").checked ? 0.22 : 0,
      warlordSunder: el("warlordSunder").checked ? 0.18 : 0,
      dafeiyuMark: el("dafeiyuMark").checked ? 0.28 : 0,
      astralStarMark: el("astralStarMark").checked ? 0.28 : 0,
      bossStagger: el("bossStagger").checked,
      bossPhaseShield: !shield.disabled && shield.checked,
    },
  };
}

function scheduleCalc() {
  if (CALC_TIMER) clearTimeout(CALC_TIMER);
  CALC_TIMER = setTimeout(runCalc, 80);
}

async function runCalc() {
  const payload = collectPayload();
  const data = await apiPost("/api/calc", payload);
  const f = data.formula;
  const cv = data.crossVerify;
  const synParts = Object.entries(f.synergyTiers || {})
    .filter(([, tier]) => tier > 0)
    .map(([sid, tier]) => `${CATALOG.synergies[sid].name}${tier}件`);
  el("synergySummary").textContent = synParts.length ? synParts.join(" · ") : "无羁绊";

  const vb = el("verifyBanner");
  vb.className = `verify-banner ${cv.matched ? "ok" : "fail"}`;
  vb.textContent = cv.matched
    ? `Live-Lua 验算通过，最大差值 ${cv.maxDiff} | 非暴击 ${cv.noCritFormula} vs ${cv.noCritLua}（${cv.luaHitCount} 段） | 暴击 ${cv.critFormula} vs ${cv.critLua}（${cv.luaCritHitCount} 段）`
    : `验算差异: maxDiff=${cv.maxDiff} | attrDiffs=${JSON.stringify(cv.attrDiffs)} | hitDiffs=${JSON.stringify(cv.hitDiffs)}`;

  el("kpiRow").innerHTML = [
    ["非暴击总伤", f.noCritTotal.toFixed(1), `甲后 ${f.noCritPostArmor.toFixed(1)}`],
    ["暴击总伤", f.critTotal.toFixed(1), `甲后 ${f.critPostArmor.toFixed(1)}`],
    ["期望总伤 (EV)", f.expectedTotal.toFixed(1), `含护盾 ${f.shieldGranted.toFixed(0)}`],
    CATALOG.combat.useCustomResist
      ? ["目标双抗", `${f.targetPhysRes} / ${f.targetMagRes}%`, "物抗直减 / 魔抗比例"]
      : ["护甲后期望 (EV)", f.expectedPostArmor.toFixed(1), `目标护甲 ${f.targetArmor.toFixed(0)} (${(f.targetArmorMit * 100).toFixed(1)}%)`],
    ["技能持续 DPS", f.skillDpsPostArmor.toFixed(1), `有效CD ${f.effectiveCd.toFixed(2)}s (CDR ${f.cdr.toFixed(0)}%)`],
  ].map(([label, val, sub]) => `<div class="kpi"><div class="label">${label}</div><div class="val">${val}</div><div class="sub">${sub}</div></div>`).join("");

  const t = f.totals;
  const attrPairs = [
    ["HP", t.hp?.toFixed(0)], ["ATK", t.dmg?.toFixed(0)], ["Armor", t.armor?.toFixed(1)],
    ["STR", t.str?.toFixed(0)], ["AGI", t.agi?.toFixed(0)], ["INT", t.int?.toFixed(0)],
    ["技伤%", t.spellAmp?.toFixed(0)], ["攻伤%", t.dmgPct?.toFixed(0)], ["CDR%", f.cdr?.toFixed(0)],
    ["物暴%", t.crit?.toFixed(0)], ["法暴%", t.spellCrit?.toFixed(0)], ["减伤%", t.dmgReduce?.toFixed(0)],
  ];
  el("attrGrid").innerHTML = attrPairs
    .map(([k, v]) => `<div class="attr-item"><span class="muted">${k}</span><b>${v}</b></div>`)
    .join("");

  el("waterfallTable").querySelector("tbody").innerHTML = f.waterfall
    .map((w, i) => `<tr><td>${w.step.replace(/^\d+\./, (i+1) + ".")}</td><td class="num">${w.factor}</td><td class="num"><b>${w.value.toFixed(1)}</b></td></tr>`)
    .join("");

  el("hitsTable").querySelector("tbody").innerHTML = f.hits
    .map((h, idx) => `
      <tr>
        <td>${idx + 1}</td>
        <td class="num">${h.time.toFixed(2)}s</td>
        <td>${h.label}</td>
        <td>${h.damageType} / ${h.element}</td>
        <td>${h.reactionName ? `${h.reactionName} x${h.reactionMult}` : "-"}</td>
        <td class="num">${h.preHookAmount.toFixed(1)}</td>
        <td class="num">${h.noCritFinal.toFixed(1)}</td>
        <td class="num">${h.critFinal.toFixed(1)}</td>
        <td class="num"><b>${h.expectedFinal.toFixed(1)}</b></td>
        <td class="num">${h.expectedPostArmor.toFixed(1)}</td>
      </tr>
    `).join("");

  const d = f.defense;
  el("defenseBox").innerHTML = `
    <div class="attr-grid">
      <div class="attr-item"><span>EHP</span><b>${d.ehp.toFixed(0)}</b></div>
      <div class="attr-item"><span>含盾EHP</span><b>${d.ehpWithShield.toFixed(0)}</b></div>
      <div class="attr-item"><span>防秒杀</span><b class="${d.antiOneShotPass ? "tag-ok" : "tag-err"}">${d.antiOneShotPass ? "PASS" : "WARN"}</b></div>
      <div class="attr-item"><span>小怪普攻</span><b>${d.mobHit.toFixed(0)} (${(d.mobHitPct * 100).toFixed(1)}%)</b></div>
      <div class="attr-item"><span>Boss普攻</span><b>${d.bossHit.toFixed(0)} (${(d.bossHitPct * 100).toFixed(1)}%)</b></div>
      <div class="attr-item"><span>Boss重击</span><b>${d.bossShockHit.toFixed(0)} (${(d.bossShockPct * 100).toFixed(1)}%)</b></div>
    </div>
  `;

  el("warningsList").innerHTML = (f.warnings || []).map((w) => `<li>${w}</li>`).join("") || `<li class="muted">无额外异常提示</li>`;
}

async function runCompare() {
  const res = await apiPost("/api/compare", {
    floor: Number(el("floor").value),
    difficulty: Number(el("difficulty").value),
    targetKind: el("targetKind").value,
  });
  el("compareMeta").textContent = `${res.floor}F (N${res.difficulty}, ${res.targetKind}) | 中位甲后DPS=${res.medianPostArmorDps} | 标准构筑 Lv.${res.standardBuild.level} T${res.standardBuild.equipTier}`;
  el("compareTable").querySelector("tbody").innerHTML = res.heroes.map((h) => `
    <tr>
      <td>${h.heroId}</td>
      <td>${h.name}</td>
      <td class="num"><b>${h.singleTargetDpsPostArmor.toFixed(1)}</b></td>
      <td class="num">${h.fullRotationBurstEv.toFixed(1)}</td>
      <td class="num">${h.soloTtkSec.toFixed(1)}s</td>
      <td class="num">${h.dpsVsMedian.toFixed(2)}x</td>
      <td class="num">${h.ehp.toFixed(0)}</td>
      <td class="num">${h.bossShockPct.toFixed(1)}%</td>
      <td class="${h.antiOneShotPass ? "tag-ok" : "tag-warn"}">${h.antiOneShotPass ? "PASS" : "WARN"}</td>
      <td class="${h.allLuaMatched ? "tag-ok" : "tag-err"}">${h.allLuaMatched ? "OK" : "FAIL"}</td>
    </tr>
  `).join("");
}

async function runVerify() {
  el("verifySummary").textContent = "正在执行全量 Live-Lua 交叉校验...";
  const data = await apiGet("/api/verify");
  const cv = data.crossVerify;
  el("verifySummary").textContent = `总计 ${cv.total} 场景 | 通过 ${cv.passed} | 失败 ${cv.failed} | 最大误差 ${cv.maxDiff}`;
  renderDiagnostics(data.diagnostics);
  el("verifyTable").querySelector("tbody").innerHTML = cv.items.map((it) => `
    <tr>
      <td class="${it.matched ? "tag-ok" : "tag-err"}">${it.matched ? "PASS" : "FAIL"}</td>
      <td>${it.category}</td>
      <td>${it.name}</td>
      <td class="num">${it.noCritFormula} / ${it.noCritLua}</td>
      <td class="num">${it.critFormula} / ${it.critLua}</td>
      <td class="num">${it.formulaHitCount}/${it.luaHitCount}</td>
      <td class="num">${it.maxDiff}</td>
    </tr>
  `).join("");
}

function renderDiagnostics(diags) {
  el("diagList").innerHTML = (diags || []).map((d) => `
    <div class="diag-item ${d.severity}">
      <div><b>[${d.id}] ${d.title}</b> <span class="muted">(${d.location})</span></div>
      <div style="margin-top:4px">${d.detail}</div>
    </div>
  `).join("");
}

function applyPreset(name) {
  SELECTED_RELICS.clear();
  SELECTED_BLESSINGS.clear();
  if (name === "1f") {
    el("level").value = "1"; el("skillLevel").value = "1"; el("floor").value = "1";
    el("targetKind").value = "mob";
    ["eqWeapon", "eqArmor", "eqTrinket", "eqBoots"].forEach((id) => { el(id).value = "1"; });
  } else if (name === "5f_boss") {
    el("level").value = "6"; el("skillLevel").value = "3"; el("floor").value = "5";
    el("targetKind").value = "boss";
    ["eqWeapon", "eqArmor", "eqTrinket", "eqBoots"].forEach((id) => { el(id).value = "3"; });
    ["r_flame_1", "r_arcane_2", "r_flame_3"].forEach((r) => SELECTED_RELICS.add(r));
  } else if (name === "10f_boss") {
    el("level").value = "11"; el("skillLevel").value = "4"; el("floor").value = "10";
    el("targetKind").value = "boss";
    ["eqWeapon", "eqArmor", "eqTrinket", "eqBoots"].forEach((id) => { el(id).value = "4"; });
    ["r_flame_1", "r_arcane_2", "r_flame_3", "r_arcane_3", "r_flame_5", "r_arcane_5"].forEach((r) => SELECTED_RELICS.add(r));
  } else if (name === "15f_boss") {
    el("level").value = "15"; el("skillLevel").value = "5"; el("floor").value = "15";
    el("targetKind").value = "boss";
    ["eqWeapon", "eqArmor", "eqTrinket", "eqBoots"].forEach((id) => { el(id).value = "5"; });
    ["r_flame_1", "r_flame_2", "r_flame_3", "r_flame_4", "r_flame_5", "r_flame_6", "r_arcane_3", "r_arcane_5", "r_arcane_6"].forEach((r) => SELECTED_RELICS.add(r));
  } else if (name === "endgame") {
    el("level").value = "15"; el("skillLevel").value = "5"; el("floor").value = "15";
    el("clears").value = "50"; el("targetKind").value = "boss";
    ["eqWeapon", "eqArmor", "eqTrinket", "eqBoots"].forEach((id) => { el(id).value = "5"; });
    ["r_flame_5", "r_flame_6", "r_arcane_5", "r_arcane_6", "r_thunder_5", "r_thunder_6", "r_dual_1", "r_dual_4"].forEach((r) => SELECTED_RELICS.add(r));
    ["b_gen_power", "b_gen_arcane", "b_gen_crit"].forEach((b) => SELECTED_BLESSINGS.add(b));
  }
  renderRelics();
  renderBlessings();
  scheduleCalc();
}

async function init() {
  const catResp = await apiGet("/api/catalog");
  CATALOG = catResp.catalog;
  populateSelects();
  renderDiagnostics(catResp.diagnostics);

  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      el(`tab-${btn.dataset.tab}`).classList.add("active");
      if (btn.dataset.tab === "compare") runCompare();
      if (btn.dataset.tab === "verify") runVerify();
    });
  });

  el("heroId").addEventListener("change", () => {
    renderBlessings();
    renderHeroStateControls();
    scheduleCalc();
  });

  ["isAI", "level", "slot", "skillLevel", "clears", "eqWeapon", "eqArmor", "eqTrinket", "eqBoots",
   "floor", "difficulty", "targetKind", "attachedElement", "targetHpPct", "heroHpPct",
   "hawkeVuln", "warlordSunder", "dafeiyuMark", "astralStarMark", "teamDmgAmp", "bossStagger", "bossPhaseShield"]
    .forEach((id) => el(id).addEventListener("input", scheduleCalc));

  document.querySelectorAll(".btn-preset").forEach((b) => {
    b.addEventListener("click", () => applyPreset(b.dataset.preset));
  });

  el("btnRunCompare").addEventListener("click", runCompare);
  el("btnRunVerify").addEventListener("click", runVerify);

  await runCalc();
}

init().catch((err) => {
  el("verifyBanner").className = "verify-banner fail";
  el("verifyBanner").textContent = `初始化失败: ${err.message}`;
});
