// Presentation-only view of the map, vault and optional study catalog.
export const sourceLabel = (m) => m.source === "vault" ? "工作区"
  : m.source === "d7rsc" ? (m.curated ? "精选" : "完整库") : "本图";
export const textureLabel = {
  local: "本地", native: "原生 MPQ", external: "原生 / 外部待核",
  missing: "缺文件", unsupported: "暂不支持", corrupt: "已损坏", replaceable: "引擎替换",
};
export function escapeText(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

export function matchesAsset(m, query) {
  if (!query.trim()) return true;
  const words = [
    m.path, m.name, m.folder, m.originalPath, m.sha256, sourceLabel(m),
    ...(m.aliases || []), ...(m.dependencies || []), ...(m.uses || []),
  ].join(" ").toLowerCase().replaceAll("\\", "/");
  return query.trim().toLowerCase().replaceAll("\\", "/").split(/\s+/).every((part) => words.includes(part));
}

const el = (id) => document.getElementById(id);
const category = {
  hero: ["英雄", "d7char"], boss_unit: ["Boss / 单位", "d7boss"], portrait: ["头像", "portrait"],
  effect: ["特效", "d7fx"], vfx: ["特效", "d7fx"], prop: ["道具", "d7prop"], cvfx: ["CVFX", "warn"],
};
const tag = (name, cls) => '<span class="tag ' + cls + '">' + escapeText(name) + '</span>';

export function renderList(state, loadModel) {
  const list = el("assetList");
  const externalOnly = ["vault", "d7rsc"].includes(state.filter);
  el("d7SubTabs").classList.toggle("hidden", !externalOnly);
  const [seq, mat, dep, use, tris, particles] =
    ["fltSeq", "fltMode", "fltTex", "fltUse", "fltTri", "fltParticles"].map(id => el(id).value.trim().toLowerCase());
  const filtered = state.catalog.filter((m) => {
    if (externalOnly) {
      if (m.source !== state.filter) return false;
      if (state.d7SubFilter !== "all" && m.d7Category !== state.d7SubFilter) return false;
    } else if (state.filter === "project") {
      if (m.source !== "project") return false;
    } else if (state.filter === "fm3") {
      if (!m.hasFilterMode3) return false;
    } else if (state.filter === "hero") {
      if (m.assetType !== "hero" && m.assetType !== "boss_unit") return false;
    } else if (state.filter !== "all" && m.assetType !== state.filter) return false;
    if (seq && !m.sequences?.some(s => s.toLowerCase().includes(seq))) return false;
    if (mat && !m.materials?.some(s => s.toLowerCase() === mat)) return false;
    if (dep && !m.dependencies?.some(s => s.toLowerCase().replaceAll("\\", "/").includes(dep.replaceAll("\\", "/")))) return false;
    if (use && !m.uses?.includes(use)) return false;
    if (tris && !(m.triangles <= Number(tris))) return false;
    if (particles && !(m.emitters <= Number(particles))) return false;
    return matchesAsset(m, state.search);
  });
  const visible = filtered.slice(0, state.d7Limit);
  el("catalogStatus").textContent = "找到 " + filtered.length + " 项" +
    (state.full ? " · CVFX 仅索引" : " · 精选模式");
  const groups = new Map();
  for (const m of visible) {
    const group = sourceLabel(m) + " · " + m.folder;
    if (!groups.has(group)) groups.set(group, []);
    groups.get(group).push(m);
  }
  const nodes = document.createDocumentFragment();
  for (const [folder, items] of groups) {
    const hdr = document.createElement("div");
    hdr.className = "folder-hdr";
    hdr.textContent = folder + " (" + items.length + ")";
    nodes.append(hdr);
    for (const m of items) {
      const row = document.createElement("button");
      row.className = "asset-item" + (m.path === state.selectedPath ? " selected" : "");
      const badges = [tag(...(category[m.d7Category || m.assetType] || category.vfx))];
      if (m.hasFilterMode3) badges.push(tag("FM3", "fm3"));
      if (m.format === "CVFX") {
        row.disabled = true;
        badges.push(tag("仅索引", "pending"));
      } else if (m.errors == null) badges.push(tag("待检查", "pending"));
      else if (m.errors) badges.push(tag(m.errors + " 错", "err"));
      else if (m.warnings) badges.push(tag(m.warnings + " 警", "fm3"));
      else badges.push(tag("通过", "ok"));
      const alias = m.aliases?.[0];
      const extra = (alias && alias !== m.name ? alias + " · " : "") +
        (m.sha256 ? m.sha256.slice(0, 8) : m.path);
      row.title = [m.path, m.originalPath, m.sha256, m.parseError].filter(Boolean).join("\n");
      row.innerHTML = '<span class="asset-top"><span class="asset-name">' + escapeText(m.name) +
        '</span><span class="asset-badges">' + badges.join("") + '</span></span>' +
        '<span class="asset-detail">' + escapeText(extra) + '</span>';
      row.onclick = () => loadModel(m.path);
      nodes.append(row);
    }
  }
  if (!filtered.length) {
    const message = document.createElement("div");
    message.className = "catalog-empty";
    message.textContent = "没有匹配项。可清空筛选、切到全部来源，或打开完整库。";
    nodes.append(message);
  }
  if (filtered.length > visible.length) {
    const more = document.createElement("button");
    more.className = "load-more-btn";
    more.textContent = "显示更多 · " + visible.length + " / " + filtered.length;
    more.onclick = () => { state.d7Limit += 300; renderList(state, loadModel); };
    nodes.append(more);
  }
  list.replaceChildren(nodes);
}

export function setCounts(state, counts) {
  const all = state.catalog;
  const values = {
    cntAll: all.length, cntProject: counts.all, cntVault: counts.vault, cntD7rsc: counts.d7rsc,
    cntVfx: all.filter(m => m.assetType === "vfx").length,
    cntHero: all.filter(m => ["hero","boss_unit"].includes(m.assetType)).length,
    cntPortrait: all.filter(m => m.assetType === "portrait").length,
    cntProp: all.filter(m => m.assetType === "prop").length,
    cntFm3: all.filter(m => m.hasFilterMode3).length,
    cntCvfx: counts.cvfx,
  };
  const src = state.filter === "vault" ? "vault" : "d7rsc";
  for (const [key, suffix] of Object.entries({All: "", Hero: "_hero", Boss: "_boss_unit", Effect: "_effect", Prop: "_prop"})) {
    values["cntD7" + key] = counts[src + suffix];
  }
  for (const [id, count] of Object.entries(values)) el(id).textContent = count || 0;
  el("cntCvfx").parentElement.classList.toggle("hidden", !state.full || !counts.cvfx);
}
