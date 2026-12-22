// Крючок 4 «Три театра»: три бумажных театра-коробочки на тёмном столе (three.js внутри Remotion).
// Москва — занавес пошёл, штамп «ԱՐԳԵԼԵՑԻՆ», занавес рухнул, лампы гаснут по одной. Петербург — открылся больше, штамп, по-своему.
// Темнота, переезд. Ереван — лампочка моргнула, тень штампа пришла и ушла, занавес целиком, тёплый свет, «ԽԱՂԱՑԻՆ».
// Рендер не живой: каждый кадр — накопление SAMPLES проходов (диафрагма камеры → глубина резкости, точка лампы → мягкие тени,
// сдвиг на долю пикселя → сглаживание), потом свечение ламп и тон-маппинг.
import React, { useEffect, useMemo, useState } from 'react';
import { continueRender, delayRender, staticFile, useCurrentFrame } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { TexturePass } from 'three/examples/jsm/postprocessing/TexturePass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
// @ts-ignore — общий модуль тактов (.mjs) читает и сборка
import { T, FPS, W, H } from './time.mjs';

export const SAMPLES = 24;
// цвета «живой карты» (karta/Karta.tsx C)
const C = {
  paper: '#efe5d1', paper2: '#e6d8bd', wallD: '#c4a97f', casing: '#b89c72', major: '#f6d9a0', majorCase: '#b0844a',
  ink: '#1d1714', accent: '#c8412b', accentD: '#9e2c1c', cream: '#fbf5e9', table: '#3b2c21', fog: '#0c0907',
};

// ---------- время ----------
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lin = (t: number, a: number, b: number) => clamp((t - a) / (b - a));
const eOut = (x: number) => 1 - Math.pow(1 - x, 3);
const eIn = (x: number) => x * x;
const eIO = (x: number) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const ring = (dt: number, f: number, k: number) => (dt < 0 ? 0 : Math.exp(-k * dt) * Math.sin(2 * Math.PI * f * dt));
const ringC = (dt: number, f: number, k: number) => (dt < 0 ? 0 : Math.exp(-k * dt) * Math.cos(2 * Math.PI * f * dt));
const hash = (n: number) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };

// ---------- фактуры (детерминированные) ----------
function rng(seed: number) { let a = seed >>> 0; return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

function paperCanvas(seed: number, base: string, size = 1024, fiber = 1) {
  const cv = document.createElement('canvas'); cv.width = cv.height = size;
  const g = cv.getContext('2d', { willReadFrequently: true })!; const r = rng(seed);
  // облачность бумаги: бесшовный шум значений (3 октавы), прямо в пиксели — без фильтров canvas (они роняли GPU-процесс)
  const bc = new THREE.Color(base); const br = bc.r * 255, bg_ = bc.g * 255, bb = bc.b * 255;
  const oct = [[6, 0.5], [24, 0.3], [96, 0.2]].map(([n, amp]) => ({ n, amp, v: Float32Array.from({ length: n * n }, () => r()) }));
  const img = g.createImageData(size, size); const px = img.data;
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    let v = 0;
    for (const o of oct) {
      const fx = (x / size) * o.n, fy = (y / size) * o.n; const x0 = Math.floor(fx), y0 = Math.floor(fy);
      const tx = fx - x0, ty = fy - y0; const sx = tx * tx * (3 - 2 * tx), sy = ty * ty * (3 - 2 * ty);
      const i00 = o.v[(y0 % o.n) * o.n + (x0 % o.n)], i10 = o.v[(y0 % o.n) * o.n + ((x0 + 1) % o.n)];
      const i01 = o.v[((y0 + 1) % o.n) * o.n + (x0 % o.n)], i11 = o.v[((y0 + 1) % o.n) * o.n + ((x0 + 1) % o.n)];
      v += o.amp * ((i00 * (1 - sx) + i10 * sx) * (1 - sy) + (i01 * (1 - sx) + i11 * sx) * sy);
    }
    const k = 1 + (v - 0.5) * 0.24 + (r() - 0.5) * 0.05;
    const j = (y * size + x) * 4; px[j] = br * k; px[j + 1] = bg_ * k; px[j + 2] = bb * k * 0.995; px[j + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  // волокна
  for (let i = 0; i < 2600 * fiber; i++) {
    const x = r() * size, y = r() * size, l = 6 + r() * 26, ang = r() * Math.PI * 2;
    g.strokeStyle = r() < 0.55 ? `rgba(255,252,240,${0.10 + r() * 0.16})` : `rgba(80,55,30,${0.05 + r() * 0.08})`;
    g.lineWidth = 0.5 + r() * 0.9;
    g.beginPath(); g.moveTo(x, y);
    g.quadraticCurveTo(x + Math.cos(ang + 0.6) * l * 0.5, y + Math.sin(ang + 0.6) * l * 0.5, x + Math.cos(ang) * l, y + Math.sin(ang) * l); g.stroke();
  }
  return cv;
}
// 2D-холсты только программные (willReadFrequently): фактуры на GPU-холсте роняли GPU-процесс безголового Chrome — ни один шейдер не компилировался.
function tex(cv: HTMLCanvasElement, rep = 1, srgb = true) {
  const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep);
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = 8; return t;
}
function bumpCanvas(seed: number, size = 512) {
  const cv = paperCanvas(seed, '#808080', size, 1.4); return cv;
}

// табличка / надпись: шрифт уже загружен
function labelCanvas(text: string, o: { w: number; h: number; bg?: string; ink: string; font: string; size: number; border?: string; stamp?: boolean; seed?: number; sub?: string }) {
  const cv = document.createElement('canvas'); cv.width = o.w; cv.height = o.h;
  const g = cv.getContext('2d', { willReadFrequently: true })!;
  if (o.bg) { g.drawImage(paperCanvas(o.seed ?? 7, o.bg, 512), 0, 0, o.w, o.h); }
  else g.clearRect(0, 0, o.w, o.h);
  if (o.border) { g.strokeStyle = o.border; g.lineWidth = o.h * 0.035; const m = o.h * 0.09; g.strokeRect(m, m, o.w - 2 * m, o.h - 2 * m); g.lineWidth = o.h * 0.012; const m2 = o.h * 0.16; g.strokeRect(m2, m2, o.w - 2 * m2, o.h - 2 * m2); }
  g.fillStyle = o.ink; g.textAlign = 'center'; g.textBaseline = 'middle';
  const wt = o.font === 'ArmBlack' ? 900 : o.font === 'ArmSerif' ? 800 : 500;
  g.font = `${wt} ${o.size}px ${o.font}`;
  let s = o.size; while (g.measureText(text).width > o.w * 0.84 && s > 10) { s -= 2; g.font = `${wt} ${s}px ${o.font}`; }
  g.fillText(text, o.w / 2, o.h * (o.sub ? 0.44 : 0.53));
  if (o.sub) { g.font = `${o.size * 0.3}px ArmMed`; g.globalAlpha = 0.7; g.fillText(o.sub, o.w / 2, o.h * 0.78); g.globalAlpha = 1; }
  if (o.stamp) { // краска штампа: неровный отпечаток
    const r = rng(o.seed ?? 3); g.globalCompositeOperation = 'destination-out';
    for (let i = 0; i < 900; i++) { g.fillStyle = `rgba(0,0,0,${0.25 + r() * 0.6})`; const x = r() * o.w, y = r() * o.h, rr = 0.6 + r() * 2.2; g.beginPath(); g.arc(x, y, rr, 0, 7); g.fill(); }
    g.globalCompositeOperation = 'source-over';
  }
  return cv;
}

// ---------- театр ----------
type Style = 'gable' | 'attic' | 'arch';
type Theatre = {
  root: THREE.Group; lean: THREE.Group; body: THREE.Group; top: THREE.Group; topH: number;
  curtain: THREE.Mesh; curtainBase: Float32Array; cw: number; ch: number; cTop: number;
  bulbs: THREE.Mesh[]; foot: THREE.PointLight; inner: THREE.SpotLight; back: THREE.MeshStandardMaterial;
  plaquePivot: THREE.Group; banner?: THREE.Group; w: number; h: number; d: number; sy: number; oy1: number;
};

function makeTheatre(o: { w: number; h: number; d: number; style: Style; label: string; seed: number; mats: Mats; word?: string }): Theatre {
  const { w, h, d, mats } = o;
  const t = 0.022; // толщина картона
  const root = new THREE.Group(); const lean = new THREE.Group(); const body = new THREE.Group();
  root.add(lean); lean.add(body);
  const sy = h * 0.2;                 // пол сцены
  const ow = w * 0.68, oy0 = sy + 0.035, oy1 = h * 0.82; // проём
  const cast = (m: THREE.Mesh) => { m.castShadow = true; m.receiveShadow = true; return m; };
  // фасад с проёмом
  const fs = new THREE.Shape(); fs.moveTo(-w / 2, 0); fs.lineTo(w / 2, 0); fs.lineTo(w / 2, h); fs.lineTo(-w / 2, h); fs.lineTo(-w / 2, 0);
  const hole = new THREE.Path(); const ar = ow * 0.16;
  hole.moveTo(-ow / 2, oy0); hole.lineTo(ow / 2, oy0); hole.lineTo(ow / 2, oy1 - ar);
  hole.quadraticCurveTo(ow / 2, oy1, ow / 2 - ar, oy1); hole.lineTo(-ow / 2 + ar, oy1); hole.quadraticCurveTo(-ow / 2, oy1, -ow / 2, oy1 - ar); hole.lineTo(-ow / 2, oy0);
  fs.holes.push(hole);
  const front = cast(new THREE.Mesh(new THREE.ExtrudeGeometry(fs, { depth: t, bevelEnabled: true, bevelSize: 0.004, bevelThickness: 0.004, bevelSegments: 2, curveSegments: 24 }), [mats.paper, mats.edge]));
  front.position.z = d / 2 - t; body.add(front);
  // рамка портала (второй слой картона) и пилястры
  const fr = new THREE.Shape(); const m = 0.045;
  fr.moveTo(-ow / 2 - m, oy0 - 0.01); fr.lineTo(ow / 2 + m, oy0 - 0.01); fr.lineTo(ow / 2 + m, oy1 + m); fr.lineTo(-ow / 2 - m, oy1 + m); fr.lineTo(-ow / 2 - m, oy0 - 0.01);
  fr.holes.push(hole);
  const frame = cast(new THREE.Mesh(new THREE.ExtrudeGeometry(fr, { depth: t * 0.8, bevelEnabled: true, bevelSize: 0.003, bevelThickness: 0.003, bevelSegments: 2, curveSegments: 24 }), [mats.paper2, mats.edge]));
  frame.position.z = d / 2 + 0.002; body.add(frame);
  for (const sx of [-1, 1]) {
    const pil = cast(new THREE.Mesh(new THREE.BoxGeometry(0.05, oy1 - sy * 0.55, t), mats.paper2));
    pil.position.set(sx * (ow / 2 + m + 0.055), sy * 0.55 + (oy1 - sy * 0.55) / 2, d / 2 + t * 0.5); body.add(pil);
  }
  // карниз
  const cor = cast(new THREE.Mesh(new THREE.BoxGeometry(w + 0.07, 0.045, d + 0.07), mats.paper2)); cor.position.set(0, h + 0.022, 0); body.add(cor);
  const plinth = cast(new THREE.Mesh(new THREE.BoxGeometry(w + 0.05, 0.035, d + 0.05), mats.paper2)); plinth.position.set(0, 0.0175, 0); body.add(plinth);
  // стенки, крыша, задник, пол
  for (const sx of [-1, 1]) { const s = cast(new THREE.Mesh(new THREE.BoxGeometry(t, h, d - 2 * t), mats.paper)); s.position.set(sx * (w / 2 - t / 2), h / 2, 0); body.add(s); }
  const roof = cast(new THREE.Mesh(new THREE.BoxGeometry(w, t, d), mats.paper)); roof.position.set(0, h - t / 2, 0); body.add(roof);
  const back = new THREE.MeshStandardMaterial({ color: '#ffffff', map: mats.backTex, roughness: 0.95, emissive: new THREE.Color('#f0b66a'), emissiveMap: mats.backTex, emissiveIntensity: 0 });
  const bk = new THREE.Mesh(new THREE.PlaneGeometry(w - 2 * t, h - sy), back); bk.position.set(0, sy + (h - sy) / 2, -d / 2 + t + 0.002); bk.receiveShadow = true; body.add(bk);
  const bkw = cast(new THREE.Mesh(new THREE.BoxGeometry(w, h, t), mats.paper)); bkw.position.set(0, h / 2, -d / 2 + t / 2); body.add(bkw);
  const floor = cast(new THREE.Mesh(new THREE.BoxGeometry(w - 2 * t, t, d - 2 * t), mats.boards)); floor.position.set(0, sy - t / 2, 0); body.add(floor);
  // кулисы (боковые полосы ткани внутри)
  for (const sx of [-1, 1]) { const k = cast(new THREE.Mesh(new THREE.BoxGeometry(0.06, oy1 - sy, 0.01), mats.velvetDark)); k.position.set(sx * (ow / 2 - 0.02), sy + (oy1 - sy) / 2, d / 2 - t - 0.16); body.add(k); }
  // занавес
  const cw = ow + 0.06, cTop = oy1 + 0.07, ch = cTop - sy;
  const cg = new THREE.PlaneGeometry(cw, ch, 110, 46); cg.translate(0, -ch / 2, 0);
  const curtain = new THREE.Mesh(cg, mats.velvet); curtain.castShadow = true; curtain.receiveShadow = true;
  curtain.position.set(0, cTop, d / 2 - t - 0.075); body.add(curtain);
  const curtainBase = Float32Array.from((cg.attributes.position as THREE.BufferAttribute).array as Float32Array);
  // ламбрекен — неподвижная полоса ткани под верхом проёма
  const val = cast(new THREE.Mesh(new THREE.BoxGeometry(ow + 0.02, 0.07, 0.02), mats.velvet)); val.position.set(0, oy1 - 0.035, d / 2 - t - 0.035); body.add(val);
  // рампа: желобок и лампочки
  const trough = cast(new THREE.Mesh(new THREE.BoxGeometry(ow, 0.03, 0.05), mats.brass)); trough.position.set(0, sy + 0.012, d / 2 - t - 0.035); body.add(trough);
  const bulbs: THREE.Mesh[] = [];
  const nb = 6;
  for (let i = 0; i < nb; i++) {
    const mat = new THREE.MeshStandardMaterial({ color: '#3b3128', roughness: 0.25, metalness: 0, emissive: new THREE.Color('#ffc979'), emissiveIntensity: 0 });
    const b = new THREE.Mesh(new THREE.SphereGeometry(0.019, 20, 14), mat);
    b.position.set(-ow / 2 + ow * (i + 0.5) / nb, sy + 0.04, d / 2 - t - 0.035); body.add(b); bulbs.push(b);
  }
  const foot = new THREE.PointLight('#ffc779', 0, 2.2, 2); foot.position.set(0, sy + 0.07, d / 2 - t - 0.01); body.add(foot);
  // свет сцены — за занавесом, бьёт наружу через щель
  const inner = new THREE.SpotLight('#ffd08a', 0, 9, 1.05, 0.55, 1.6);
  inner.position.set(0, oy1 - 0.06, -d / 2 + 0.12); inner.target.position.set(0, -0.35, d / 2 + 1.6);
  inner.castShadow = true; inner.shadow.mapSize.set(1024, 1024); inner.shadow.bias = -0.0008; inner.shadow.normalBias = 0.01; inner.shadow.camera.near = 0.05;
  body.add(inner); body.add(inner.target);
  // табличка с городом: висит на гвоздиках (Петербург её потеряет с одного)
  const pw = w * 0.62, ph = sy * 0.52;
  const plaquePivot = new THREE.Group(); plaquePivot.position.set(pw / 2, sy * 0.5 + ph / 2, d / 2 + 0.006); body.add(plaquePivot);
  const ptex = tex(labelCanvas(o.label, { w: 1024, h: Math.round(1024 * ph / pw), bg: C.cream, ink: C.ink, font: 'ArmSerif', size: 200, border: C.majorCase, seed: o.seed + 5 }), 1);
  ptex.wrapS = ptex.wrapT = THREE.ClampToEdgeWrapping; ptex.repeat.set(1, 1);
  const plaque = cast(new THREE.Mesh(new THREE.BoxGeometry(pw, ph, 0.012), [mats.edge, mats.edge, mats.edge, mats.edge, new THREE.MeshStandardMaterial({ map: ptex, roughness: 0.85 }), mats.edge]));
  plaque.position.set(-pw / 2, -ph / 2 + ph / 2 - ph / 2 + 0, 0); plaque.position.set(-pw / 2, 0, 0.006); plaquePivot.add(plaque);
  for (const sx of [-1, 1]) { const nail = new THREE.Mesh(new THREE.SphereGeometry(0.011, 10, 8), mats.brass); nail.position.set(sx * pw * 0.42, ph * 0.3, d / 2 + 0.02); nail.castShadow = true; body.add(nail); }
  // верх фасада: фронтон / аттик / арка — на шарнире у края крыши (штамп его сминает)
  const top = new THREE.Group(); top.position.set(0, h + 0.045, d / 2 - 0.01); body.add(top);
  const ts = new THREE.Shape(); let topH = 0;
  if (o.style === 'gable') { topH = 0.34; ts.moveTo(-w / 2 - 0.02, 0); ts.lineTo(w / 2 + 0.02, 0); ts.lineTo(0, topH); ts.lineTo(-w / 2 - 0.02, 0); }
  else if (o.style === 'attic') { topH = 0.26; const a = w * 0.36; ts.moveTo(-w / 2, 0); ts.lineTo(w / 2, 0); ts.lineTo(w / 2, 0.1); ts.lineTo(a, 0.1); ts.lineTo(a, topH); ts.lineTo(-a, topH); ts.lineTo(-a, 0.1); ts.lineTo(-w / 2, 0.1); ts.lineTo(-w / 2, 0); }
  else { topH = 0.36; ts.moveTo(-w / 2, 0); ts.lineTo(w / 2, 0); ts.lineTo(w / 2, 0.08); ts.absarc(0, 0.08, w / 2, 0, Math.PI, false); ts.lineTo(-w / 2, 0); topH = 0.08 + w / 2; }
  const topM = cast(new THREE.Mesh(new THREE.ExtrudeGeometry(ts, { depth: t, bevelEnabled: true, bevelSize: 0.003, bevelThickness: 0.003, bevelSegments: 2, curveSegments: 32 }), [mats.paper, mats.edge]));
  topM.position.z = -t; top.add(topM);
  // тимпан — второй слой, чуть меньше
  const inner2 = new THREE.Mesh(new THREE.ExtrudeGeometry(ts, { depth: 0.008, bevelEnabled: false, curveSegments: 32 }), mats.paper2);
  inner2.scale.set(0.8, 0.7, 1); inner2.position.set(0, topH * 0.07, 0.001); inner2.castShadow = true; top.add(inner2);
  // слово на занавесе Еревана — бумажная лента опускается в проём
  let banner: THREE.Group | undefined;
  if (o.word) {
    banner = new THREE.Group(); body.add(banner);
    const bw = ow * 0.96, bh = bw * 0.28;
    const btex = tex(labelCanvas(o.word, { w: 1024, h: Math.round(1024 * bh / bw), bg: C.cream, ink: C.accent, font: 'ArmBlack', size: 190, border: C.accent, seed: 41 }), 1);
    btex.wrapS = btex.wrapT = THREE.ClampToEdgeWrapping; btex.repeat.set(1, 1);
    const bm = cast(new THREE.Mesh(new THREE.BoxGeometry(bw, bh, 0.012), [mats.edge, mats.edge, mats.edge, mats.edge, new THREE.MeshStandardMaterial({ map: btex, roughness: 0.8, emissive: new THREE.Color('#ffffff'), emissiveMap: btex, emissiveIntensity: 0.04 }), mats.edge]));
    bm.position.y = -bh / 2; banner.add(bm);
    const threads: THREE.Mesh[] = []; for (const sx of [-1, 1]) { const th = new THREE.Mesh(new THREE.CylinderGeometry(0.003, 0.003, 1, 6), mats.thread); th.geometry.translate(0, 0.5, 0); th.position.set(sx * bw * 0.4, 0, 0); banner.add(th); threads.push(th); }
    banner.position.set(0, oy1 + bh + 0.03, d / 2 - t - 0.11);
    banner.userData = { bh, threads, roof: h - t };
  }
  return { root, lean, body, top, topH, curtain, curtainBase, cw, ch, cTop, bulbs, foot, inner, back, plaquePivot, banner, w, h, d, sy, oy1 };
}

// занавес: f — доля подъёма (0 закрыт, 1 весь проём), wob — колыхание
function setCurtain(th: Theatre, f: number, wob: number, time: number) {
  const pos = th.curtain.geometry.attributes.position as THREE.BufferAttribute; const a = pos.array as Float32Array; const base = th.curtainBase;
  const { cw, ch } = th; const L = 1 - f * 0.86;
  for (let i = 0; i < a.length; i += 3) {
    const x = base[i], y0 = -base[i + 1]; // 0 — верх, ch — низ
    const u = x / cw + 0.5, v = y0 / ch;  // v: 0 верх → 1 низ
    // фестоны: середины между шнурами поднимаются сильнее
    const sw = 0.5 - 0.5 * Math.cos(u * Math.PI * 2 * 3);
    const lift = f * 0.16 * ch * sw * v * v;
    const y = -(v * L * ch) + lift;
    const folds = 0.016 + 0.02 * f;
    let z = folds * Math.sin(u * Math.PI * 2 * 9 + 0.6 * Math.sin(u * 13)) + 0.006 * Math.sin(u * Math.PI * 2 * 23 + 1.3);
    z += f * 0.018 * Math.sin(v * L * ch * 16 + u * 2.0) * (0.3 + v);       // поперечные складки собранной ткани
    z += f * 0.03 * v * v;                                         // низ выпячивается вперёд
    z += wob * v * v * (0.05 * Math.sin(u * 7 + time * 9) + 0.03);
    a[i] = x * (1 - 0.04 * f * v); a[i + 1] = y; a[i + 2] = z;
  }
  pos.needsUpdate = true; th.curtain.geometry.computeVertexNormals();
}

type Mats = ReturnType<typeof makeMats>;
function makeMats() {
  const paper = new THREE.MeshStandardMaterial({ map: tex(paperCanvas(11, C.paper), 1.6), bumpMap: tex(bumpCanvas(12), 3, false), bumpScale: 1.2, roughness: 0.92 });
  const paper2 = new THREE.MeshStandardMaterial({ map: tex(paperCanvas(21, C.paper2), 1.6), bumpMap: tex(bumpCanvas(22), 3, false), bumpScale: 1.2, roughness: 0.9 });
  const edge = new THREE.MeshStandardMaterial({ map: tex(paperCanvas(31, '#d9c7a6', 256), 4), roughness: 0.95 });
  const velvetBump = tex(bumpCanvas(41, 256), 10, false);
  const velvet = new THREE.MeshPhysicalMaterial({ color: '#a3271a', roughness: 0.78, sheen: 1, sheenColor: new THREE.Color('#ff9a78'), sheenRoughness: 0.35, bumpMap: velvetBump, bumpScale: 0.12, side: THREE.DoubleSide });
  const velvetDark = new THREE.MeshPhysicalMaterial({ color: '#6e1810', roughness: 0.85, sheen: 0.8, sheenColor: new THREE.Color('#e07a5a'), sheenRoughness: 0.4 });
  const boards = new THREE.MeshStandardMaterial({ map: tex(paperCanvas(51, '#8a6a48', 512), 2), roughness: 0.8 });
  const brass = new THREE.MeshStandardMaterial({ color: '#b0844a', roughness: 0.35, metalness: 0.85 });
  const thread = new THREE.MeshStandardMaterial({ color: '#d9c7a6', roughness: 1 });
  const bc = paperCanvas(61, C.major, 512); { const g = bc.getContext('2d', { willReadFrequently: true })!; const gr = g.createRadialGradient(256, 300, 40, 256, 300, 380); gr.addColorStop(0, 'rgba(255,226,170,0.5)'); gr.addColorStop(0.6, 'rgba(214,140,70,0.55)'); gr.addColorStop(1, 'rgba(90,40,18,0.85)'); g.fillStyle = gr; g.fillRect(0, 0, 512, 512); }
  const backTex = tex(bc, 1); backTex.wrapS = backTex.wrapT = THREE.ClampToEdgeWrapping;
  const tableTex = tex(paperCanvas(71, C.table, 1024, 0.08), 5);
  const table = new THREE.MeshStandardMaterial({ map: tableTex, bumpMap: tex(bumpCanvas(72), 5, false), bumpScale: 0.12, roughness: 0.58 });
  const stampWood = new THREE.MeshStandardMaterial({ map: tex(paperCanvas(81, '#6a4a34', 512, 0.5), 1), roughness: 0.55 });
  const stampRubber = new THREE.MeshStandardMaterial({ color: '#5a1a12', roughness: 0.9 });
  return { paper, paper2, edge, velvet, velvetDark, boards, brass, thread, backTex, table, stampWood, stampRubber };
}

function makeStamp(mats: Mats, w: number, d: number, seed: number) {
  const g = new THREE.Group(); const bh = 0.24;
  const ft = tex(labelCanvas('ԱՐԳԵԼԵՑԻՆ', { w: 1024, h: Math.round(1024 * bh / w), bg: '#2e221b', ink: C.accent, font: 'ArmBlack', size: 160, stamp: true, seed }), 1);
  ft.wrapS = ft.wrapT = THREE.ClampToEdgeWrapping; ft.repeat.set(1, 1);
  const face = new THREE.MeshStandardMaterial({ map: ft, roughness: 0.5 });
  const W_ = mats.stampWood;
  const block = new THREE.Mesh(new THREE.BoxGeometry(w, bh, d), [W_, W_, W_, W_, face, W_]); block.position.y = 0.03 + bh / 2; block.castShadow = true; block.receiveShadow = true; g.add(block);
  const rub = new THREE.Mesh(new THREE.BoxGeometry(w * 0.97, 0.03, d * 0.95), mats.stampRubber); rub.position.y = 0.015; rub.castShadow = true; g.add(rub);
  const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.09, 0.22, 24), W_); neck.position.y = 0.03 + bh + 0.11; neck.castShadow = true; g.add(neck);
  const knob = new THREE.Mesh(new THREE.SphereGeometry(0.14, 28, 20), W_); knob.scale.y = 0.8; knob.position.y = 0.03 + bh + 0.3; knob.castShadow = true; g.add(knob);
  return g;
}

// ---------- сцена ----------
type World = ReturnType<typeof buildWorld>;
const XM = -0.56, XP = 0.56, XY = 2.95, ZY = 0.55;
function buildWorld() {
  const scene = new THREE.Scene(); scene.background = new THREE.Color(C.fog); scene.fog = new THREE.Fog(C.fog, 11, 24);
  const mats = makeMats();
  const table = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), mats.table); table.rotation.x = -Math.PI / 2; table.receiveShadow = true; scene.add(table);
  const M = makeTheatre({ w: 1.0, h: 1.5, d: 0.8, style: 'gable', label: 'Մոսկվա', seed: 100, mats });
  const P = makeTheatre({ w: 1.0, h: 1.5, d: 0.8, style: 'attic', label: 'Պետերբուրգ', seed: 200, mats });
  const Y = makeTheatre({ w: 1.16, h: 1.68, d: 0.86, style: 'arch', label: 'Երևան', seed: 300, mats, word: 'ԽԱՂԱՑԻՆ' });
  M.root.position.set(XM, 0, 0); P.root.position.set(XP, 0, 0); Y.root.position.set(XY, 0, ZY);
  scene.add(M.root, P.root, Y.root);
  const sM = makeStamp(mats, 0.9, 0.62, 5); const sP = makeStamp(mats, 0.9, 0.62, 6); const sY = makeStamp(mats, 1.0, 0.66, 7);
  scene.add(sM, sP, sY);
  // настольная лампа — тёплый конус сверху-слева
  const key = new THREE.SpotLight('#ffd9a8', 0, 30, 0.62, 0.85, 1.4);
  key.position.set(-5.2, 5.6, 3.4); key.target.position.set(1.0, 0.3, 0.3);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.015; key.shadow.camera.near = 2; key.shadow.camera.far = 16;
  scene.add(key, key.target);
  const fill = new THREE.HemisphereLight('#6b7a8c', '#1a120c', 0.12); scene.add(fill);
  // тёплый отблеск Еревана на столе — мягкая заливка спереди (без тени)
  const flood = new THREE.PointLight('#ffb766', 0, 5, 2); flood.position.set(XY, 0.12, ZY + 0.9); scene.add(flood);
  const cam = new THREE.PerspectiveCamera(30, W / H, 0.5, 60);
  return { scene, M, P, Y, sM, sP, sY, key, keyBase: key.position.clone(), flood, cam, mats };
}

// камера: кадр A (Москва + Петербург) → один переезд → кадр B (Ереван)
const CAM_A = { pos: new THREE.Vector3(0.0, 5.6, 10.0), look: new THREE.Vector3(0.0, 1.18, 0.1) };
const CAM_B = { pos: new THREE.Vector3(XY, 5.9, ZY + 10.0), look: new THREE.Vector3(XY, 1.52, ZY + 0.1) };
function camAt(t: number) {
  const k = eIO(lin(t, T.move0, T.move1));
  return { pos: CAM_A.pos.clone().lerp(CAM_B.pos, k), look: CAM_A.look.clone().lerp(CAM_B.look, k) };
}

// штамп: свободное падение к моменту удара, отскок, лежит
function stampY(t: number, tIn: number, hit: number, rest: number) {
  if (t < tIn) return rest + 8;
  if (t < hit) { const g = 3.6 / Math.pow(hit - tIn, 2) * 2; return rest + 0.5 * g * Math.pow(hit - t, 2); }
  const dt = t - hit; return rest + 0.035 * Math.max(0, Math.sin(Math.PI * dt / 0.13)) * (dt < 0.13 ? 1 : 0) + 0.008 * Math.max(0, ring(dt - 0.13, 6, 18));
}
// смятие верха фасада: штамп ниже его вершины — верх лёг назад
function crush(th: Theatre, bottomY: number) {
  const top = th.h + 0.045;
  const r = (bottomY - top) / th.topH;
  th.top.rotation.x = r >= 1 ? 0 : -Math.acos(clamp(r, 0.02, 1));
}

function bulbLevel(name: 'M' | 'P' | 'Y', i: number, t: number) {
  if (name === 'M') {
    const off = T.mBulbs[i];
    if (t < off - 0.06) return t > T.mHit && t < T.mHit + 0.1 ? 0.55 + 0.45 * hash(i + Math.floor(t * 60)) : 1;
    if (t < off) return hash(i * 7 + Math.floor(t * 60)) > 0.5 ? 1 : 0.35; // дрогнула
    return Math.max(0, 1 - (t - off) / 0.09) * 0.6;
  }
  if (name === 'P') {
    const pre = t < T.focusMP0 ? 0.07 : 0.07 + 0.93 * eOut(lin(t, T.focusMP0, T.focusMP0 + 0.3));
    if (t < T.pBulbsPop) return pre;
    if (i % 2 === 0) { const dt = t - T.pBulbsPop; return dt < 0.04 ? 1.8 : 0; } // лопнули
    const end = [3.92, 4.18, T.pFlick1][(i - 1) / 2];
    if (t >= end) return Math.max(0, 1 - (t - end) / 0.07) * 0.5;
    const fl = hash(i * 13 + Math.floor(t * 30)); return t < T.pFlick0 ? 0.85 : (fl > 0.45 ? 0.9 : 0.12);
  }
  // Ереван
  const c = [2, 3, 1, 4, 0, 5].indexOf(i);
  if (i === 2 && ((t > T.yBlink1 && t < T.yBlink1 + 0.07) || (t > T.yBlink2 && t < T.yBlink2 + 0.12))) return 0.9;
  const on = T.yBulbs0 + c * ((T.yBulbs1 - T.yBulbs0) / 5);
  const lv = eOut(lin(t, on, on + 0.08));
  return lv * (1 + 0.35 * eOut(lin(t, T.yLight, T.yLight + 0.4)));
}

function update(w: World, t: number) {
  const { M, P, Y, sM, sP, sY } = w;
  // ---- Москва
  let fM: number;
  if (t < T.mFall0) fM = T.mOpen * Math.sin(Math.PI / 2 * clamp((t - T.mRise0) / (T.mRise1 - T.mRise0)));
  else fM = T.mOpen * Math.max(0, 1 - eIn(lin(t, T.mFall0, T.mFall1)));
  const wobM = 0.25 * Math.max(0, ring(t - T.mHit, 7, 10)) + 0.9 * Math.abs(ring(t - T.mFall1, 3.2, 5));
  setCurtain(M, fM, wobM, t);
  const restM = M.h + 0.045;
  const yM = stampY(t, T.mStampIn, T.mHit, restM);
  sM.position.set(XM, yM, 0.02); crush(M, yM);
  const sqM = 0.07 * Math.max(0, ringC(t - T.mHit, 5, 13));
  M.body.scale.set(1 + sqM * 0.4, 1 - sqM, 1 + sqM * 0.4);
  M.body.position.x = 0.006 * ring(t - T.mHit, 17, 14);
  // свет Москвы: сцена светит, пока занавес наверху; потом гаснет вместе с лампами
  const mIn = (t < T.mFall1 ? 1 : 1 - eOut(lin(t, T.mFall1, T.mBulbs[5] + 0.1))) * (t > T.mHit && t < T.mHit + 0.12 ? 0.6 + 0.4 * hash(Math.floor(t * 60)) : 1);
  M.inner.intensity = 10 * mIn; M.back.emissiveIntensity = 0.32 * mIn;
  let litM = 0; M.bulbs.forEach((b, i) => { const l = bulbLevel('M', i, t); (b.material as THREE.MeshStandardMaterial).emissiveIntensity = 7 * l; litM += l; });
  M.foot.intensity = 0.55 * litM;
  // ---- Петербург
  let fP: number;
  if (t < T.pHit) fP = T.pOpen * eOut(lin(t, T.pRise0, T.pRise1)) + (t > T.pRise1 ? 0.012 * Math.sin((t - T.pRise1) * 9) : 0);
  else if (t < T.pHang) fP = T.pOpen - (T.pOpen - 0.3) * eIn(lin(t, T.pHit + 0.02, T.pHang));
  else if (t < T.pFall1) fP = 0.3 + 0.03 * ring(t - T.pHang, 4, 6);
  else fP = 0.3 * Math.max(0, 1 - eIn(lin(t, T.pFall1, T.pFall2)));
  const wobP = 0.3 * Math.max(0, ring(t - T.pHit, 7, 9)) + 0.7 * Math.abs(ring(t - T.pHang, 4, 6)) + 1.0 * Math.abs(ring(t - T.pFall2, 3, 5));
  setCurtain(P, fP, wobP, t + 3);
  const restP = P.h + 0.045;
  const yP = stampY(t, T.pStampIn, T.pHit, restP);
  sP.position.set(XP, yP, 0.03); sP.rotation.y = 0.1; crush(P, yP);
  // по-своему: коробка оседает и кренится, табличка срывается с гвоздя
  const dP = t - T.pHit;
  const sag = dP < 0 ? 0 : 0.035 * eOut(clamp(dP / 0.12));
  const sqP = 0.06 * Math.max(0, ringC(dP, 4.5, 11));
  P.body.scale.set(1 + (sqP + sag) * 0.5, 1 - sqP - sag, 1 + (sqP + sag) * 0.3);
  const leanP = dP < 0 ? 0 : -0.05 * eOut(clamp(dP / 0.15)) - 0.02 * ring(dP - 0.1, 3, 6);
  P.lean.position.x = P.w / 2; P.body.position.x = -P.w / 2 + 0.005 * ring(dP, 15, 12); P.lean.rotation.z = leanP; sP.rotation.z = leanP; sP.position.x = XP - leanP * 0.6;
  P.plaquePivot.rotation.z = dP < 0.05 ? 0 : -(0.42 - 0.42 * ringC(dP - 0.05, 1.6, 3.2) * 0.85);
  // сочувственный подскок Петербурга при ударе по Москве
  P.root.position.y = 0.012 * Math.max(0, ring(t - T.mHit - 0.02, 9, 16));
  const pIn = t < T.focusMP0 ? 0 : (t < T.pFall2 ? eOut(lin(t, T.pRise0, T.pRise0 + 0.4)) : 1 - eOut(lin(t, T.pFall2, T.pFlick1)));
  const pFlick = t > T.pHit && t < T.pHit + 0.2 ? 0.4 + 0.6 * hash(Math.floor(t * 60) + 9) : 1;
  P.inner.intensity = 11 * pIn * pFlick; P.back.emissiveIntensity = 0.34 * pIn * pFlick;
  let litP = 0; P.bulbs.forEach((b, i) => { const l = bulbLevel('P', i, t); (b.material as THREE.MeshStandardMaterial).emissiveIntensity = 7 * l; litP += Math.min(1, l); });
  P.foot.intensity = 0.55 * litP;
  // ---- Ереван
  const fY = 0.98 * eIO(lin(t, T.yRise0, T.yRise1));
  setCurtain(Y, fY, 0.25 * Math.abs(ring(t - T.yRise1, 2.2, 4)), t + 7);
  const sh = t < T.yShadow0 ? 0 : t < T.yShadow1 ? eOut(lin(t, T.yShadow0, T.yShadow1)) : 1 - eIO(lin(t, T.yShadow1 + 0.06, T.yShadow2 + 0.3));
  sY.position.set(XY, Y.h + 0.045 + 4.0 - 3.18 * sh, ZY + 0.02); sY.rotation.y = -0.05;
  const yIn = eOut(lin(t, T.yRise0, T.yRise0 + 0.3)) * (1 + 0.8 * eOut(lin(t, T.yLight, T.yLight + 0.5)));
  Y.inner.intensity = 11 * yIn; Y.inner.color.set('#ffc27a'); Y.back.emissiveIntensity = 0.42 * yIn;
  let litY = 0; Y.bulbs.forEach((b, i) => { const l = bulbLevel('Y', i, t); (b.material as THREE.MeshStandardMaterial).emissiveIntensity = 7 * l; litY += Math.min(1, l); });
  Y.foot.intensity = 0.38 * litY;
  if (Y.banner) {
    const dw = t - T.yWord; const k = eOut(clamp(dw / 0.32));
    const ud = Y.banner.userData; const y0 = Y.oy1 + ud.bh + 0.03, y1 = Y.oy1 - 0.2;
    Y.banner.position.y = y0 + (y1 - y0) * k - 0.018 * ring(dw - 0.3, 2.6, 6);
    Y.banner.rotation.z = 0.03 * ring(dw - 0.25, 1.4, 3.5);
    for (const th of ud.threads as THREE.Mesh[]) th.scale.y = Math.max(0.01, ud.roof - Y.banner.position.y);
  }
  w.flood.intensity = 3.4 * eOut(lin(t, T.yLight - 0.1, T.yLight + 0.6));
  // настольная лампа: светит, гаснет в паузе, чуть возвращается с Ереваном
  w.key.intensity = 150 * (1 - 0.95 * eIO(lin(t, T.dark0, T.dark1)) + 0.3 * eOut(lin(t, T.yBlink2 + 0.1, T.yShadow0 + 0.1)) + 0.4 * eOut(lin(t, T.yLight - 0.1, T.yLight + 0.7)));
}

// точки выборки: Хальтон
function halton(i: number, b: number) { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; }

const Renderer: React.FC<{ samples: number }> = ({ samples }) => {
  const frame = useCurrentFrame();
  const { gl, size } = useThree();
  const world = useMemo(() => buildWorld(), []);
  const res = useMemo(() => {
    const opt = { type: THREE.HalfFloatType, depthBuffer: true } as const;
    const rt = new THREE.WebGLRenderTarget(W, H, opt);
    const acc = new THREE.WebGLRenderTarget(W, H, { type: THREE.FloatType, depthBuffer: false });
    const qScene = new THREE.Scene(); const qCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const qMat = new THREE.MeshBasicMaterial({ map: rt.texture, transparent: true, depthTest: false, depthWrite: false, toneMapped: false,
      blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor });
    const q = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), qMat); q.frustumCulled = false; qScene.add(q);
    const composer = new EffectComposer(gl); composer.setPixelRatio(1); composer.setSize(W, H);
    const tp = new TexturePass(acc.texture); composer.addPass(tp);
    composer.addPass(new UnrealBloomPass(new THREE.Vector2(W, H), 0.4, 0.45, 1.8));
    composer.addPass(new OutputPass());
    return { rt, acc, qScene, qCam, qMat, composer };
  }, [gl]);
  useEffect(() => {
    gl.shadowMap.enabled = true; gl.shadowMap.type = THREE.PCFShadowMap;
    gl.toneMapping = THREE.ACESFilmicToneMapping; gl.toneMappingExposure = 1.15;
  }, [gl]);
  useFrame(() => {
    const t = frame / FPS;
    update(world, t);
    const { cam, scene, key, keyBase } = world;
    const c = camAt(t);
    const fwd = c.look.clone().sub(c.pos); const focus = fwd.length(); fwd.normalize();
    const right = new THREE.Vector3().crossVectors(fwd, new THREE.Vector3(0, 1, 0)).normalize();
    const up = new THREE.Vector3().crossVectors(right, fwd).normalize();
    const aperture = 0.075;
    gl.setRenderTarget(res.acc); gl.setClearColor(0x000000, 0); gl.clear(true, true, true);
    for (let i = 0; i < samples; i++) {
      const r = Math.sqrt(halton(i + 1, 2)), a = 2 * Math.PI * halton(i + 1, 3);
      const off = right.clone().multiplyScalar(Math.cos(a) * r * aperture).add(up.clone().multiplyScalar(Math.sin(a) * r * aperture));
      cam.position.copy(c.pos).add(off); cam.up.set(0, 1, 0); cam.lookAt(c.pos.clone().addScaledVector(fwd, focus));
      const jx = halton(i + 1, 5) - 0.5, jy = halton(i + 1, 7) - 0.5;
      cam.setViewOffset(W, H, 40 + jx, 190 + jy, W, H); cam.updateProjectionMatrix();
      const lr = Math.sqrt(halton(i + 1, 11)) * 0.45, la = 2 * Math.PI * halton(i + 1, 13);
      key.position.set(keyBase.x + Math.cos(la) * lr, keyBase.y, keyBase.z + Math.sin(la) * lr);
      for (const th of [world.M, world.P, world.Y]) th.inner.position.set(Math.cos(la) * 0.08, th.oy1 - 0.06 + Math.sin(la) * 0.05, -th.d / 2 + 0.12);
      gl.setRenderTarget(res.rt); gl.setClearColor(C.fog, 1); gl.clear(true, true, true);
      gl.render(scene, cam);
      res.qMat.opacity = 1 / samples;
      gl.setRenderTarget(res.acc); gl.autoClear = false; gl.render(res.qScene, res.qCam); gl.autoClear = true;
    }
    gl.setRenderTarget(null);
    res.composer.render();
  }, 1);
  void size;
  return null;
};

function useFonts() {
  const [handle] = useState(() => delayRender('шрифты театров'));
  const [ok, setOk] = useState(false);
  useEffect(() => {
    const list: [string, string, string][] = [['ArmBlack', 'NotoSansArmenian-Black.woff2', '900'], ['ArmMed', 'NotoSansArmenian-Medium.woff2', '500'], ['ArmSerif', 'NotoSerifArmenian-var.woff2', '800']];
    Promise.all(list.map(([fam, file, wt]) => { const f = new FontFace(fam, `url(${staticFile('fonts/' + file)})`, { weight: wt }); return f.load().then((x) => document.fonts.add(x)); }))
      .then(() => { setOk(true); continueRender(handle); });
  }, [handle]);
  return ok;
}

export const Teatr: React.FC<{ samples?: number }> = ({ samples = SAMPLES }) => {
  const ok = useFonts();
  if (!ok) return null;
  return (
    <ThreeCanvas width={W} height={H} dpr={1} gl={{ antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' }} shadows linear={false} style={{ background: C.fog }}>
      <Renderer samples={samples} />
    </ThreeCanvas>
  );
};
