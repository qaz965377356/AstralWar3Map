// Native WebGL2 multi-instance Warcraft III 1.27a DX9 renderer.
// Faithfully reproduces all 7 MTLS FilterModes (including FM3 Additive = SRC_COLOR, ONE darkening)
// plus live FM3 -> FM4 AddAlpha A/B override, ground backdrops, and Hero ATCH/CLID/Bone/Backface diagnostics.

import { sampleScalar, sampleVec3 } from "/mdx_scene.js";
import { groundStrip, terrainHeight } from "/fit_replay.js";

const MESH_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNorm;
layout(location = 2) in vec2 aUv;
uniform mat4 uVP;
uniform vec2 uUvOffset;
out vec2 vUv;
out vec3 vNorm;
out vec3 vModelPosition;
void main() {
  vModelPosition = aPos;
  vUv = aUv + uUvOffset;
  vNorm = normalize(aNorm);
  gl_Position = uVP * vec4(aPos, 1.0);
}`;

const MESH_FS = `#version 300 es
precision highp float;
in vec2 vUv;
in vec3 vNorm;
in vec3 vModelPosition;
uniform sampler2D uTex;
uniform vec3 uTint;
uniform float uAlpha;
uniform int uUnshaded;
uniform int uFilterMode;
uniform int uBackfaceDebug;
uniform int uWireOverlay;
out vec4 fragColor;
void main() {
  if (uWireOverlay == 2) {
    vec3 normal = normalize(cross(dFdx(vModelPosition), dFdy(vModelPosition)));
    float light = clamp(dot(normal, normalize(vec3(0.64,-0.38,0.88))) * .51 + .46,.09,.94);
    vec3 diffuse = mix(vec3(.10,.16,.24), vec3(.88,.94,.96), light);
    fragColor = vec4(diffuse, 1.0);
    return;
  }
  if (uWireOverlay == 1) {
    fragColor = vec4(0.35, 0.85, 1.0, 0.45);
    return;
  }
  if (uBackfaceDebug == 1 && !gl_FrontFacing) {
    fragColor = vec4(1.0, 0.12, 0.72, 0.92);
    return;
  }
  vec4 tex = texture(uTex, vUv);
  float alpha = tex.a * uAlpha;
  if (uFilterMode == 1 && alpha < 0.75) discard;
  if (uFilterMode == 3 && uAlpha <= 0.004) discard;
  vec3 rgb = tex.rgb * uTint;
  if (uUnshaded == 0) {
    vec3 ldir = normalize(vec3(0.48, -0.42, 0.77));
    vec3 n = gl_FrontFacing ? normalize(vNorm) : -normalize(vNorm);
    float ndotl = max(dot(n, ldir), 0.0);
    float hemi = 0.44 + 0.68 * ndotl;
    rgb *= min(1.18, hemi);
  }
  // In War3 DX9 FilterMode 3 (Additive), blendFunc(SRC_COLOR, ONE) ignores alpha fade!
  fragColor = vec4(rgb, alpha);
}`;

const PARTICLE_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec2 aUv;
layout(location = 2) in vec4 aColor;
uniform mat4 uVP;
out vec2 vUv;
out vec4 vColor;
void main() {
  vUv = aUv;
  vColor = aColor;
  gl_Position = uVP * vec4(aPos, 1.0);
}`;

const PARTICLE_FS = `#version 300 es
precision highp float;
in vec2 vUv;
in vec4 vColor;
uniform sampler2D uTex;
uniform int uAlphaKey;
out vec4 fragColor;
void main() {
  vec4 tex = texture(uTex, vUv);
  vec4 col = tex * vColor;
  if (uAlphaKey == 1 && col.a < 0.75) discard;
  if (col.a <= 0.004) discard;
  fragColor = col;
}`;

const GROUND_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec3 aPos;
uniform mat4 uVP;
uniform int uSlope;
out vec3 vWorld;
void main() {
  vWorld = vec3(aPos.xy, uSlope == 1 ? aPos.z : 0.0);
  gl_Position = uVP * vec4(vWorld, 1.0);
}`;

const GROUND_FS = `#version 300 es
precision highp float;
in vec3 vWorld;
uniform int uGroundMode; // 0=slate, 1=grass, 2=stone, 3=black, 4=court
uniform sampler2D uCourtAtlas;
uniform highp sampler2D uCourtTiles;
uniform vec2 uCourtOrigin;
uniform int uShowGrid;
out vec4 fragColor;
void main() {
  float dist = length(vWorld.xy);
  float fade = clamp(1.0 - smoothstep(900.0, 2600.0, dist), 0.0, 1.0);
  if (uGroundMode == 3) {
    fragColor = vec4(0.0, 0.0, 0.0, 1.0);
    return;
  }
  vec2 tile = abs(fract(vWorld.xy / 128.0 + 0.5) - 0.5) / max(fwidth(vWorld.xy / 128.0), vec2(0.001));
  float gridLine = 1.0 - clamp(min(tile.x, tile.y), 0.0, 1.0);
  vec3 col;
  if (uGroundMode == 4) {
    vec2 grid = (vWorld.xy - uCourtOrigin) / 128.0;
    vec2 sz = vec2(textureSize(uCourtTiles, 0));
    ivec2 cell = ivec2(mod(floor(grid), sz));
    float idx = floor(texelFetch(uCourtTiles, cell, 0).r * 255.0 + .5);
    vec2 part = vec2(mod(idx, 4.0), floor(idx / 4.0));
    vec2 delta = vec2(grid.x, -grid.y) / vec2(8.0, 4.0);
    vec2 uv = (part + clamp(fract(vec2(grid.x, -grid.y)), .008, .992)) / vec2(8.0, 4.0);
    col = textureGrad(uCourtAtlas, uv, dFdx(delta), dFdy(delta)).rgb;
    fade = 1.0 - smoothstep(2100.0, 3500.0, dist);
  } else if (uGroundMode == 1) {
    float n = sin(vWorld.x * 0.015 + cos(vWorld.y * 0.013)) * 0.5 + cos(vWorld.y * 0.019 - vWorld.x * 0.009) * 0.5;
    col = vec3(0.39, 0.52, 0.25) + vec3(0.04, 0.05, 0.025) * n;
  } else if (uGroundMode == 2) {
    float n = sin(vWorld.x * 0.03) * cos(vWorld.y * 0.03) * 0.025;
    col = vec3(0.56, 0.58, 0.61) + vec3(n);
  } else {
    float n = exp(-dist * dist / 260000.0) * 0.045;
    col = vec3(0.105, 0.125, 0.165) + vec3(n * 0.8, n * 0.9, n * 1.15);
  }
  if (uShowGrid == 1) {
    vec3 gCol = (uGroundMode == 0) ? vec3(0.24, 0.30, 0.42) : vec3(0.16, 0.22, 0.16);
    col = mix(col, gCol, gridLine * 0.38 * fade);
  }
  vec3 horizon = (uGroundMode == 0) ? vec3(0.047, 0.059, 0.086) : (uGroundMode == 1 ? vec3(0.18, 0.24, 0.14) : vec3(0.32, 0.34, 0.38));
  col = mix(horizon, col, fade);
  fragColor = vec4(col, 1.0);
}`;

const LINE_VS = `#version 300 es
precision highp float;
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec4 aColor;
uniform mat4 uVP;
out vec4 vColor;
void main() {
  vColor = aColor;
  gl_Position = uVP * vec4(aPos, 1.0);
}`;

const LINE_FS = `#version 300 es
precision highp float;
in vec4 vColor;
out vec4 fragColor;
void main() {
  fragColor = vColor;
}`;

function compileProgram(gl, vsSrc, fsSrc) {
  const compile = (type, src) => {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      throw new Error(gl.getShaderInfoLog(sh) || "Shader compile failed");
    }
    return sh;
  };
  const prog = gl.createProgram();
  gl.attachShader(prog, compile(gl.VERTEX_SHADER, vsSrc));
  gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, fsSrc));
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    throw new Error(gl.getProgramInfoLog(prog) || "Program link failed");
  }
  return prog;
}

export class WebGLVfxRenderer {
  constructor(canvas) {
    this.canvas = canvas;
    const gl = canvas.getContext("webgl2", { antialias: true, alpha: false, preserveDrawingBuffer: false });
    if (!gl) throw new Error("Browser does not support WebGL2");
    this.gl = gl;

    this.meshProg = compileProgram(gl, MESH_VS, MESH_FS);
    this.partProg = compileProgram(gl, PARTICLE_VS, PARTICLE_FS);
    this.groundProg = compileProgram(gl, GROUND_VS, GROUND_FS);
    this.lineProg = compileProgram(gl, LINE_VS, LINE_FS);

    this.uGround = {
      vp: gl.getUniformLocation(this.groundProg, "uVP"),
      cells: gl.getUniformLocation(this.groundProg, "uCourtTiles"),
      atlas: gl.getUniformLocation(this.groundProg, "uCourtAtlas"),
      origin: gl.getUniformLocation(this.groundProg, "uCourtOrigin"),
      mode: gl.getUniformLocation(this.groundProg, "uGroundMode"),
      grid: gl.getUniformLocation(this.groundProg, "uShowGrid"),
      slope: gl.getUniformLocation(this.groundProg, "uSlope"),
    };
    this.uMesh = {
      vp: gl.getUniformLocation(this.meshProg, "uVP"),
      uvOffset: gl.getUniformLocation(this.meshProg, "uUvOffset"),
      tex: gl.getUniformLocation(this.meshProg, "uTex"),
      tint: gl.getUniformLocation(this.meshProg, "uTint"),
      alpha: gl.getUniformLocation(this.meshProg, "uAlpha"),
      unshaded: gl.getUniformLocation(this.meshProg, "uUnshaded"),
      filterMode: gl.getUniformLocation(this.meshProg, "uFilterMode"),
      backfaceDebug: gl.getUniformLocation(this.meshProg, "uBackfaceDebug"),
      wireOverlay: gl.getUniformLocation(this.meshProg, "uWireOverlay"),
    };
    this.uPart = {
      vp: gl.getUniformLocation(this.partProg, "uVP"),
      tex: gl.getUniformLocation(this.partProg, "uTex"),
      alphaKey: gl.getUniformLocation(this.partProg, "uAlphaKey"),
    };
    this.uLine = {
      vp: gl.getUniformLocation(this.lineProg, "uVP"),
    };

    this.textures = new Map();
    this.whiteTex = this._createSolidTex([255, 255, 255, 255]);

    // Shared ramp geometry. Flatten only when the selected scene is flat.
    this.groundVao = gl.createVertexArray();
    gl.bindVertexArray(this.groundVao);
    const gb = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, gb);
    gl.bufferData(gl.ARRAY_BUFFER, groundStrip(), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);

    // Dynamic buffers for meshes, particles/ribbons, and debug lines
    this.meshVao = gl.createVertexArray();
    gl.bindVertexArray(this.meshVao);
    this.meshPosBuf = gl.createBuffer();
    this.meshNormBuf = gl.createBuffer();
    this.meshUvBuf = gl.createBuffer();
    this.meshIdxBuf = gl.createBuffer();

    this.partVao = gl.createVertexArray();
    gl.bindVertexArray(this.partVao);
    this.partBuf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.partBuf);
    const stride = 9 * 4; // xyz + uv + rgba
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 3, gl.FLOAT, false, stride, 0);
    gl.enableVertexAttribArray(1);
    gl.vertexAttribPointer(1, 2, gl.FLOAT, false, stride, 12);
    gl.enableVertexAttribArray(2);
    gl.vertexAttribPointer(2, 4, gl.FLOAT, false, stride, 20);

    this.lineVao = gl.createVertexArray();
    gl.bindVertexArray(this.lineVao);
    this.lineBuf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.lineBuf);
    const lStride = 7 * 4; // xyz + rgba
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 3, gl.FLOAT, false, lStride, 0);
    gl.enableVertexAttribArray(1);
    gl.vertexAttribPointer(1, 4, gl.FLOAT, false, lStride, 12);

    gl.bindVertexArray(null);
  }

  _createSolidTex(rgba) {
    const gl = this.gl;
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(rgba));
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    return tex;
  }

  ensureTexture(texSpec, bustToken = "") {
    const src = texSpec.source || "";
    const key = `${src}:${texSpec.wrapWidth}:${texSpec.wrapHeight}:${texSpec.replaceableId || 0}:${texSpec.path || ""}:${bustToken}`;
    if (this.textures.has(key)) return this.textures.get(key);
    const gl = this.gl;
    const tex = this._createSolidTex([180, 180, 180, 255]);
    this.textures.set(key, tex);
    if (this.textures.size > 192) {
      const oldest = this.textures.keys().next().value;
      gl.deleteTexture(this.textures.get(oldest));
      this.textures.delete(oldest);
    }

    const query = new URLSearchParams({
      path: texSpec.path || "", repl: texSpec.replaceableId || 0,
      source: src || "project", v: bustToken, format: "mips",
    });
    // Keep authored BLP mipmaps and straight RGB even in transparent texels.
    fetch(`/api/texture?${query}`).then(response => {
      if (!response.ok) throw new Error(`texture HTTP ${response.status}`);
      return response.arrayBuffer();
    }).then(bytes => {
      if (this.textures.get(key) !== tex) return;
      const header = new DataView(bytes);
      let w = header.getUint32(0,true), h = header.getUint32(4,true), pos = 12;
      const count = header.getUint32(8,true);
      gl.bindTexture(gl.TEXTURE_2D, tex);
      for (let i=0; i<count; i++) {
        const pixels = new Uint8Array(bytes, pos, w*h*4);
        gl.texImage2D(gl.TEXTURE_2D, i, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
        pos += pixels.byteLength;
        w = Math.max(1,w>>1);
        h = Math.max(1,h>>1);
      }
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL, count-1);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, texSpec.wrapWidth === false ? gl.CLAMP_TO_EDGE : gl.REPEAT);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, texSpec.wrapHeight === false ? gl.CLAMP_TO_EDGE : gl.REPEAT);
    }).catch(err => console.warn("BLP", texSpec.path, err));
    return tex;
  }

  _applyMtlsBlend(filterMode, shadingFlags, simulateAddAlpha) {
    const gl = this.gl;
    const fm = (simulateAddAlpha && filterMode === 3) ? 4 : filterMode;
    gl.enable(gl.DEPTH_TEST);
    if (fm === 0 || fm === 1) {
      gl.disable(gl.BLEND); // Alpha-tested pixels already passed the discard threshold.
      gl.depthMask(true);
    } else if (fm === 2) {
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.depthMask(false);
    } else if (fm === 3) {
      // Exact War3 1.27a DX9 FilterMode.Additive (3): SRC_COLOR * SRC_COLOR + DST
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_COLOR, gl.ONE);
      gl.depthMask(false);
    } else if (fm === 4) {
      // Exact War3 1.27a DX9 FilterMode.AddAlpha (4): SRC_ALPHA * SRC + DST
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE);
      gl.depthMask(false);
    } else if (fm === 5) {
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.ZERO, gl.SRC_COLOR, gl.ZERO, gl.ONE);
      gl.depthMask(false);
    } else if (fm === 6) {
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.DST_COLOR, gl.SRC_COLOR, gl.ZERO, gl.ONE);
      gl.depthMask(false);
    }
    if (shadingFlags & 0x40) gl.disable(gl.DEPTH_TEST);
    if (shadingFlags & 0x80) gl.depthMask(false);
    if (shadingFlags & 0x10) gl.disable(gl.CULL_FACE);
    else { gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK); }
  }

  async _loadCourt() {
    try {
      const response = await fetch("/api/court");
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "星庭地砖不可用");
      const values = Uint8Array.from(atob(data.cells), c => c.charCodeAt(0));
      if (values.length !== data.width * data.height) throw new Error("invalid terrain tile count");
      const gl = this.gl;
      const tiles = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tiles);
      gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, data.width, data.height, 0, gl.RED, gl.UNSIGNED_BYTE, values);
      gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
      this.court = { tiles, origin: data.origin, path: data.atlas };
    } catch (err) {
      const b = document.querySelector('[data-ground="court"]');
      if (b) { b.title = String(err); b.textContent = "无地砖"; b.disabled = true; }
      console.warn("court", err);
    }
  }

  renderScene(instances, camera, opts) {
    const gl = this.gl;
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(1, Math.floor(this.canvas.clientWidth * dpr));
    const h = Math.max(1, Math.floor(this.canvas.clientHeight * dpr));
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w;
      this.canvas.height = h;
    }
    gl.viewport(0, 0, w, h);

    if (opts.ground === "court" && !this.loadingCourt) this.loadingCourt = this._loadCourt();
    const gMode = opts.ground === "court" && this.court ? 4 : opts.ground === "grass" ? 1 : (opts.ground === "stone" ? 2 : (opts.ground === "black" ? 3 : 0));
    const bgColors = [[0.047, 0.059, 0.086], [0.18, 0.24, 0.14], [0.32, 0.34, 0.38], [0, 0, 0]];
    const bg = bgColors[gMode] || bgColors[0];
    gl.depthMask(true);
    gl.clearColor(bg[0], bg[1], bg[2], 1.0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

    // 1. Ground plane (skip in CAMS 3D portrait mode so portrait background is clean)
    if (!opts.hideGround && gMode !== 3) {
      gl.useProgram(this.groundProg);
      gl.disable(gl.BLEND);
      gl.enable(gl.DEPTH_TEST);
      gl.depthMask(true);
      gl.disable(gl.CULL_FACE);
      gl.uniformMatrix4fv(this.uGround.vp, false, camera.vp);
      gl.uniform1i(this.uGround.mode, gMode);
      if (gMode === 4) {
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, this.ensureTexture({ path: this.court.path }));
        gl.uniform1i(this.uGround.atlas, 0);
        gl.activeTexture(gl.TEXTURE1);
        gl.bindTexture(gl.TEXTURE_2D, this.court.tiles);
        gl.uniform1i(this.uGround.cells, 1);
        gl.uniform2fv(this.uGround.origin, this.court.origin);
        gl.activeTexture(gl.TEXTURE0);
      }
      gl.uniform1i(this.uGround.grid, opts.showGrid ? 1 : 0);
      gl.uniform1i(this.uGround.slope, opts.terrainMode === "slope" ? 1 : 0);
      gl.bindVertexArray(this.groundVao);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 8);
    }

    // 2. Collect mesh draw calls across all SceneInstances in War3 render-pass order:
    // pass 0: Opaque/Transparent (0,1), pass 1: Blend/Modulate (2,5,6), pass 2: Additive/AddAlpha (3,4)
    const meshDraws = [];
    for (const inst of instances) {
      if (!inst.visible) continue;
      const data = inst.runtime.data;
      const seq = inst.currentSeq();
      const s0 = seq.start, s1 = Math.max(s0 + 1, seq.end);
      const tMs = inst.timeMs;
      const gseqs = data.globalSeqs || [];
      const mats = data.materials || [];
      const texs = data.textures || [];
      const txans = data.texAnims || [];

      for (let gi = 0; gi < inst.runtime.geosets.length; gi++) {
        const gs = inst.runtime.geosets[gi];
        const sk = inst.skinnedGeosets[gi];
        const mat = mats[gs.materialId];
        if (!mat) continue;

        const ga = inst.runtime.geoaByGid.get(gs.id);
        let gaAlpha = 1.0;
        let gaColor = [1, 1, 1];
        if (ga) {
          gaAlpha = sampleScalar(ga.kgao, tMs, ga.alpha ?? 1.0, gseqs, s0, s1);
          if (ga.kgac) gaColor = sampleVec3(ga.kgac, tMs, ga.color || [1, 1, 1], gseqs, s0, s1);
          else if (ga.useColor) gaColor = ga.color || [1, 1, 1];
        }
        if (gaAlpha <= 0.004) continue;

        for (const lyr of mat.layers || []) {
          const lAlpha = sampleScalar(lyr.kmta, tMs, lyr.alpha ?? 1.0, gseqs, s0, s1);
          const alpha = gaAlpha * lAlpha;
          if (alpha <= 0.004) continue;
          const tid = Math.round(sampleScalar(lyr.kmtf, tMs, lyr.textureId || 0, gseqs, s0, s1));
          const texSpec = texs[tid];
          if (!texSpec) continue;

          let uvOff = [0, 0];
          if (lyr.tvertexAnimId >= 0 && lyr.tvertexAnimId < txans.length) {
            const tv = sampleVec3(txans[lyr.tvertexAnimId].ktat, tMs, [0, 0, 0], gseqs, s0, s1);
            uvOff = [tv[0], tv[1]];
          }
          const fm = lyr.filterMode;
          // Inspection only. Keep all non-additive surfaces, even flat planes,
          // so an actual mesh can be distinguished from a glowing decal.
          if ((opts.meshView === "surface" || opts.meshView === "clay") && (fm === 3 || fm === 4)) continue;
          if (opts.meshView === "light" && fm !== 3 && fm !== 4) continue;
          const pass = (fm === 0 || fm === 1) ? 0 : ((fm === 2 || fm === 5 || fm === 6) ? 1 : 2);
          meshDraws.push({
            pass,
            prio: mat.priorityPlane || 0,
            gs, sk, lyr, texSpec, uvOff,
            tint: (mat.constantColor || ga) ? gaColor : [1, 1, 1],
            alpha,
            bustToken: opts.bustToken || "",
          });
        }
      }
    }

    meshDraws.sort((a, b) => (a.pass - b.pass) || (a.prio - b.prio));

    gl.useProgram(this.meshProg);
    const {
      vp: uVP, uvOffset: uUvOffset, tex: uTex, tint: uTint, alpha: uAlpha,
      unshaded: uUnshaded, filterMode: uFilterMode, backfaceDebug: uBackfaceDebug, wireOverlay: uWireOverlay,
    } = this.uMesh;
    gl.uniformMatrix4fv(uVP, false, camera.vp);
    gl.uniform1i(uTex, 0);

    gl.bindVertexArray(this.meshVao);
    for (const dc of meshDraws) {
      const fmEff = (opts.simulateAddAlpha && dc.lyr.filterMode === 3) ? 4 : dc.lyr.filterMode;
      this._applyMtlsBlend(dc.lyr.filterMode, dc.lyr.shadingFlags, opts.simulateAddAlpha);
      if (opts.backfaceDebug) gl.disable(gl.CULL_FACE);
      if (opts.meshView === "clay") {
        gl.disable(gl.BLEND);
        gl.disable(gl.CULL_FACE);
        gl.enable(gl.DEPTH_TEST);
        gl.depthMask(true);
      }

      const glTex = this.ensureTexture(dc.texSpec, dc.bustToken);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, glTex);

      gl.bindBuffer(gl.ARRAY_BUFFER, this.meshPosBuf);
      gl.bufferData(gl.ARRAY_BUFFER, dc.sk.verts, gl.DYNAMIC_DRAW);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);

      gl.bindBuffer(gl.ARRAY_BUFFER, this.meshNormBuf);
      gl.bufferData(gl.ARRAY_BUFFER, dc.sk.norms, gl.DYNAMIC_DRAW);
      gl.enableVertexAttribArray(1);
      gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);

      gl.bindBuffer(gl.ARRAY_BUFFER, this.meshUvBuf);
      gl.bufferData(gl.ARRAY_BUFFER, dc.gs.uvs, gl.DYNAMIC_DRAW);
      gl.enableVertexAttribArray(2);
      gl.vertexAttribPointer(2, 2, gl.FLOAT, false, 0, 0);

      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.meshIdxBuf);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, dc.gs.indices, gl.DYNAMIC_DRAW);

      gl.uniform2f(uUvOffset, dc.uvOff[0], dc.uvOff[1]);
      gl.uniform3f(uTint, dc.tint[0], dc.tint[1], dc.tint[2]);
      gl.uniform1f(uAlpha, dc.alpha);
      gl.uniform1i(uUnshaded, (dc.lyr.shadingFlags & 0x01) ? 1 : 0);
      gl.uniform1i(uFilterMode, fmEff);
      gl.uniform1i(uBackfaceDebug, opts.backfaceDebug ? 1 : 0);
      gl.uniform1i(uWireOverlay, opts.meshView === "clay" ? 2 : 0);

      gl.drawElements(gl.TRIANGLES, dc.gs.indices.length, gl.UNSIGNED_SHORT, 0);
    }

    // 3. Ribbons & PRE2 Particles
    if (!["surface","clay"].includes(opts.meshView)) this._renderRibbonsAndParticles(instances, camera, opts);

    // 4. Optional wireframe overlay
    if (opts.showWireframe) {
      this._renderWireframes(instances, camera);
    }

    // 5. Diagnostic lines (Grid ruler, 90u Hero Reference, CLID, BONE, ATCH)
    this._renderDebugLines(instances, camera, opts);

    gl.bindVertexArray(null);
    gl.depthMask(true);
  }

  _renderRibbonsAndParticles(instances, camera, opts) {
    const gl = this.gl;
    gl.useProgram(this.partProg);
    gl.uniformMatrix4fv(this.uPart.vp, false, camera.vp);
    gl.uniform1i(this.uPart.tex, 0);
    const uAlphaKey = this.uPart.alphaKey;
    gl.bindVertexArray(this.partVao);
    gl.disable(gl.CULL_FACE);

    const pushVert = (arr, x, y, z, u, v, r, g, b, a) => {
      arr.push(x, y, z, u, v, r, g, b, a);
    };

    for (const inst of instances) {
      if (!inst.visible) continue;
      const data = inst.runtime.data;
      const mats = data.materials || [];
      const texs = data.textures || [];

      // Ribbons
      const ribbons = data.ribbons || [];
      for (let ri = 0; ri < ribbons.length; ri++) {
        const rb = ribbons[ri];
        const st = inst.ribbonStates[ri];
        if (!st || st.samples.length < 2) continue;
        const mat = mats[rb.materialId];
        if (!mat || !mat.layers || !mat.layers.length) continue;
        const lyr = mat.layers[0];
        const texSpec = texs[lyr.textureId];
        if (!texSpec) continue;

        const verts = [];
        const n = st.samples.length;
        for (let i = 0; i < n - 1; i++) {
          const sA = st.samples[i], sB = st.samples[i + 1];
          if (sB.breakBefore) continue;
          const uA = 1.0 - i / (n - 1), uB = 1.0 - (i + 1) / (n - 1);
          const fA = Math.max(0, 1.0 - sA.age / Math.max(0.05, rb.lifespan || 0.25));
          const fB = Math.max(0, 1.0 - sB.age / Math.max(0.05, rb.lifespan || 0.25));
          const aA = sA.alpha * fA, aB = sB.alpha * fB;
          const cA = sA.color, cB = sB.color;
          pushVert(verts, sA.top[0], sA.top[1], sA.top[2], uA, 0, cA[0], cA[1], cA[2], aA);
          pushVert(verts, sA.bot[0], sA.bot[1], sA.bot[2], uA, 1, cA[0], cA[1], cA[2], aA);
          pushVert(verts, sB.top[0], sB.top[1], sB.top[2], uB, 0, cB[0], cB[1], cB[2], aB);
          pushVert(verts, sB.top[0], sB.top[1], sB.top[2], uB, 0, cB[0], cB[1], cB[2], aB);
          pushVert(verts, sA.bot[0], sA.bot[1], sA.bot[2], uA, 1, cA[0], cA[1], cA[2], aA);
          pushVert(verts, sB.bot[0], sB.bot[1], sB.bot[2], uB, 1, cB[0], cB[1], cB[2], aB);
        }
        if (!verts.length) continue;

        this._applyMtlsBlend(lyr.filterMode, lyr.shadingFlags | 0x10 | 0x80, opts.simulateAddAlpha);
        gl.uniform1i(uAlphaKey, lyr.filterMode === 1 ? 1 : 0);
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, this.ensureTexture(texSpec, opts.bustToken || ""));
        gl.bindBuffer(gl.ARRAY_BUFFER, this.partBuf);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(verts), gl.DYNAMIC_DRAW);
        gl.drawArrays(gl.TRIANGLES, 0, verts.length / 9);
      }

      // PRE2 Particles (note: PRE2 FilterMode 1 = Additive uses SRC_ALPHA, ONE!)
      const emitters = data.emitters || [];
      const pre2Map = { 0: 2, 1: 4, 2: 5, 3: 6, 4: 1 };
      for (let ei = 0; ei < emitters.length; ei++) {
        const em = emitters[ei];
        const st = inst.emitterStates[ei];
        if (!st || !st.particles.length) continue;
        const texSpec = texs[em.textureId];
        if (!texSpec) continue;

        const verts = [];
        const rows = Math.max(1, em.rows || 1);
        const cols = Math.max(1, em.cols || 1);
        const tMid = Math.max(0.01, Math.min(0.99, em.time || 0.5));
        const c1 = em.segmentColors[0], c2 = em.segmentColors[1], c3 = em.segmentColors[2];
        const a1 = em.segmentAlphas[0] / 255, a2 = em.segmentAlphas[1] / 255, a3 = em.segmentAlphas[2] / 255;
        const sc1 = em.segmentScaling[0], sc2 = em.segmentScaling[1], sc3 = em.segmentScaling[2];
        const hUv = em.headUv || [0, 0, 1], hdUv = em.headDecayUv || [0, 0, 1];

        for (const p of st.particles) {
          const uLife = Math.max(0, Math.min(1, p.age / p.life));
          let r, g, b, a, scl, cell;
          if (uLife <= tMid) {
            const f = uLife / tMid;
            r = c1[0] + (c2[0] - c1[0]) * f;
            g = c1[1] + (c2[1] - c1[1]) * f;
            b = c1[2] + (c2[2] - c1[2]) * f;
            a = a1 + (a2 - a1) * f;
            scl = sc1 + (sc2 - sc1) * f;
            cell = Math.round(hUv[0] + (hUv[1] - hUv[0]) * f);
          } else {
            const f = (uLife - tMid) / (1 - tMid);
            r = c2[0] + (c3[0] - c2[0]) * f;
            g = c2[1] + (c3[1] - c2[1]) * f;
            b = c2[2] + (c3[2] - c2[2]) * f;
            a = a2 + (a3 - a2) * f;
            scl = sc2 + (sc3 - sc2) * f;
            cell = Math.round(hdUv[0] + (hdUv[1] - hdUv[0]) * f);
          }
          if (a <= 0.008 || scl <= 0.1) continue;
          cell = Math.max(0, Math.min(rows * cols - 1, cell));
          const colIdx = cell % cols, rowIdx = Math.floor(cell / cols);
          const u0 = colIdx / cols, u1 = (colIdx + 1) / cols;
          const v0 = rowIdx / rows, v1 = (rowIdx + 1) / rows;
          const half = scl * 0.5;

          let p0, p1, p2, p3;
          if (em.xyQuad) {
            const cs = Math.cos(p.rot) * half, sn = Math.sin(p.rot) * half;
            p0 = [p.x - cs + sn, p.y - sn - cs, p.z];
            p1 = [p.x + cs + sn, p.y + sn - cs, p.z];
            p2 = [p.x + cs - sn, p.y + sn + cs, p.z];
            p3 = [p.x - cs - sn, p.y - sn + cs, p.z];
          } else if (em.headOrTail === 1) {
            const vl = Math.hypot(p.vx, p.vy, p.vz) || 1;
            const dx = p.vx / vl, dy = p.vy / vl, dz = p.vz / vl;
            const tLen = Math.max(half * 1.15, Math.min(260, vl * Math.max(0.02, em.tailLength ?? 0.3) * 0.28));
            // Cross vel with camera forward
            let sx = dy * camera.fwd[2] - dz * camera.fwd[1];
            let sy = dz * camera.fwd[0] - dx * camera.fwd[2];
            let sz = dx * camera.fwd[1] - dy * camera.fwd[0];
            const sl = Math.hypot(sx, sy, sz) || 1;
            sx = (sx / sl) * half * 0.65; sy = (sy / sl) * half * 0.65; sz = (sz / sl) * half * 0.65;
            const tx = p.x - dx * tLen, ty = p.y - dy * tLen, tz = p.z - dz * tLen;
            p0 = [tx - sx, ty - sy, tz - sz];
            p1 = [tx + sx, ty + sy, tz + sz];
            p2 = [p.x + sx, p.y + sy, p.z + sz];
            p3 = [p.x - sx, p.y - sy, p.z - sz];
          } else {
            const rx = camera.right[0] * half, ry = camera.right[1] * half, rz = camera.right[2] * half;
            const ux = camera.up[0] * half, uy = camera.up[1] * half, uz = camera.up[2] * half;
            p0 = [p.x - rx - ux, p.y - ry - uy, p.z - rz - uz];
            p1 = [p.x + rx - ux, p.y + ry - uy, p.z + rz - uz];
            p2 = [p.x + rx + ux, p.y + ry + uy, p.z + rz + uz];
            p3 = [p.x - rx + ux, p.y - ry + uy, p.z - rz + uz];
          }
          pushVert(verts, p0[0], p0[1], p0[2], u0, v1, r, g, b, a);
          pushVert(verts, p1[0], p1[1], p1[2], u1, v1, r, g, b, a);
          pushVert(verts, p2[0], p2[1], p2[2], u1, v0, r, g, b, a);
          pushVert(verts, p0[0], p0[1], p0[2], u0, v1, r, g, b, a);
          pushVert(verts, p2[0], p2[1], p2[2], u1, v0, r, g, b, a);
          pushVert(verts, p3[0], p3[1], p3[2], u0, v0, r, g, b, a);
        }

        if (!verts.length) continue;
        const mappedFm = pre2Map[em.filterMode] ?? 4;
        this._applyMtlsBlend(mappedFm, 0x10 | 0x80, false);
        gl.uniform1i(uAlphaKey, em.filterMode === 4 ? 1 : 0);
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, this.ensureTexture(texSpec, opts.bustToken || ""));
        gl.bindBuffer(gl.ARRAY_BUFFER, this.partBuf);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(verts), gl.DYNAMIC_DRAW);
        gl.drawArrays(gl.TRIANGLES, 0, verts.length / 9);
      }
    }
  }

  _renderWireframes(instances, camera) {
    const gl = this.gl;
    const lines = [];
    const addEdge = (v, i0, i1) => {
      const a = i0 * 3, b = i1 * 3;
      lines.push(v[a], v[a + 1], v[a + 2], 0.32, 0.84, 1.0, 0.45);
      lines.push(v[b], v[b + 1], v[b + 2], 0.32, 0.84, 1.0, 0.45);
    };
    for (const inst of instances) {
      if (!inst.visible) continue;
      for (let gi = 0; gi < inst.runtime.geosets.length; gi++) {
        const gs = inst.runtime.geosets[gi];
        const sk = inst.skinnedGeosets[gi];
        const idx = gs.indices;
        for (let t = 0; t + 2 < idx.length; t += 3) {
          addEdge(sk.verts, idx[t], idx[t + 1]);
          addEdge(sk.verts, idx[t + 1], idx[t + 2]);
          addEdge(sk.verts, idx[t + 2], idx[t]);
        }
      }
    }
    if (!lines.length) return;
    gl.useProgram(this.lineProg);
    gl.uniformMatrix4fv(this.uLine.vp, false, camera.vp);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.enable(gl.DEPTH_TEST);
    gl.depthMask(false);
    gl.bindVertexArray(this.lineVao);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.lineBuf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(lines), gl.DYNAMIC_DRAW);
    gl.drawArrays(gl.LINES, 0, lines.length / 7);
  }

  _renderDebugLines(instances, camera, opts) {
    const gl = this.gl;
    const lines = [];
    const seg = (a, b, r, g, bl, al = 0.9) => {
      lines.push(a[0], a[1], a[2], r, g, bl, al, b[0], b[1], b[2], r, g, bl, al);
    };
    const circle = (cx, cy, cz, rad, axis, r, g, b, al = 0.85, steps = 28) => {
      for (let i = 0; i < steps; i++) {
        const a0 = (i / steps) * Math.PI * 2;
        const a1 = ((i + 1) / steps) * Math.PI * 2;
        const p0 = axis === "z"
          ? [cx + Math.cos(a0) * rad, cy + Math.sin(a0) * rad, cz]
          : (axis === "y" ? [cx + Math.cos(a0) * rad, cy, cz + Math.sin(a0) * rad] : [cx, cy + Math.cos(a0) * rad, cz + Math.sin(a0) * rad]);
        const p1 = axis === "z"
          ? [cx + Math.cos(a1) * rad, cy + Math.sin(a1) * rad, cz]
          : (axis === "y" ? [cx + Math.cos(a1) * rad, cy, cz + Math.sin(a1) * rad] : [cx, cy + Math.cos(a1) * rad, cz + Math.sin(a1) * rad]);
        seg(p0, p1, r, g, b, al);
      }
    };

    if (opts.showGrid && !opts.hideGround) {
      // +X forward axis & 200/400/760 ticks (matching War3 beam baseline!)
      const base = (x, y) => [x, y, 1 + terrainHeight(opts.terrainMode, x, y)];
      seg(base(0, 0), base(760, 0), 1.0, 0.35, 0.35, 0.85);
      seg(base(0, 0), base(0, 140), 0.35, 0.92, 0.45, 0.75);
      seg(base(0, 0), [0, 0, 120], 0.35, 0.65, 1.0, 0.75);
      for (const mark of [200, 400, 600, 760]) {
        seg(base(mark, -14), base(mark, 14), 1.0, 0.78, 0.32, 0.85);
      }
    }

    if (opts.showRuler && !opts.hideGround) {
      // Standard War3 90-unit Hero reference cage + selection ring
      circle(0, 0, 1.5, 36, "z", 0.28, 0.95, 0.42, 0.8);
      const x = 68, y = -20;
      seg([x, y, 0], [x, y, 90], 1.0, 0.83, 0.36, 0.95);
      seg([x - 10, y, 0], [x + 10, y, 0], 1.0, 0.83, 0.36, 0.95);
      seg([x - 10, y, 90], [x + 10, y, 90], 1.0, 0.83, 0.36, 0.95);
      // Translucent box silhouette (40x40x90) offset to +Y side
      const bx = -75, by = 0, hw = 18;
      for (const z of [0, 90]) {
        seg([bx - hw, by - hw, z], [bx + hw, by - hw, z], 1.0, 0.83, 0.36, 0.42);
        seg([bx + hw, by - hw, z], [bx + hw, by + hw, z], 1.0, 0.83, 0.36, 0.42);
        seg([bx + hw, by + hw, z], [bx - hw, by + hw, z], 1.0, 0.83, 0.36, 0.42);
        seg([bx - hw, by + hw, z], [bx - hw, by - hw, z], 1.0, 0.83, 0.36, 0.42);
      }
      for (const sx of [-hw, hw]) {
        for (const sy of [-hw, hw]) {
          seg([bx + sx, by + sy, 0], [bx + sx, by + sy, 90], 1.0, 0.83, 0.36, 0.42);
        }
      }
    }

    const xform = (m, p) => [
      m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12],
      m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
      m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14],
    ];

    for (const inst of instances) {
      if (!inst.visible) continue;
      const data = inst.runtime.data;

      if (opts.showClid) {
        for (const cl of data.collisions || []) {
          const m = inst.nodeMatrices.get(cl.objectId) || inst.worldMatrix;
          const rad = cl.radius || 24;
          if (cl.shapeType === 3 && cl.verts.length >= 2) {
            const v0 = xform(m, cl.verts[0]);
            const v1 = xform(m, cl.verts[1]);
            circle(v0[0], v0[1], v0[2], rad, "z", 0.22, 0.88, 1.0, 0.92);
            circle(v1[0], v1[1], v1[2], rad, "z", 0.22, 0.88, 1.0, 0.92);
            for (let k = 0; k < 4; k++) {
              const a = (k * Math.PI) / 2;
              const dx = Math.cos(a) * rad, dy = Math.sin(a) * rad;
              seg([v0[0] + dx, v0[1] + dy, v0[2]], [v1[0] + dx, v1[1] + dy, v1[2]], 0.22, 0.88, 1.0, 0.78);
            }
          } else if (cl.shapeType === 2 && cl.verts.length >= 1) {
            const c = xform(m, cl.verts[0]);
            circle(c[0], c[1], c[2], rad, "z", 0.22, 0.88, 1.0, 0.9);
            circle(c[0], c[1], c[2], rad, "y", 0.22, 0.88, 1.0, 0.9);
            circle(c[0], c[1], c[2], rad, "x", 0.22, 0.88, 1.0, 0.9);
          } else if (cl.shapeType === 0 && cl.verts.length >= 2) {
            const a = xform(m, cl.verts[0]), b = xform(m, cl.verts[1]);
            for (const z of [a[2], b[2]]) {
              seg([a[0], a[1], z], [b[0], a[1], z], 0.22, 0.88, 1.0, 0.9);
              seg([b[0], a[1], z], [b[0], b[1], z], 0.22, 0.88, 1.0, 0.9);
              seg([b[0], b[1], z], [a[0], b[1], z], 0.22, 0.88, 1.0, 0.9);
              seg([a[0], b[1], z], [a[0], a[1], z], 0.22, 0.88, 1.0, 0.9);
            }
            seg([a[0], a[1], a[2]], [a[0], a[1], b[2]], 0.22, 0.88, 1.0, 0.9);
            seg([b[0], a[1], a[2]], [b[0], a[1], b[2]], 0.22, 0.88, 1.0, 0.9);
            seg([b[0], b[1], a[2]], [b[0], b[1], b[2]], 0.22, 0.88, 1.0, 0.9);
            seg([a[0], b[1], a[2]], [a[0], b[1], b[2]], 0.22, 0.88, 1.0, 0.9);
          }
        }
      }

      if (opts.showBones) {
        for (const b of data.bones || []) {
          const bm = inst.nodeMatrices.get(b.objectId);
          if (!bm) continue;
          const p = xform(bm, b.pivot || [0, 0, 0]);
          if (b.parentId >= 0 && inst.nodeMatrices.has(b.parentId)) {
            const pn = inst.runtime.nodesById.get(b.parentId);
            const pm = inst.nodeMatrices.get(b.parentId);
            const pp = xform(pm, (pn && pn.pivot) || [0, 0, 0]);
            seg(pp, p, 1.0, 0.86, 0.35, 0.85);
          }
          seg([p[0] - 3, p[1], p[2]], [p[0] + 3, p[1], p[2]], 0.95, 0.4, 0.2, 0.95);
        }
      }

      if (opts.showAtch) {
        for (const at of data.attachments || []) {
          const am = inst.nodeMatrices.get(at.objectId) || inst.worldMatrix;
          const p = xform(am, at.pivot || [0, 0, 0]);
          const s = 9;
          seg([p[0] - s, p[1], p[2]], [p[0] + s, p[1], p[2]], 1.0, 0.35, 0.68, 0.98);
          seg([p[0], p[1] - s, p[2]], [p[0], p[1] + s, p[2]], 1.0, 0.35, 0.68, 0.98);
          seg([p[0], p[1], p[2] - s], [p[0], p[1], p[2] + s], 1.0, 0.35, 0.68, 0.98);
        }
      }
    }

    if (opts.replayFrame) {
      const fr = opts.replayFrame;
      // Draw caster selection ring + aerial tether, dummy crimson beacons, and 3D beam alignment lines
      for (const u of fr.units || []) {
        const tz = u.terrainZ || 0;
        const isCaster = u.role === "caster";
        if (isCaster) {
          circle(u.x, u.y, tz + 2, 36, "z", 0.28, 0.95, 0.52, 0.92);
          if ((u.flyHeight || 0) > 6) {
            seg([u.x, u.y, tz], [u.x, u.y, u.z], 0.45, 0.88, 1.0, 0.72);
            circle(u.x, u.y, u.z, 26, "z", 0.45, 0.88, 1.0, 0.55);
          }
        } else if (u.role === "dummy") {
          circle(u.x, u.y, tz + 2, 32, "z", 0.98, 0.34, 0.34, 0.95);
          seg([u.x, u.y, tz], [u.x, u.y, tz + 82], 0.98, 0.42, 0.42, 0.92);
          circle(u.x, u.y, tz + 82, 12, "z", 1.0, 0.52, 0.52, 0.92);
          circle(u.x, u.y, tz + 44, 18, "z", 0.98, 0.34, 0.34, 0.55);
        }
      }
      for (const al of fr.aimLines || []) {
        seg(al.origin, al.tip, 0.22, 0.92, 1.0, 0.92);
        circle(al.tip[0], al.tip[1], al.tip[2], 14, "z", 0.22, 0.92, 1.0, 0.95);
      }
      if (opts.replayTarget) {
        const t = opts.replayTarget;
        seg([t.x - 16, t.y, (t.z || 0) + 3], [t.x + 16, t.y, (t.z || 0) + 3], 1.0, 0.84, 0.36, 0.9);
        seg([t.x, t.y - 16, (t.z || 0) + 3], [t.x, t.y + 16, (t.z || 0) + 3], 1.0, 0.84, 0.36, 0.9);
      }
    }

    if (!lines.length) return;
    gl.useProgram(this.lineProg);
    gl.uniformMatrix4fv(this.uLine.vp, false, camera.vp);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.disable(gl.DEPTH_TEST);
    gl.depthMask(false);
    gl.bindVertexArray(this.lineVao);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.lineBuf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(lines), gl.DYNAMIC_DRAW);
    gl.drawArrays(gl.LINES, 0, lines.length / 7);
  }
}
