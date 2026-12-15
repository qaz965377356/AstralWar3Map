"use strict";
const $ = id => document.getElementById(id);
const node = (tag, text, cls) => {
  const el = document.createElement(tag);
  el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
function button(title, action, cls) {
  const el = node("button", title, cls);
  el.onclick = action;
  return el;
}
const ops = {raise:"山丘", level:"平台", terrace:"阶地", road:"道路", water:"水域",
             paint:"地表", block:"禁行", reserve:"散布留白", scatter:"装饰"};
const buildings={hcas:"人族城堡",ndgt:"守卫塔",hbar:"人族兵营",hhou:"人族农场",
                 ogre:"兽族大厅",ofrt:"兽族堡垒",owtw:"兽族哨塔",otrb:"兽族地洞",obar:"兽族兵营",
                 ofor:"战争磨坊",osld:"灵魂归宿",nten:"帐篷",unpl:"大墓地",unp2:"黑色城堡",
                 usep:"地穴",ugrv:"墓地",uzig:"通灵塔",utod:"诅咒神庙"};
const props={...buildings,VSvb:"村屋",LSeb:"精灵村屋",ASv0:"渔村建筑",ASx0:"渔村废墟",LOh1:"旗帜",YObs:"长椅",YSco:"石柱",
             YSw0:"横向城墙",YSw2:"纵向城墙",YSll:"城墙灯柱",YSaw:"拱门",YSca:"教堂",YOfn:"城市喷泉",
             YS03:"城市民房 1",YS04:"城市民房 2",YS05:"城市民房 3",YS12:"城市大屋 1",YS14:"城市大屋 2",
             YSta:"酒馆",LSwm:"风车",VOfl:"长木篱",VOfs:"短木篱",NOfp:"火塘",LOo1:"兽族战旗",
             LOsk:"颅骨堆",LOss:"骷髅桩",OOst:"木桩",LOgr:"墓碑",YOgr:"城市墓碑",NOgv:"北境墓碑",
             NOfl:"北境木篱",NObc:"断柱",YSr4:"废弃民居",NWi1:"浮冰 1",NWi2:"浮冰 2",NWi3:"浮冰 3",NWi4:"浮冰 4",
             YOks:"骑士像",YOst:"城邦雕像",YOsw:"太阳井",YOws:"鲸鱼雕像",YOlp:"路灯",LTlt:"夏树",YTft:"秋树",YTst:"雪树",LRrk:"岩石",
             WTst:"覆雪杉",WTtw:"冬树",NTtw:"北境松",IRrs:"冰冠雪岩",NRrk:"北境岩",NRic:"冰锥",
             LPrs:"芦苇",APct:"香蒲",LPwh:"小麦",ZPsh:"灌木",LOch:"草车",LOhb:"干草",LOsp:"路牌",YOec:"空箱",
             Kwal:"王城胸墙",Ktwr:"蓝顶塔楼",Karc:"日辉门楼",Krow:"联排民居",Kshp:"蓝白摊位",Kstp:"王阶",Ksun:"日轮石盘",
             Kcit:"王宫正殿",Kdrm:"战鼓",Kpit:"部落围炉",Kgrv:"冥拱门",Krug:"战纹毯",
             Kpal:"尖木寨墙",Ktus:"巨牙门",Klod:"红帐",Kbar:"物资堆",Kfns:"骨栅栏",Kobl:"魂晶塔",Ktom:"陵寝",Ksig:"魂阵",
             Qsrk:"覆雪岩",Qmrk:"苔岩",Qbsh:"雪灌木",Qflw:"野花",Qlog:"树桩",
             Jbas:"石柱基座",Jcol:"柱身节段",Jcap:"柱头",Jbrk:"断柱头",Jarc:"石拱券",Jfal:"倒伏柱段",
             Jlin:"花纹横梁",Jtab:"日纹碑",Jsun:"悬日轮",Jurn:"陶罐",Jivy:"垂藤",Jfrn:"蕨叶",
             Jtre:"古榕",Jblk:"石砌块",Jrbl:"破石",Jpav:"铺地残板",
             Fcrg:"倾斜岩壁",Fgem:"王冠冰晶",Ffin:"弯尖冰冠",Fgrs:"雪地枯草",Fped:"嵌金冰座",Fhex:"六瓣冰盘",Fwal:"覆雪矮墙",Fpos:"方形桥柱",
             Fbal:"雪栏",Fstr:"长石阶",Fway:"石桥面",Ffir:"覆雪冷杉",Frok:"积雪岩壁",
             Fsno:"风积雪",Fshd:"碎冰簇",Fcol:"冰纹柱",Ffal:"倒伏冰柱",Flin:"雪顶横梁",
             Ften:"探险帐篷",Fban:"冰原旗",Fbra:"铜火盆",Fflo:"小浮冰"};
const tiles={Wsnw:"冬季积雪",Wsng:"融雪草地",Nsnr:"岩雪",Nsnw:"北境积雪",Wrok:"冬岩",Nrck:"北境岩石",
             Ywmb:"白大理石",Yblm:"黑大理石",Yrtl:"圆地砖",Ysqd:"方地砖",Vcbp:"鹅卵石",Vrck:"村落岩石",
             Ddkr:"洞穴暗岩",Lgrs:"草地",Lgrd:"深草",Ldrg:"草泥",Ldrt:"泥地",Ldro:"粗土",Lrok:"岩石"};
const modes = {terrain:"地貌",overview:"俯瞰",tiles:"地砖",height:"等高线",slope:"坡度",pathing:"通行",shadow:"阴影",perspective:"立体"};
const legends = {terrain:"北 ↑　拖动节点编辑", tiles:"1.27a 地砖均色 · 粉色未采样",
                 overview:"北 ↑　林冠与建筑为示意 · 通行看 WPM",
                 height:"每 128 码一条等高线", slope:"绿 可走 · 黄 临界 · 红 陡坡",
                 pathing:"绿 可走 · 深灰 阻挡", shadow:"深色为 SHD 烘焙阴影", perspective:"立体示意 · 高度放大"};
const fields = {id:"标识", label:"区域名", height:"高度", noise:"起伏", scale:"噪声尺度", jitter:"边缘扰动",
                step:"台阶高度", level:"水位", depth:"水深", width:"宽度", feather:"过渡距离",
                angle:"旋转角度", density:"密度", spacing:"间距", cluster:"成簇尺度", limit:"数量上限",
                clear:"留空半径", tile:"地砖",shoulder:"路肩"};
let bp, data, tab="layers", index=0, mode="terrain", rev=0, timer, drag;
let hasDistrict=false,library={},bundled=new Set(),member=0;
const picked=new Set();
const cameraLabels={castle:"王城内堡",gate:"南门与市集",market:"西市",orc:"兽族主厅",orcgate:"巨牙门",undead:"亡灵主城",shrine:"魂阵",crypt:"墓园"};
const oblique=()=>["perspective","district","concept"].includes(mode);
let localArt;
function showConcept() {
  const active=mode==="concept";
  $("conceptControls").hidden=!active;
  const art=$("conceptArt");
  const src=localArt || (bp.concept?.key==="frozen_crown"?"/concepts/frozen_crown.png":null);
  if(active && src && art.getAttribute("src")!==src) art.src=src;
  $("split").disabled=!src;
  art.hidden=!active || !src;
  $("splitLine").hidden=art.hidden || ["0","100"].includes($("split").value);
  $("map").style.setProperty("--split",$("split").value+"%");
}
$("split").oninput=showConcept;
$("pickArt").onclick=()=>$("artFile").click();
$("artFile").onchange=async e=>{
  const file=e.target.files[0];
  if(!file)return;
  const url=URL.createObjectURL(file), image=new Image();
  e.target.value="";
  try {
    image.src=url;
    await image.decode();
    if(image.naturalWidth!==image.naturalHeight)throw Error("请选正方形参考图，以免拉伸");
    if(localArt)URL.revokeObjectURL(localArt);
    localArt=url;
    showConcept();
  } catch(error){URL.revokeObjectURL(url);alert(error.message);}
};
$("blockout").onclick=()=>{
  const active=$("blockout").classList.toggle("active");
  $("blockout").setAttribute("aria-pressed",String(active));
  render();
};
for(const k of ["districtView","pitch","span"]) $(k).onchange=()=>{fit();render();};
$("grounded").onclick=()=>{
  const active=$("grounded").classList.toggle("active");
  $("grounded").setAttribute("aria-pressed",String(active));
  $("grounded").textContent=active?"恢复组合高度":"全部贴地对照";
  render();
};
let zoom=1, pan=[0,0], historyBack=[], historyNext=[];
const current = () => bp[tab][index];
const state = () => JSON.stringify({bp,tab,index});
function remember(before) {
  if (before === state()) return;
  historyBack.push(before);
  if (historyBack.length > 60) historyBack.shift();
  historyNext = [];
  refresh();
}
function edit(action) {
  const before = state();
  action();
  remember(before);
}
function restore(from, to) {
  if (!from.length) return;
  to.push(state());
  ({bp,tab,index} = JSON.parse(from.pop()));
  refresh(true);
}
function select(group, i) {
  const change=group!==tab;
  if(change) picked.clear();
  tab=group;
  index=i;
  member=0;
  if(tab==="props")$("districtView").selectedIndex=-1;
  controls(true);
  handles();
  if(change || mode==="district" || tab==="props") render();
}
function layerList(scroll) {
  const list=$("list"), offset=list.scrollTop;
  list.replaceChildren();
  bp[tab].forEach((l,i) => {
    const el = node("div", "", "item"+(index===i?" active":"")+(l.enabled===false?" off":""));
    if (tab==="layers") {
      const eye=button(l.enabled===false?"○":"●", () => edit(()=>l.enabled=l.enabled===false), "eye");
      eye.title=l.enabled===false?"启用图层":"停用图层";
      el.append(eye);
    }
    if(tab==="props" && l.id && !Object.hasOwn(buildings,l.id)) {
      const box=node("input","");
      box.type="checkbox"; box.checked=picked.has(i);
      box.setAttribute("aria-label","勾选第 "+(i+1)+" 件");
      box.onchange=()=>{if(box.checked)picked.add(i);else picked.delete(i);countPicked();};
      el.append(box);
    }
    const name=tab==="props"?(i+1)+" "+(l.assembly||props[l.id]):l.label || l.id;
    const desc=l.assembly?(bp.assemblies[l.assembly].length+" 件"):ops[l.op]||l.id;
    el.append(button(name, () => select(tab,i), "pick"), node("small", desc));
    list.append(el);
  });
  list.scrollTop=offset;
  if (scroll) list.children[index]?.scrollIntoView({block:"nearest"});
}
function countPicked() {
  $("group").textContent="组合 "+picked.size;
  $("group").disabled=picked.size<2;
}
function propMenu() {
  $("assemble").hidden=tab!=="props";
  if(tab!=="props")return;
  countPicked();
  const select=$("kind"), saved=select.value;
  select.replaceChildren();
  const options={...library,...bp.assemblies};
  for(const name of Object.keys(options))select.add(new Option("组合 · "+name,"@"+name));
  for(const [key,title] of Object.entries(props))select.add(new Option(title+" · "+key,key));
  if([...select.options].some(o=>o.value===saved))select.value=saved;
}
$("group").onclick=()=>{
  const name=$("groupName").value.trim();
  if(!name || Object.hasOwn(bp.assemblies||{},name) || Object.hasOwn(library,name)) {
    $("groupName").setCustomValidity("请填写未使用的组合名称");
    $("groupName").reportValidity();return;
  }
  const indices=[...picked].sort((a,b)=>a-b);
  const centre=bp.props[indices[0]].at;
  const parts=indices.map(i=>{
    const p=bp.props[i];
    return {...p,at:p.at.map((v,j)=>v-centre[j]),ground:true};
  });
  edit(()=>{
    bp.assemblies={...bp.assemblies,[name]:parts};
    index=indices[0];member=0;
    bp.props=bp.props.filter((_,i)=>!picked.has(i));
    bp.props.splice(index,0,{assembly:name,at:[...centre]});
    $("groupName").value="";
  });
};
$("groupName").oninput=()=>$("groupName").setCustomValidity("");
function toggleFor(title,checked,apply) {
  const label=node("label",title),el=node("input","");
  el.type="checkbox"; el.checked=checked;
  el.onchange=()=>edit(()=>apply(el.checked));
  label.append(el);$("fields").append(label);
}
function placementFields(p,local=false) {
  const building=Object.hasOwn(buildings,p.id);
  const prefix=local?"成员":"";
  p.at.forEach((v,i)=>inputFor("at",v,prefix+(i===0?"位置 X":"位置 Y"),n=>p.at[i]=n));
  inputFor("angle",p.angle??(building?270:0),prefix+"旋转角度",v=>p.angle=v);
  inputFor("scale",p.scale??1,prefix+"整体缩放",v=>p.scale=v);
  if(building) return;
  inputFor("dz",p.dz??0,prefix+"升降",v=>p.dz=v);
  if(p.assembly)return;
  toggleFor(prefix+"独立高度缩放",p.scaleZ!==undefined,v=>{
    if(v)p.scaleZ=p.scale??1;else delete p.scaleZ;
  });
  if(p.scaleZ!==undefined)inputFor("scaleZ",p.scaleZ,prefix+"高度缩放",v=>p.scaleZ=v);
  if(local)toggleFor("单独贴地",!!p.ground,v=>p.ground=v);
  if(bundled.has(p.id)) toggleFor("取消此件阻挡",p.blocking===false,v=>{
    if(v)p.blocking=false;else delete p.blocking;
  });
}
async function splitAssembly() {
  const id=rev,i=index;
  try {
    const flat=await (await api("/ungroup",{blueprint:bp,index:i})).json();
    if(rev===id && index===i && tab==="props")edit(()=>bp.props.splice(i,1,...flat));
  } catch(e) {showError(e.message);}
}
function propFields(l) {
  $("heading").textContent=l.assembly||props[l.id]||l.id;
  placementFields(l);
  const actions=node("div","","actions");
  actions.append(button("复制摆件",()=>edit(()=>{
    const copy=structuredClone(l);copy.at[0]+=256;index=bp.props.push(copy)-1;
    requestAnimationFrame(()=>layerList(true));
  })));
  $("fields").append(actions);
  if(!l.assembly) {
    $("fields").append(node("p","左侧勾选多个单件即可组合。首件作中心，初始保留各自贴地高度。"));
    return;
  }
  actions.append(button("拆成单件",splitAssembly));
  const parts=bp.assemblies[l.assembly];
  member=Math.min(member,parts.length-1);
  const label=node("label","成员","parts"),list=node("select","");
  list.setAttribute("aria-label","成员");
  parts.forEach((p,i)=>list.add(new Option((i+1)+" · "+props[p.id],i)));
  list.selectedIndex=member;list.onchange=()=>{member=list.selectedIndex;controls();handles();};
  label.append(list);$("fields").append(label);
  const copies=bp.props.filter(p=>p.assembly===l.assembly).length;
  $("fields").append(node("p","编辑成员会更新同名的 "+copies+" 组。仅改这一处请先拆开。升降正值抬高，负值下沉。"));
  placementFields(parts[member],true);
}
function inputFor(key,value,title,apply) {
  const label=node("label",title);
  const ground=key==="tile"||key==="shoulder";
  const el=node(ground?"select":"input","");
  if (ground) bp.grid.ground_tiles.forEach(t=>el.add(new Option(tiles[t]?tiles[t]+" · "+t:t,t)));
  else if (typeof value==="number") { el.type="number"; el.step="any"; }
  el.value=typeof value==="number"?Number(value.toFixed(6)):value;
  el.onchange=()=>{
    if (el.value.trim()==="") { el.value=value; return; }
    edit(()=>apply(typeof value==="number"?Number(el.value):el.value));
  };
  label.append(el);
  $("fields").append(label);
}
function controls(scroll=false) {
  $("name").textContent=bp.name+"  /  "+bp.grid.cells+" × "+bp.grid.cells;
  $("compact").checked=!!bp.compact;
  for(const key of ["assetsKiB","zipKiB"])$(key).value=bp.budget?.[key]??"";
  $("export").title=bp.compact?"导出可编辑蓝图和原生地形，预览图单独保留":"包含六张检查图，可勾选精简导出缩小体积";
  $("shadow").textContent=bp.shadows==="off"?"接地阴影 关":"接地阴影 开";
  $("lite").disabled=bp.quality==="lite";
  $("lite").textContent=bp.quality==="lite"?"已减载":"转低负载";
  $("undo").disabled=!historyBack.length;
  $("redo").disabled=!historyNext.length;
  $("up").disabled=index<=0;
  $("down").disabled=index>=bp[tab].length-1;
  $("remove").disabled=$("raw").disabled=!current();
  $("preset").hidden=tab!=="layers";
  $("kind").hidden=tab!=="props";
  propMenu();
  for(const key of ["layers","regions","props"]) {
    $(key).classList.toggle("active",tab===key);
    $(key).textContent=({layers:"图层 ",regions:"区域 ",props:"摆件 "})[key]+bp[key].length;
  }
  layerList(scroll);
  for (const key of ["from","to"]) {
    const el=$(key), prev=el.value;
    el.replaceChildren(...bp.regions.map(r=>new Option(r.label||r.id,r.id)));
    if(bp.regions.some(r=>r.id===prev)) el.value=prev;
    else if(key==="to" && bp.regions.length>1) el.selectedIndex=1;
  }
  $("connect").hidden=bp.regions.length<2;
  $("fields").replaceChildren();
  const l=current();
  $("heading").textContent=l?.label || l?.id || "尚未选择";
  if (!l) return;
  if(tab==="props") {
    propFields(l);
    return;
  }
  for(const [key,title] of Object.entries(fields)) {
    if (l[key]===undefined) continue;
    inputFor(key,l[key],title,v=>{
      if(tab==="regions" && key==="id") {
        for(const rule of ["routes","separate"]) {
          for(const pair of bp[rule]||[]) pair.forEach((s,i)=>{if(s===l.id) pair[i]=v;});
        }
      }
      l[key]=v;
    });
  }
  for(const [key,titles] of [["center",["中心 X","中心 Y"]],["size",["横向尺寸","纵向尺寸"]]]) {
    if(l[key]) titles.forEach((text,i)=>inputFor(key,l[key][i],text,v=>l[key][i]=v));
  }
  if(l.points) $("fields").append(node("p","双击地图追加节点。按住 Shift 点击节点可删除。"));
  if(l.op==="reserve")toggleFor("仅低负载版留白",l.liteOnly===true,v=>l.liteOnly=v);
  if(l.shape==="path") {
    if(l.op==="road") inputFor("verge",l.verge??0,"单侧路基外扩",v=>l.verge=v);
    $("fields").append(button(l.widths?"统一为首点宽度":"按节点调宽",()=>edit(()=>{
      if(l.widths) {
        l.width=l.widths[0];
        delete l.widths;
      } else {
        l.widths=l.points.map(()=>l.width);
        delete l.width;
      }
    })));
    if(l.widths) $("fields").append(node("p","虚线圆表示节点全宽，不含过渡带。"));
    l.points.forEach((_,i)=>{
      const title="节点 "+(i+1);
      if(l.widths) inputFor("width",l.widths[i],title+" 宽度",v=>l.widths[i]=v);
      if(l.heights) inputFor("z",l.heights[i],title+" 高度",v=>l.heights[i]=v);
    });
  }
}
function refresh(scroll=false) {
  picked.clear();
  controls(scroll);
  render();
}
function showError(msg) {
  $("status").textContent="未更新";
  $("issues").textContent=msg;
  $("gate").textContent="请修正";
  $("export").disabled=true;
  $("stats").textContent="";
  $("routes").replaceChildren();
}
async function api(url, body) {
  const r=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(!r.ok) throw Error((await r.json()).error || "请求失败");
  return r;
}
function render() {
  clearTimeout(timer);
  const id=++rev;
  $("status").textContent="计算中…";
  $("gate").textContent="检查中";
  $("routes").replaceChildren();
  $("issues").textContent="";
  $("assetSize").textContent="";
  $("assetFiles").textContent="";
  $("export").disabled=true;
  const keys=Object.keys(bp.views||{});
  const canView=hasDistrict || (bp.props.every(p=>p.assembly?
    bp.assemblies[p.assembly].every(part=>bundled.has(part.id)):bundled.has(p.id)) &&
    bp.layers.every(l=>l.op!=="scatter"||l.enabled===false||l.kinds.every(k=>bundled.has(k))));
  if(tab==="props" && current())keys.unshift("@selected");
  const available=canView && keys.length;
  if(!available && mode==="district") mode="terrain";
  const selector=$("districtView"),saved=selector.value;
  selector.replaceChildren(...keys.map(k=>new Option(
    k==="@selected"?"选中摆件":bp.regions.find(r=>r.id===k)?.label || cameraLabels[k] || k,k)));
  if(keys.includes(saved))selector.value=saved;
  $("districtControls").hidden=mode!=="district";
  showConcept();
  $("legend").textContent=mode==="district"?(hasDistrict?"本机模型 · 省略粒子与水面":"构件实模 · 地表与水面为示意"):legends[mode];
  const blockout=mode==="concept" && (!canView || $("blockout").classList.contains("active"));
  $("blockout").disabled=!canView;
  if(mode==="concept")$("legend").textContent=blockout?"地形底稿 · 隐藏摆件，通行检查仍按原图":"同机位 · 构件实模，光照与地表为示意";
  const grounded=mode==="district" && $("grounded").classList.contains("active");
  if(grounded) $("legend").textContent="贴地对照 · 不改变导出";
  const choices={...modes,...(available?{district:"近景"}:{}),concept:"概念对照"};
  $("modes").replaceChildren(...Object.entries(choices).map(([key,title])=>button(title,()=>{
    mode=key; fit(); render();
  },key===mode?"active":"")));
  handles();
  timer=setTimeout(async()=>{
    try {
      const centre=selector.value==="@selected"?current()?.at:undefined;
      const result=await (await api("/preview",{blueprint:bp,mode,view:selector.value,centre,grounded,blockout,
        pitch:Number($("pitch").value),span:Number($("span").value)})).json();
      if(id!==rev) return;
      data=result;
      data.mask=atob(data.pathing);
      $("image").src="data:image/png;base64,"+data.image;
      const r=data.report;
      $("gate").textContent=r.issues.length?"未通过":"通过";
      const supports=r.support_warnings;
      $("issues").textContent=r.issues.concat(supports.length?[
        "疑似悬空 "+supports.length+" 件，建议近景复核",
        ...supports.slice(0,4).map(p=>p.id+" ("+p.x+", "+p.y+") 底高 "+p.bottom)]:[]).join("\n");
      $("stats").textContent="高度 "+r.height.join(" ~ ")+" · 可走 "+r.walkable_pct+"% · 半径 "+r.radius+
        "\n摆件 "+r.props+" · 建筑 "+r.buildings+" · 树 "+r.trees+" · 陡坡 "+r.steep_props+
        "\n组合 "+r.assemblies+" · 抬高 "+r.raised+" · 下沉 "+r.sunk+
        "\n局部峰值 "+r.peak_props+" 件 · "+r.peak_triangles+" 三角面";
      $("stats").title="按 3072 × 2304 码窗口估算摆件负载。实际帧率需在游戏内测量。";
      if(r.assets){
        const a=r.assets, kib=n=>(n/1024).toFixed(1);
        $("assetSize").textContent="资源 "+kib(a.total_bytes)+" KiB　模型 "+kib(a.model_bytes)+" · 贴图 "+kib(a.texture_bytes);
        $("assetFiles").textContent=Object.entries(a.files).map(([path,bytes])=>kib(bytes)+" KiB　"+path).join("\n");
      } else $("assetFiles").textContent="开启精简导出或设置资源上限，可查看实测体积。";
      $("routes").replaceChildren();
      const label=key=>bp.regions.find(p=>p.id===key)?.label||key;
      for(const row of r.routes) {
        const el=node("div",(row.ok?"✓ ":"× ")+label(row.start)+" → "+label(row.end),row.ok?"ok":"bad");
        const remove=button("×",()=>edit(()=>{
          const group=bp[row.rule];
          const pos=group.findIndex(([a,b])=>a===row.start && b===row.end);
          if(pos>=0)group.splice(pos,1);
        }));
        remove.title="删除约束";
        el.prepend(remove);
        el.append(node("span",row.rule==="separate"?"隔离":row.length??"中断"));
        $("routes").append(el);
      }
      $("export").disabled=!!r.issues.length;
      $("status").textContent="预览已更新";
      layout();
    } catch(e) { if(id===rev) showError(e.message); }
  },100);
}
function layout() {
  const aspect=mode==="district"? .58 : mode==="perspective"? .70 : 1;
  const w=Math.min($("stage").clientWidth-24,($("stage").clientHeight-24)/aspect)*zoom;
  Object.assign($("map").style,{width:w+"px",height:w*aspect+"px",transform:"translate("+pan[0]+"px,"+pan[1]+"px)"});
  $("fit").textContent=Math.round(zoom*100)+"%";
  handles();
}
function fit() { zoom=1; pan=[0,0]; layout(); }
function magnify(factor) { zoom=Math.max(.5,Math.min(5,zoom*factor)); layout(); }
function handles() {
  const svg=$("handles");
  svg.replaceChildren();
  if(!bp||oblique()) return;
  const span=bp.grid.cells*128,w=$("map").clientWidth, s=w/span;
  const project=([x,y])=>[w/2+x*s,w/2-y*s];
  const l=current();
  const nodes=l?.widths && l.enabled!==false ? l.points.map(project) : null;
  function shape(name,attrs,text="") {
    const el=document.createElementNS("http://www.w3.org/2000/svg",name);
    for(const k in attrs) el.setAttribute(k,attrs[k]);
    el.textContent=text; svg.append(el);
  }
  bp.regions.forEach((r,i)=>{
    if(r.marker===false && tab!=="regions")return;
    const [x,y]=project(r.center);
    // A region and a bridge control point can share one world coordinate.
    if(nodes?.some(([u,v])=>Math.abs(x-u)<44 && Math.abs(y-v)<32)) return;
    shape("circle",{cx:x,cy:y,r:4.5,class:"marker","data-region":i});
    shape("text",{x,y:y-11,"text-anchor":"middle"},r.label||r.id);
  });
  if(!l || l.enabled===false) return;
  if(l.assembly) {
    const a=(l.angle||0)*Math.PI/180,c=Math.cos(a)*(l.scale||1),d=Math.sin(a)*(l.scale||1);
    bp.assemblies[l.assembly].forEach((part,i)=>{
      const [u,v]=part.at;
      const [cx,cy]=project([l.at[0]+c*u-d*v,l.at[1]+d*u+c*v]);
      shape("circle",{cx,cy,r:i===member?5:3,class:i===member?"member chosen":"member","data-member":i});
    });
  }
  const line={fill:"none",stroke:"#fff4cd","stroke-width":2,"stroke-dasharray":"5 4"};
  if(l.center && l.size) {
    const [cx,cy]=project(l.center), [a,b]=l.size.map(x=>x*s);
    line.transform="rotate("+(-(l.angle||0))+" "+cx+" "+cy+")";
    if(l.shape==="ellipse") shape("ellipse",{...line,cx,cy,rx:a/2,ry:b/2});
    else shape("rect",{...line,x:cx-a/2,y:cy-b/2,width:a,height:b});
  }
  if(l.points) shape(l.shape==="polygon"?"polygon":"polyline",{...line,points:l.points.map(project).join(" ")});
  const points=l.points||(l.center?[l.center]:l.at?[l.at]:[]);
  nodes?.forEach(([cx,cy],i)=>{
    const r=l.widths[i]*s/2;
    if(r>0) shape("circle",{cx,cy,r,class:"width-ring"});
  });
  points.forEach((p,i)=>{
    const [cx,cy]=project(p);
    shape("circle",{cx,cy,r:nodes?4:6,"data-point":i});
    if(nodes) {
      // Stagger numbers across the normal so short segments stay draggable.
      const [ax,ay]=nodes[i-1]||nodes[i], [bx,by]=nodes[i+1]||nodes[i];
      const dx=bx-ax,dy=by-ay,n=Math.hypot(dx,dy);
      const offset=(i%2?-1:1)*Math.max(14,Math.min(26,l.widths[i]*s/2+8));
      const x=cx+(n?dy/n:1)*offset, y=cy-(n?dx/n:0)*offset;
      // Watercourses often extend one or two cells past the map boundary.
      const inset=v=>Math.max(10,Math.min(w-10,v));
      shape("text",{x:inset(x),y:inset(y),class:"point-index"},String(i+1));
    }
  });
}
function world(e) {
  const rect=$("map").getBoundingClientRect(), span=bp.grid.cells*128;
  return [Math.round(((e.clientX-rect.left)/rect.width-.5)*span),Math.round((.5-(e.clientY-rect.top)/rect.height)*span)];
}
const stage=$("stage");
stage.onwheel=e=>{e.preventDefault();magnify(e.deltaY<0?1.15:1/1.15);};
stage.onpointerdown=e=>{
  if(!bp||e.target.closest("#zoom")) return;
  if(e.target.dataset.member!==undefined) {
    member=Number(e.target.dataset.member); controls(); handles(); return;
  }
  const region=e.target.dataset.region, point=e.target.dataset.point;
  if(region!==undefined) {select("regions",Number(region));return;}
  if(e.shiftKey && point!==undefined && current().points) {
    const l=current();
    if(l.points.length>(l.shape==="polygon"?3:2)) edit(()=>{
      l.points.splice(point,1);
      l.heights?.splice(point,1);
      l.widths?.splice(point,1);
    });
    return;
  }
  stage.setPointerCapture(e.pointerId);
  drag={before:state(),point,x:e.clientX-pan[0],y:e.clientY-pan[1]};
};
stage.onpointermove=e=>{
  if(!bp) return;
  const [x,y]=world(e);
  if(drag) {
    if(drag.point!==undefined) {
      if(current().points) current().points[drag.point]=[x,y];
      else if(current().at) current().at=[x,y];
      else current().center=[x,y];
      handles();
    } else {pan=[e.clientX-drag.x,e.clientY-drag.y];layout();}
  }
  if(oblique()||!data) { $("coords").textContent="滚轮缩放 · 拖动平移";return; }
  const n=data.report.cells,u=(x+n*64)/128,v=(y+n*64)/128;
  if(u<0||v<0||u>=n||v>=n) return;
  const h=data.elevation[Math.round(v)][Math.round(u)];
  const flags=data.mask.charCodeAt(Math.floor(v*4)*n*4+Math.floor(u*4));
  const walk=(flags&2)===0;
  $("coords").textContent="X "+x+"   Y "+y+"   最近顶点 Z "+h+" · "+bp.grid.ground_tiles[data.tiles[Math.floor(v)][Math.floor(u)]]+((flags&32)?" · 腐地":"")+" · "+(walk?"可走":"阻挡");
};
stage.onpointerup=stage.onpointercancel=()=>{if(drag) remember(drag.before);drag=null;};
stage.ondblclick=e=>{
  const l=current();
  if(!l?.points||oblique()||e.target.closest("#zoom")||e.target.dataset.point!==undefined) return;
  edit(()=>{
    l.points.push(world(e));
    l.heights?.push(l.heights.at(-1));
    l.widths?.push(l.widths.at(-1));
  });
};
$("shadow").onclick=()=>edit(()=>bp.shadows=bp.shadows==="off"?"contact":"off");
$("compact").onchange=()=>edit(()=>bp.compact=$("compact").checked);
for(const key of ["assetsKiB","zipKiB"])$(key).onchange=()=>{
  const input=$(key);
  if(!input.reportValidity())return;
  edit(()=>{
    if(input.value===""){if(bp.budget)delete bp.budget[key];}
    else {bp.budget??={};bp.budget[key]=Number(input.value);}
  });
};
$("lite").title="保留手动摆件，减少自动散布并关闭接地阴影，可撤销";
$("lite").onclick=async()=>{
  const id=rev;
  try {
    const next=await (await api("/lite",{blueprint:bp})).json();
    if(id===rev) edit(()=>bp=next);
  } catch(e) {showError(e.message);}
};
$("new").onclick=()=>edit(()=>{
  if(localArt){URL.revokeObjectURL(localArt);localArt=null;}
  bp={format:"rpg-v1",name:"新建地形",seed:1,grid:{...bp.grid,height:0},radius:32,compact:true,
      layers:[],props:[],regions:[],routes:[],separate:[]};
  index=0; tab="layers"; mode="terrain"; fit();
});
function connect(rule) {
  const a=$("from").value, b=$("to").value;
  if(a===b) return;
  edit(()=>{
    for(const key of ["routes","separate"]) {
      bp[key]=(bp[key]||[]).filter(pair=>!(pair.includes(a)&&pair.includes(b)));
    }
    bp[rule].push([a,b]);
  });
}
$("link").onclick=()=>connect("routes");
$("isolate").onclick=()=>connect("separate");
$("add").onclick=()=>edit(()=>{
  const op=$("preset").value, ground=bp.grid.ground_tiles[0];
  const oval={shape:"ellipse",center:[0,0],size:[1280,1024]};
  const templates={raise:{...oval,height:230,feather:720},level:{...oval,height:64,feather:384},
    terrace:{...oval,step:128,feather:256},paint:{...oval,tile:ground},
    water:{...oval,level:0,depth:128,feather:256},block:{...oval},reserve:{...oval},
    polygon:{shape:"polygon",points:[[-800,-680],[800,-680],[0,820]],height:128,feather:384,tile:ground},
    river:{shape:"path",points:[[-1024,0],[1024,0]],level:0,depth:128,width:512,feather:256,smooth:true},
    road:{shape:"path",points:[[-1024,0],[1024,0]],heights:[96,96],width:384,feather:320,tile:ground,smooth:true},
    scatter:{...oval,kinds:["LTlt"],density:.8,spacing:240}};
  let id, k=bp[tab].length;
  do { id=(tab==="regions"?"region":ops[op]||op)+"_"+(++k); } while(bp[tab].some(l=>l.id===id));
  const type=({polygon:"level",river:"water"})[op]||op;
  const key=$("kind").value;
  let placement={id:key,at:[0,0],angle:Object.hasOwn(buildings,key)?270:0,scale:1};
  if(tab==="props" && key.startsWith("@")) {
    const name=key.slice(1);
    if(!Object.hasOwn(bp.assemblies||{},name)) bp.assemblies={...bp.assemblies,[name]:structuredClone(library[name])};
    placement={assembly:name,at:[0,0]};
    member=0;
  }
  const item=tab==="props"?placement
            :tab==="regions"?{id,label:id,center:[0,0],size:[384,384]}:{id,op:type,...templates[op]};
  index=bp[tab].push(item)-1;
  if(oblique()) mode="terrain";
  fit();
  requestAnimationFrame(()=>layerList(true));
});
function move(d) {
  edit(()=>{const [l]=bp[tab].splice(index,1); index+=d; bp[tab].splice(index,0,l);});
  layerList(true);
}
$("up").onclick=()=>move(-1);
$("down").onclick=()=>move(1);
$("remove").onclick=()=>edit(()=>{
  const [l]=bp[tab].splice(index,1);
  if(tab==="regions") for(const key of ["routes","separate"]) if(bp[key]) bp[key]=bp[key].filter(a=>!a.includes(l.id));
  index=Math.max(0,index-1);
});
$("undo").onclick=()=>restore(historyBack,historyNext);
$("redo").onclick=()=>restore(historyNext,historyBack);
$("layers").onclick=()=>select("layers",0);
$("regions").onclick=()=>select("regions",0);
$("props").onclick=()=>select("props",0);
$("fit").onclick=fit;
$("plus").onclick=()=>magnify(1.2);
$("minus").onclick=()=>magnify(1/1.2);
document.onkeydown=e=>{
  if(e.ctrlKey && !e.target.matches("input,textarea") && ["z","y"].includes(e.key)) {
    e.preventDefault(); $(e.key==="z"?"undo":"redo").click();
  }
};
async function importData(value, all) {
  const next=structuredClone(all?value:bp);
  if(!all)next[tab][index]=value;
  await api("/preview",{blueprint:next,mode:"pathing"});
  next.props??=[];
  if(all && localArt){URL.revokeObjectURL(localArt);localArt=null;}
  edit(()=>{bp=next;if(all){tab="layers";index=0;fit();}});
}
function jsonDialog(all) {
  $("title").textContent=all?"完整蓝图":"编辑选中项目";
  $("json").value=JSON.stringify(all?bp:current(),null,2);
  $("err").textContent="";
  $("dialog").showModal();
  $("apply").onclick=async()=>{
    try {await importData(JSON.parse($("json").value),all);$("dialog").close();}
    catch(e){$("err").textContent=e.message;}
  };
}
$("all").onclick=()=>jsonDialog(true);
$("raw").onclick=()=>jsonDialog(false);
$("cancel").onclick=()=>$("dialog").close();
$("load").onclick=()=>$("file").click();
$("file").onchange=async e=>{
  const file=e.target.files[0];
  if(!file) return;
  try {await importData(JSON.parse(await file.text()),true);}
  catch(err){alert(err.message);}
  e.target.value="";
};
function download(blob,name) {
  const a=document.createElement("a"); a.href=URL.createObjectURL(blob); a.download=name; a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
$("save").onclick=()=>download(new Blob([JSON.stringify(bp,null,2)],{type:"application/json"}),"blueprint.json");
$("export").onclick=async()=>{
  const id=rev;
  $("export").disabled=true;
  try {
    const response=await api("/export",{blueprint:bp});
    const archive=await response.blob();
    if(rev!==id)return;
    download(archive,"terrain.zip");
    $("status").textContent="已导出 "+(archive.size/1024).toFixed(1)+" KiB";
    $("export").disabled=false;
  } catch(e){if(rev===id)showError(e.message);}
};
for(const [key,title] of Object.entries({...ops,polygon:"多边形",river:"河流"})) $("preset").add(new Option(title,key));
new ResizeObserver(layout).observe(stage);
Promise.all(["/blueprint","/capabilities"].map(path=>fetch(path).then(r=>r.json()))).then(([initial,caps])=>{
  bp=initial; bp.props??=[]; hasDistrict=caps.district; library=caps.assemblies; bundled=new Set(caps.bundled); refresh();
}).catch(e=>showError(e.message));
